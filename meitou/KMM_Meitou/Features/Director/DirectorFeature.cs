using System.Numerics;
using System.Text.Json;
using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;
using Kmm.Meitou.Features.Diplomacy;

namespace Kmm.Meitou.Features.Director;

/// <summary>
/// Director (docs/modules/meitou/director.md, design row "director"): factions pick a war on a hostile town, scouts stand near it for
/// a few days, then the engine's own campaign is requested. Reads the census of platoons and towns; acts by SpawnPlatoon, HoldPlatoon,
/// SendPlatoon, RequestCampaign and a relation delta. Meitou fights, moves and resolves; this decides and starts.
/// </summary>
sealed class DirectorFeature : IKmmFeature
{
    public string Id => "director";
    internal sealed record TerritoryRow(string Faction, int Towns, int Delta, int Platoons, int Men, int Strength);
    internal sealed record CaravanRow(string Tag, int PlatoonId, string Faction, int FactionIdx, string OriginTown, float X, float Z, int Men, string DestTown = "", string Cargo = "");
    static volatile TerritoryRow[] _territory = Array.Empty<TerritoryRow>();
    static volatile CaravanRow[] _caravans = Array.Empty<CaravanRow>();
    internal static TerritoryRow[] ReadTerritory() => _territory;
    internal static void PublishTerritory(TerritoryRow[] rows) => _territory = rows;
    internal static CaravanRow[] ReadCaravans() => _caravans;
    internal static void PublishCaravans(CaravanRow[] rows) => _caravans = rows;
    public void Register(ModContext c) => c.AddSystem("kmm.director", _ => new DirectorSystem(c), SystemAnchor.End);
}

sealed partial class DirectorSystem : KmmStateSystem<DirectorState>, ITickSystem, IModSaveData, IRaidObserver, IWorldReady, IStateHashed
{
    const string Id = "director";
    readonly ModContext _c;
    readonly DirectorConfig _cfg = Kmm.Config<DirectorConfig>(Id);
    Dictionary<string, double>? _wealth;
    // strength and towns a faction starts with (conductor.json, read from the game data): a fresh world has no squads off screen to count
    Dictionary<string, (double Strength, int Towns)> _base = new();
    Dictionary<string, int>? _baseTowns;
    Dictionary<string, List<string>>? _campaigns;
    readonly HashSet<string> _first = new();
    readonly HashSet<long> _seenActive = new();
    bool _baselined;
    int _started, _startedOurs, _actives, _requests, _spawnFail;
    readonly HashSet<string> _failSeen = new();
    int _lastHour = int.MinValue, _lastDay = int.MinValue;
    long _evCursor;

    // counters of the game day (reset after the daily line)
    int _censusPlatoons, _censusMembers, _censusTowns, _decisions, _noTarget, _scouts, _campReq, _campOk, _campFail, _planCancel, _taken, _deltas, _raidWon, _raidLost;

    public DirectorSystem(ModContext c) { _c = c; }

    public void Ready(World world, bool fromSave)
    {
        _evCursor = 0;
        _lastHour = int.MinValue;
        _lastDay = int.MinValue;
        _baseTowns = null;
        _seenActive.Clear();
        _live.Clear();
        _noGround.Clear();
        _baselined = false;
        _walkLogged = false;
        _first.Clear();
        _failSeen.Clear();
        _started = _startedOurs = _actives = _requests = _spawnFail = 0;
        _seeded = _lost = _refilled = _setOut = _arrived = 0;
        DirectorFeature.PublishTerritory(Array.Empty<DirectorFeature.TerritoryRow>());
        DirectorFeature.PublishCaravans(Array.Empty<DirectorFeature.CaravanRow>());
    }

    // IRaidObserver: Meitou's own campaign endings, read only (counters; the town change is read from the census).
    public void RaidEnded(World world, in RaidEnd raid)
    {
        try
        {
            var pop = world.SystemOf<PopulationSystem>();
            string fid = (pop != null ? FId(pop.Data, raid.Faction) : null) ?? raid.Faction.ToString();
            bool won = raid.Outcome is RaidOutcome.Won or RaidOutcome.WonWithOpenDefences;
            var map = won ? State.RaidsWon : State.RaidsLost;
            map[fid] = map.GetValueOrDefault(fid) + 1;
            if (won) _raidWon++; else _raidLost++;
            Kmm.Log(Id, $"raid ended faction={fid} campaign={raid.CampaignId} outcome={raid.Outcome} reached={raid.Reached} foughtPlayer={raid.FoughtPlayer}");
        }
        catch (Exception e) { Kmm.Log(Id, "raid observer failed: " + e.Message); }
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int hour = (int)Math.Floor(world.GameHours);
        if (hour == _lastHour) return;
        _lastHour = hour;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null) return;
        double day = world.GameHours / 24.0;
        try
        {
            LoadData();
            ReadWorldEvents(world, day);
            var cen = TakeCensus(world, pop);
            if (State.NextActionDay < 0) State.NextActionDay = _cfg.FirstActionDay;
            WatchCampaigns(pop);
            RunPlans(world, pop, cen, day);
            Traffic(world, pop, cen, day);
            if (day >= State.NextActionDay)
            {
                Decide(world, pop, cen, day);
                State.NextActionDay = day + _cfg.BaseDays + (Kmm.Roll(world, 7, (ulong)State.Seq) * 2 - 1) * _cfg.JitterDays;
            }
        }
        catch (Exception e) { Kmm.Log(Id, "tick failed: " + e); }
        int d = (int)Math.Floor(day);
        if (d != _lastDay)
        {
            if (_lastDay != int.MinValue) DailyLine(_lastDay, pop);
            _lastDay = d;
        }
    }


    sealed class Census
    {
        public int[] Members = Array.Empty<int>(), Platoons = Array.Empty<int>(), Towns = Array.Empty<int>();
        public double[] Strength = Array.Empty<double>(), Men = Array.Empty<double>();
        public Vector2[] Centre = Array.Empty<Vector2>();
        public int[] SiteOwner = Array.Empty<int>();
    }

    void ReadWorldEvents(World world, double day)
    {
        foreach (var e in KmmEvents.Read(world, ref _evCursor))
        {
            if (e.Kind == "shortage" && e.B >= 0)
            {
                State.ShortageUntil[(int)e.B] = day + _cfg.ShortageWindowDays;
                Kmm.Log(Id, $"noted shortage town {e.B} ({e.Text}) vulnerable until day {day + _cfg.ShortageWindowDays:0.0}");
            }
            else if (e.Kind == "boss_down" && e.A >= 0)
            {
                State.BossDownUntil[(int)e.A] = day + _cfg.BossDownWindowDays;
                Kmm.Log(Id, $"noted boss_down faction {e.A} ({e.Text}) vulnerable until day {day + _cfg.BossDownWindowDays:0.0}");
            }
        }
        if (State.ShortageUntil.Count > 0)
            foreach (var k in State.ShortageUntil.Where(kv => kv.Value <= day).Select(kv => kv.Key).ToList())
                State.ShortageUntil.Remove(k);
        if (State.BossDownUntil.Count > 0)
            foreach (var k in State.BossDownUntil.Where(kv => kv.Value <= day).Select(kv => kv.Key).ToList())
                State.BossDownUntil.Remove(k);
    }

    // Once per game hour: one pass over the platoons and one over the towns (counts per faction, owner of every town).
    Census TakeCensus(World world, PopulationSystem pop)
    {
        int nf = pop.Data.Factions.Count;
        var c = new Census { Members = new int[nf], Platoons = new int[nf], Towns = new int[nf], Strength = new double[nf], Men = new double[nf], Centre = new Vector2[nf] };
        var sum = new Vector2[nf];
        int pl = 0, mem = 0;
        foreach (var p in world.Platoons.All)
        {
            if (p.Dead || p.Imprisoned || p.Wild || p.Faction < 0 || p.Faction >= nf) continue;
            int n = Math.Max(p.Size, 1);
            c.Platoons[p.Faction]++; c.Members[p.Faction] += n; sum[p.Faction] += p.Position * n;
            pl++; mem += n;
        }
        var sites = pop.Data.Sites;
        c.SiteOwner = new int[sites.Count];
        int towns = 0;
        for (int i = 0; i < sites.Count; i++)
        {
            int o = CampaignTown.OfSite(i).Owner(world, pop.Data);
            c.SiteOwner[i] = o;
            if (o >= 0 && o < nf) { c.Towns[o]++; towns++; sum[o] += new Vector2(sites[i].Position.X, sites[i].Position.Z) * 3; }
            DiffOwner(world, pop, sites[i], i, o);
        }
        for (int f = 0; f < nf; f++)
        {
            string id = FId(pop.Data, f);
            double w = _wealth != null && _wealth.TryGetValue(id, out var wv) ? wv : 0;
            // the garrison of the data, as much of it as the towns it still holds, and the squads it has on the road
            double men = c.Members[f];
            if (_base.TryGetValue(id, out var bs)) men += bs.Strength * (bs.Towns > 0 ? Math.Min(1.5, (double)c.Towns[f] / bs.Towns) : 1);
            c.Men[f] = men;
            c.Strength[f] = (men + _cfg.TownWeight * c.Towns[f]) * (1 + w / _cfg.WealthDiv);
            int wgt = c.Members[f] + 3 * c.Towns[f];
            c.Centre[f] = wgt > 0 ? sum[f] / wgt : Vector2.Zero;
        }
        _censusPlatoons = pl; _censusMembers = mem; _censusTowns = towns;
        if (_baseTowns == null)
        {
            _baseTowns = new(StringComparer.Ordinal);
            for (int f = 0; f < nf; f++)
                if (c.Towns[f] > 0) _baseTowns[FId(pop.Data, f)] = c.Towns[f];
        }
        var terr = new List<DirectorFeature.TerritoryRow>(16);
        for (int f = 0; f < nf; f++)
        {
            if (c.Towns[f] <= 0 && c.Platoons[f] < 2) continue;
            if (pop.Data.IsPlayerFaction(world, f)) continue;
            string fid = FId(pop.Data, f);
            string fn = pop.Data.FactionRecord(f).Name ?? fid;
            int bTowns = _baseTowns.GetValueOrDefault(fid, c.Towns[f]);
            terr.Add(new DirectorFeature.TerritoryRow(fn, c.Towns[f], c.Towns[f] - bTowns, c.Platoons[f], c.Members[f], (int)Math.Round(c.Strength[f])));
        }
        terr.Sort((a, b) =>
        {
            int tc = b.Towns.CompareTo(a.Towns);
            return tc != 0 ? tc : b.Strength.CompareTo(a.Strength);
        });
        DirectorFeature.PublishTerritory(terr.Count > 12 ? terr.GetRange(0, 12).ToArray() : terr.ToArray());
        return c;
    }

    static string FId(PopulationData d, int f) => d.FactionId(f) ?? "";

    static string SiteKey(TownSite s) => !string.IsNullOrEmpty(s.InstanceId) ? s.InstanceId : (s.Record?.Id ?? s.Index.ToString());

    static bool IsPlayerOrAlly(World world, PopulationData data, int faction)
    {
        if (faction < 0) return false;
        if (data.IsPlayerFaction(world, faction)) return true;
        for (int i = 0; i < world.Players.Factions.Count; i++)
        {
            int pf = world.Players.Factions[i].Index;
            if (pf >= 0 && data.Relations.IsAlly(faction, pf)) return true;
        }
        return false;
    }

    // A town whose owner changed since the last census was taken: relation delta (new owner against the old), event.
    void DiffOwner(World world, PopulationSystem pop, TownSite site, int idx, int owner)
    {
        string key = SiteKey(site);
        string now = owner >= 0 ? FId(pop.Data, owner) : "";
        if (!State.Owners.TryGetValue(key, out var before)) { State.Owners[key] = now; return; }
        if (before == now) return;
        State.Owners[key] = now;
        if (owner < 0 || before.Length == 0) return;
        int old = pop.Data.FactionIndex(before);
        if (old < 0 || pop.Data.IsPlayerFaction(world, owner) || pop.Data.IsPlayerFaction(world, old)) return;
        _taken++;
        KmmEvents.Publish(world, "town_taken", owner, idx, 0, "director");
        Kmm.Log(Id, $"acted town_taken town={site.Record?.Name} new={now} old={before}");
        try
        {
            PlayerRelations.Add(world, pop.Data.Relations, owner, old, _cfg.RelationDeltaTaken, new RelationCause(RelationCauseType.Deed), "director town taken");
            _deltas++;
            Kmm.Log(Id, $"acted relation_delta {now} vs {before} {_cfg.RelationDeltaTaken}");
            if (_first.Add("rel")) Kmm.Log(Id, "first PlayerRelations.Add ok");
        }
        catch (Exception e) { if (_first.Add("relf")) Kmm.Log(Id, "first PlayerRelations.Add failed: " + e.Message); }
    }

    void LoadData()
    {
        if (_wealth != null) return;
        _wealth = new(); _campaigns = new();
        try
        {
            var p = Kmm.DataFile("conductor.json");
            if (p != null)
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(p));
                if (doc.RootElement.TryGetProperty("factions", out var fs))
                    foreach (var f in fs.EnumerateObject())
                    {
                        if (f.Value.TryGetProperty("wealth", out var w) && w.TryGetDouble(out var wd)) _wealth[f.Name] = wd;
                        double st = f.Value.TryGetProperty("strength", out var sv) && sv.ValueKind == JsonValueKind.Number ? sv.GetDouble() : 0;
                        int tn = f.Value.TryGetProperty("towns", out var tv) && tv.ValueKind == JsonValueKind.Array ? tv.GetArrayLength() : 0;
                        _base[f.Name] = (st, tn);
                    }
            }
            p = Kmm.DataFile("campaigns.json");
            if (p != null)
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(p));
                if (doc.RootElement.TryGetProperty("factions", out var fs))
                    foreach (var f in fs.EnumerateObject())
                    {
                        var list = new List<string>();
                        foreach (var kind in new[] { "assault", "raid" })
                            if (f.Value.TryGetProperty(kind, out var arr))
                                foreach (var id in arr.EnumerateArray()) if (id.GetString() is { } s) list.Add(kind + ":" + s);
                        _campaigns[f.Name] = list;
                    }
            }
            Kmm.Log(Id, $"data wealth={_wealth.Count} campaign factions={_campaigns.Count}");
        }
        catch (Exception e) { Kmm.Log(Id, "data read failed: " + e.Message); }
    }

    static bool Settlement(TownType t) => t is TownType.Town or TownType.Village or TownType.Outpost or TownType.Military;

    // One war per faction at a time (Meitou's Queue() refuses a request while an active campaign of the faction was already
    // triggered, PopulationCampaigns.cs:1421-1428); a faction with no war manager is not asked at all.
    static WarManager? WarOf(PopulationSystem pop, int f)
    {
        foreach (var w in pop.Wars) if (w.Faction == f) return w;
        return null;
    }

    // Campaigns that fit the goal: hostile, aimed at a town (not at characters), the faction's forces can fill it (NumForces), its world
    // states pass; assaults (with a second phase) first, the one used last by this faction last.
    string? PickCampaign(World world, PopulationSystem pop, Census cen, int a, string fid)
    {
        var ids = new List<string>();
        if (_campaigns != null && _campaigns.TryGetValue(fid, out var list)) foreach (var s in list) ids.Add(s[(s.IndexOf(':') + 1)..]);
        foreach (var l in pop.Data.FactionRecord(a).Campaigns) ids.Add(l.Id);
        var ok = new List<(string Id, bool Assault)>();
        foreach (var id in ids.Distinct())
        {
            var c = pop.CampaignOf(id);
            if (c == null || !c.IsHostile || c.TargetCharacters || c.NumForces * _cfg.ForceFit > cen.Men[a]) continue;
            bool pass = true;
            foreach (var (st, val) in c.WorldStates) if (!IWorldStates.Passes(pop.States, pop.Data.Db, st, val ? 1 : 0)) { pass = false; break; }
            if (pass) ok.Add((id, c.HasPt2));
        }
        if (ok.Count == 0) return null;
        var pool = ok.Where(x => x.Assault).ToList();
        if (pool.Count == 0) pool = ok;
        if (pool.Count > 1 && State.LastCampaign.TryGetValue(fid, out var last)) pool = pool.Where(x => x.Id != last).ToList();
        return pool[(int)(Kmm.Roll(world, 13, (ulong)State.Seq) * pool.Count) % pool.Count].Id;
    }

    void Decide(World world, PopulationSystem pop, Census cen, double day)
    {
        _decisions++;
        var data = pop.Data;
        int nf = data.Factions.Count;
        var rel = data.Relations;
        var cands = new List<(int a, int site, double w, double ratio)>();
        for (int a = 0; a < nf; a++)
        {
            if (data.IsPlayerFaction(world, a) || data.Factions[a].NotReal) continue;
            if (cen.Men[a] < _cfg.MinMembers || cen.Strength[a] <= 0) continue;
            if (State.Plans.Any(p => p.Faction == FId(data, a))) continue;
            if (!_campaigns!.ContainsKey(FId(data, a)) && data.FactionRecord(a).Campaigns.Count == 0) continue;
            var wm = WarOf(pop, a);
            if (wm == null || wm.Actives.Count > 0 || wm.Requests.Count > 0) continue;
            if (PickCampaign(world, pop, cen, a, FId(data, a)) is not { } march) continue;   // nothing to march with
            double force = Math.Max(1, pop.CampaignOf(march)?.NumForces ?? 1);
            bool hasPact = DiploSystem.HasActivePact(a, day);
            for (int s = 0; s < cen.SiteOwner.Length; s++)
            {
                int o = cen.SiteOwner[s];
                if (o < 0 || o == a || data.IsPlayerFaction(world, o) || !rel.IsHostile(a, o)) continue;
                if (hasPact && IsPlayerOrAlly(world, data, o)) continue;
                if (!Settlement(data.Sites[s].Town.Type) || cen.Men[o] < _cfg.MinTargetMen) continue;
                double ratio = cen.Strength[a] / Math.Max(cen.Strength[o], 1.0);
                if (ratio < _cfg.MinRatio) continue;
                var pos = new Vector2(data.Sites[s].Position.X, data.Sites[s].Position.Z);
                double dist = Vector2.Distance(cen.Centre[a], pos);
                if (dist > _cfg.Range) continue;
                // an extreme ratio is a massacre, not a war: the weight falls away past the knee
                double rf = ratio <= _cfg.RatioKnee ? ratio : _cfg.RatioKnee * _cfg.RatioKnee / ratio;
                double w = Math.Pow(cen.Strength[a], _cfg.StrengthExp) * rf / (1 + dist / _cfg.DistScale);
                // a war is for land: a town he can hold before one he can only raid, one his march can storm before one it breaks against
                if (TownFacts.VariantOf(data, data.Sites[s], FId(data, a)) != null) w *= _cfg.TakeableWeight;
                w *= Math.Clamp(force / Math.Max(1, TownFacts.Garrison(data, s)), _cfg.HopelessWeight, 1);
                if (State.ShortageUntil.TryGetValue(s, out var sd) && sd > day) w *= _cfg.ShortageTargetWeight;
                if (State.BossDownUntil.TryGetValue(o, out var bd) && bd > day) w *= _cfg.BossDownTargetWeight;
                cands.Add((a, s, w, ratio));
            }
        }
        if (cands.Count == 0) { _noTarget++; Kmm.Log(Id, $"decision day={day:0.0}: no free faction with a hostile settlement of a faction with people in range"); return; }
        double total = cands.Sum(x => x.w), r = Kmm.Roll(world, 17, (ulong)State.Seq) * total, acc = 0;
        var pick = cands[^1];
        foreach (var x in cands) { acc += x.w; if (r < acc) { pick = x; break; } }
        State.Seq++;
        string fid = FId(data, pick.a);
        string? camp = PickCampaign(world, pop, cen, pick.a, fid);
        if (camp == null) { _noTarget++; Kmm.Log(Id, $"decision day={day:0.0}: {fid} has no hostile town campaign that its {cen.Men[pick.a]:0} men can fill"); return; }
        State.LastCampaign[fid] = camp;
        var site = data.Sites[pick.site];
        var plan = new DirectorPlan
        {
            Id = State.Seq, Faction = fid, TownKey = SiteKey(site), Campaign = camp, Tag = "dir" + State.Seq,
            DueDay = day + _cfg.BuildupDays + (Kmm.Roll(world, 19, (ulong)State.Seq) * 2 - 1) * _cfg.BuildupJitterDays,
        };
        plan.FirstDue = plan.DueDay;
        State.Plans.Add(plan);
        Kmm.Log(Id, $"decision day={day:0.0}: {fid} ({cen.Men[pick.a]:0} men) -> {site.Record?.Name} of {FId(data, cen.SiteOwner[pick.site])} ({cen.Men[cen.SiteOwner[pick.site]]:0} men) ratio={pick.ratio:0.00} campaign={camp} due day {plan.DueDay:0.0}");
        SpawnScouts(world, pop, cen, plan, pick.a, site);
    }

    void SpawnScouts(World world, PopulationSystem pop, Census cen, DirectorPlan plan, int faction, TownSite site)
    {
        var data = pop.Data;
        var templates = FactionTemplates.For(pop, faction, "military");
        if (templates.Count == 0) { Kmm.Log(Id, $"acted scouts none: {plan.Faction} has no patrol template: {FactionTemplates.WhyNone(pop, faction)}"); return; }
        var around = new Vector2(site.Position.X, site.Position.Z);
        float radius = site.Town?.Radius ?? 1500f;
        float min = radius + _cfg.RingMargin, max = min + _cfg.RingWidth;
        int home = NearestOwn(cen, data, faction, around);
        if (home < 0) { Kmm.Log(Id, $"acted scouts none: {plan.Faction} owns no town (SpawnPlatoon needs a home site)"); return; }
        for (int k = 0; k < _cfg.Scouts; k++)
        {
            string tid = templates[(int)(Kmm.Roll(world, 23, (ulong)(plan.Id * 8 + k)) * templates.Count) % templates.Count];
            int pid = SpawnTagged(world, pop, faction, tid, home, around, min, max, _cfg.ScoutMoney, _cfg.ScoutMembers, plan.Tag + "s" + k, out var p);
            if (pid < 0 || p == null) continue;
            var (held, sent) = HoldAt(world, pid, around);
            _scouts++;
            Kmm.Log(Id, $"acted scouts spawn={pid} tag={plan.Tag}s{k} template={tid} size={p.Size} held={held} sent={sent} spawnedDistToTown={Vector2.Distance(p.Position, around):0}");
        }
    }

    // SpawnPlatoon + the mod's tag, with its first-call line.
    int SpawnTagged(World world, PopulationSystem pop, int faction, string tid, int home, Vector2 around, float min, float max, long money, int members,
        string tag, out Platoon? plat)
    {
        plat = null;
        int pid;
        try
        {
            pid = pop.SpawnPlatoon(world, faction, tid, home, around, min, max, money, members);
            if (_first.Add("spawn")) Kmm.Log(Id, $"first SpawnPlatoon {(pid >= 0 ? "ok" : "returned -1")} template={tid}");
        }
        catch (Exception e) { if (_first.Add("spawnf")) Kmm.Log(Id, "first SpawnPlatoon failed: " + e.Message); return -1; }
        if (pid < 0)
        {
            _spawnFail++;
            if (_failSeen.Add(tid + "@" + home) && _failSeen.Count <= 12)
                Kmm.Log(Id, $"spawn refused: template {tid} ({pop.Data.Db.Find(tid)?.Name}) of {FId(pop.Data, faction)} at {pop.Data.Sites[home].Record?.Name} ring {min:0}-{max:0}");
            return -1;
        }
        plat = world.Platoons.Find(pid);
        if (plat == null) return -1;
        plat.ModTags[_c.Id] = tag;
        return pid;
    }

    // Scouts stand where they are sent: the one kind of squad the director leads by the hand.
    (bool Held, bool Sent) HoldAt(World world, int pid, Vector2 at)
    {
        bool held = false, sent = false;
        try
        {
            held = PopulationSystem.HoldPlatoon(world, pid, _c.Id, true);
            if (_first.Add("hold")) Kmm.Log(Id, $"first HoldPlatoon {(held ? "ok" : "refused")}");
            sent = held && PopulationSystem.SendPlatoon(world, pid, _c.Id, at);
            if (_first.Add("send")) Kmm.Log(Id, $"first SendPlatoon {(sent ? "ok" : "refused")}");
        }
        catch (Exception e) { if (_first.Add("holdf")) Kmm.Log(Id, "first Hold/SendPlatoon failed: " + e.Message); }
        return (held, sent);
    }

    int NearestOwn(Census cen, PopulationData data, int faction, Vector2 at)
    {
        int best = -1; float bd = float.MaxValue;
        for (int i = 0; i < cen.SiteOwner.Length; i++)
        {
            if (cen.SiteOwner[i] != faction) continue;
            float d = Vector2.DistanceSquared(at, new Vector2(data.Sites[i].Position.X, data.Sites[i].Position.Z));
            if (d < bd) { bd = d; best = i; }
        }
        return best;
    }

    string WhyRefused(PopulationSystem pop, int a, string campId, int site)
    {
        var wm = WarOf(pop, a);
        if (wm == null) return "faction has no war manager";
        if (pop.CampaignOf(campId) == null) return "unknown campaign";
        var ct = CampaignTown.OfSite(site);
        if (wm.Requests.Any(r => r.CampaignId == campId && r.Target == ct)) return "the same request is already waiting";
        if (wm.Actives.Any(x => x.Trig)) return $"an active campaign of the faction was already triggered ({wm.Actives.Count} active, Queue refuses a second)";
        bool home = false;
        for (int i = 0; i < pop.Data.Sites.Count && !home; i++) home = pop.Data.FactionOfSite(i) == a;
        if (!home) return "faction owns no town (no home for the campaign)";
        return "refused for another reason (target gone?)";
    }

    // Plans due: release the scouts (they go on running the vanilla AI), re-check the target, request the campaign; a refusal is tried
    // again every 6 hours until retryHours, with the reason logged.
    void RunPlans(World world, PopulationSystem pop, Census cen, double day)
    {
        if (State.Plans.Count == 0) return;
        var data = pop.Data;
        foreach (var plan in State.Plans.ToList())
        {
            if (day < plan.DueDay) continue;
            int a = data.FactionIndex(plan.Faction);
            int s = -1;
            for (int i = 0; i < data.Sites.Count; i++) if (SiteKey(data.Sites[i]) == plan.TownKey) { s = i; break; }
            int near = 0; double nearest = double.MaxValue;
            if (plan.Tries == 0)
                foreach (var p in world.Platoons.All)
                {
                    if (!p.ModTags.TryGetValue(_c.Id, out var t) || !t.StartsWith(plan.Tag + "s")) continue;
                    if (s >= 0) { near++; nearest = Math.Min(nearest, Vector2.Distance(p.Position, new Vector2(data.Sites[s].Position.X, data.Sites[s].Position.Z))); }
                    try { PopulationSystem.HoldPlatoon(world, p.Id, _c.Id, false); } catch { }
                }
            int owner = s >= 0 ? cen.SiteOwner[s] : -1;
            if (a < 0 || s < 0 || owner < 0 || owner == a || !data.Relations.IsHostile(a, owner))
            {
                State.Plans.Remove(plan);
                _planCancel++;
                Kmm.Log(Id, $"plan {plan.Tag} cancelled: target or relation changed");
                continue;
            }
            if (DiploSystem.HasActivePact(a, day) && IsPlayerOrAlly(world, data, owner))
            {
                State.Plans.Remove(plan);
                _planCancel++;
                Kmm.Log(Id, $"acted truce_halted_plan {plan.Tag}: {plan.Faction} -> {data.Sites[s].Record?.Name}");
                continue;
            }
            _campReq++;
            bool ok = false;
            try
            {
                ok = pop.RequestCampaign(world, a, plan.Campaign, CampaignTown.OfSite(s), 0f);
                if (_first.Add("camp")) Kmm.Log(Id, $"first RequestCampaign {(ok ? "ok" : "refused")} faction={plan.Faction} campaign={plan.Campaign}");
            }
            catch (Exception e) { if (_first.Add("campf")) Kmm.Log(Id, "first RequestCampaign failed: " + e.Message); }
            if (ok)
            {
                State.Plans.Remove(plan);
                _campOk++;
                State.Requested[plan.Faction] = plan.Campaign;
                Kmm.Log(Id, $"acted RequestCampaign {plan.Faction} -> {data.Sites[s].Record?.Name} campaign={plan.Campaign} ok=True tries={plan.Tries + 1} scoutsFound={near} nearestScoutDist={(near > 0 ? nearest.ToString("0") : "-")}");
                KmmEvents.Publish(world, "campaign", a, s, 0, plan.Campaign);
                continue;
            }
            _campFail++;
            string why = WhyRefused(pop, a, plan.Campaign, s);
            plan.Tries++;
            if (day - plan.FirstDue > _cfg.RetryHours / 24.0)
            {
                State.Plans.Remove(plan);
                _planCancel++;
                Kmm.Log(Id, $"acted RequestCampaign {plan.Faction} campaign={plan.Campaign} ok=False after {plan.Tries} tries: {why}; plan dropped");
            }
            else
            {
                plan.DueDay = day + 0.25;
                if (plan.Tries == 1) Kmm.Log(Id, $"RequestCampaign {plan.Faction} campaign={plan.Campaign} ok=False: {why}; retry every 6 h");
            }
        }
    }

    // Meitou's own war manager runs the request (UpdateRequests: Start gathers forces, "Weak" when men <= NumForces, retried up to 100 runs).
    // A new active campaign of a faction is the proof it started; its platoons and men are Meitou's own numbers.
    void WatchCampaigns(PopulationSystem pop)
    {
        int act = 0, req = 0;
        HashSet<long>? live = _seenActive.Count > 512 ? new HashSet<long>() : null;
        foreach (var w in pop.Wars)
        {
            act += w.Actives.Count; req += w.Requests.Count;
            foreach (var inst in w.Actives)
            {
                long akey = ((long)w.Faction << 32) | (uint)inst.Id;
                live?.Add(akey);
                if (!_seenActive.Add(akey)) continue;
                if (!_baselined) continue;
                string fid = FId(pop.Data, w.Faction);
                bool ours = State.Requested.TryGetValue(fid, out var rc) && rc == inst.CampaignId;
                _started++; if (ours) _startedOurs++;
                Kmm.Log(Id, $"campaign started faction={fid} campaign={inst.CampaignId} target={pop.Data.Sites[inst.Target.Site < 0 ? 0 : inst.Target.Site].Record?.Name} platoons={inst.Platoons.Count} men={inst.Men}/{inst.Required} ours={ours}");
            }
        }
        if (live != null) _seenActive.IntersectWith(live);
        _baselined = true;
        _actives = act; _requests = req;
    }

    void DailyLine(int day, PopulationSystem pop)
    {
        Kmm.Log(Id, $"day {day}: platoons={_censusPlatoons} members={_censusMembers} towns={_censusTowns} decisions={_decisions} no_target={_noTarget} " +
            $"scouts={_scouts} campaign_req={_campReq} campaign_ok={_campOk} campaign_fail={_campFail} campaigns_started={_started} (ours {_startedOurs}) " +
            $"wars_active={_actives} requests_open={_requests} plans_open={State.Plans.Count} plans_cancel={_planCancel} " +
            $"town_taken={_taken} rel_deltas={_deltas} raids_won={_raidWon} raids_lost={_raidLost} | " +
            TrafficLine(pop.Data));
        _decisions = _noTarget = _scouts = _campReq = _campOk = _campFail = _planCancel = _taken = _deltas = _raidWon = _raidLost = 0;
        _started = _startedOurs = _seeded = _lost = _refilled = _setOut = _spawnFail = 0;
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(State.NextActionDay);
        h.Add(State.Seq);
        h.Add(State.TrafficSeq);
        h.Add(State.Plans.Count);
        foreach (var p in State.Plans.OrderBy(x => x.Id))
        {
            h.Add(p.Id); h.Add(Kmm.Hash(p.Faction)); h.Add(Kmm.Hash(p.TownKey)); h.Add(Kmm.Hash(p.Campaign));
            h.Add(p.DueDay); h.Add(Kmm.Hash(p.Tag)); h.Add(p.Tries); h.Add(p.FirstDue);
        }
        h.Add(State.Owners.Count);
        foreach (var kv in State.Owners.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(Kmm.Hash(kv.Value)); }
        h.Add(State.RaidsWon.Count);
        foreach (var kv in State.RaidsWon.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
        h.Add(State.RaidsLost.Count);
        foreach (var kv in State.RaidsLost.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
        h.Add(State.LastCampaign.Count);
        foreach (var kv in State.LastCampaign.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(Kmm.Hash(kv.Value)); }
        h.Add(State.Requested.Count);
        foreach (var kv in State.Requested.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(Kmm.Hash(kv.Value)); }
        h.Add(State.Squads.Count);
        foreach (var sq in State.Squads.OrderBy(x => x.Tag, StringComparer.Ordinal))
        {
            h.Add(Kmm.Hash(sq.Tag)); h.Add(Kmm.Hash(sq.Kind)); h.Add(Kmm.Hash(sq.Faction)); h.Add(Kmm.Hash(sq.Home)); h.Add(sq.Missing); h.Add(sq.Rest); h.Add(sq.DestSite); h.Add(Kmm.Hash(sq.Cargo ?? ""));
        }
        h.Add(State.Lost.Count);
        foreach (var l in State.Lost)
        {
            h.Add(Kmm.Hash(l.Kind)); h.Add(Kmm.Hash(l.Faction)); h.Add(Kmm.Hash(l.Home)); h.Add(l.ReadyDay);
        }
        h.Add(State.Seeded.Count);
        foreach (var kv in State.Seeded.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
        h.Add(State.ShortageUntil.Count);
        foreach (var kv in State.ShortageUntil.OrderBy(x => x.Key)) { h.Add(kv.Key); h.Add(kv.Value); }
        h.Add(State.BossDownUntil.Count);
        foreach (var kv in State.BossDownUntil.OrderBy(x => x.Key)) { h.Add(kv.Key); h.Add(kv.Value); }
    }
}
