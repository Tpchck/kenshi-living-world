using System.Numerics;
using System.Text.Json;
using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Director;

/// <summary>
/// Director (docs/modules/meitou/director.md, design row "director"): factions pick a war on a hostile town, scouts stand near it for
/// a few days, then the engine's own campaign is requested. Reads the census of platoons and towns; acts by SpawnPlatoon, HoldPlatoon,
/// SendPlatoon, RequestCampaign and a relation delta. Meitou fights, moves and resolves; this decides and starts.
/// </summary>
sealed class DirectorFeature : IKmmFeature
{
    public string Id => "director";
    public void Register(ModContext c) => c.AddSystem("kmm.director", _ => new DirectorSystem(c), SystemAnchor.End);
}

sealed class DirectorSystem : KmmStateSystem<DirectorState>, ITickSystem, IModSaveData, IRaidObserver
{
    const string Id = "director";
    readonly ModContext _c;
    readonly DirectorConfig _cfg = Kmm.Config<DirectorConfig>(Id);
    Dictionary<string, double>? _wealth;
    // strength and towns a faction starts with (conductor.json, read from the game data): a fresh world has no squads off screen to count
    Dictionary<string, (double Strength, int Towns)> _base = new();
    Dictionary<string, List<string>>? _campaigns;
    readonly HashSet<string> _first = new();
    int _lastHour = int.MinValue, _lastDay = int.MinValue;

    // counters of the game day (reset after the daily line)
    int _censusPlatoons, _censusMembers, _censusTowns, _decisions, _noTarget, _scouts, _campReq, _campOk, _campFail, _planCancel, _taken, _deltas, _raidWon, _raidLost;

    public DirectorSystem(ModContext c) { _c = c; }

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
            var cen = TakeCensus(world, pop);
            if (State.NextActionDay < 0) State.NextActionDay = _cfg.FirstActionDay;
            RunPlans(world, pop, cen, day);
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
        return c;
    }

    static string FId(PopulationData d, int f) => d.FactionId(f) ?? "";

    static string SiteKey(TownSite s) => !string.IsNullOrEmpty(s.InstanceId) ? s.InstanceId : (s.Record?.Id ?? s.Index.ToString());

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

    string? PickCampaign(World world, PopulationSystem pop, string fid, bool assault)
    {
        if (_campaigns == null || !_campaigns.TryGetValue(fid, out var list)) return null;
        string want = assault ? "assault:" : "raid:";
        var ids = list.Where(s => s.StartsWith(want)).Select(s => s[want.Length..]).Where(i => pop.CampaignOf(i) != null).ToList();
        if (ids.Count == 0)
            ids = list.Select(s => s[(s.IndexOf(':') + 1)..]).Where(i => pop.CampaignOf(i) != null).ToList();
        if (ids.Count == 0) return null;
        return ids[(int)(Kmm.Roll(world, 13, (ulong)State.Seq) * ids.Count) % ids.Count];
    }

    void Decide(World world, PopulationSystem pop, Census cen, double day)
    {
        _decisions++;
        var data = pop.Data;
        int nf = data.Factions.Count;
        var rel = data.Relations;
        var cands = new List<(int a, int site, double w, double ratio)>();
        int able = 0, hostile = 0, strong = 0;   // why a decision found nothing: factions able to attack, hostile pairs, strong enough
        for (int a = 0; a < nf; a++)
        {
            if (data.IsPlayerFaction(world, a) || data.Factions[a].NotReal) continue;
            if (cen.Men[a] < _cfg.MinMembers || cen.Strength[a] <= 0) continue;
            if (State.Plans.Any(p => p.Faction == FId(data, a))) continue;
            if (!_campaigns!.ContainsKey(FId(data, a))) continue;
            able++;
            for (int s = 0; s < cen.SiteOwner.Length; s++)
            {
                int o = cen.SiteOwner[s];
                if (o < 0 || o == a || data.IsPlayerFaction(world, o) || !rel.IsHostile(a, o)) continue;
                hostile++;
                double ratio = cen.Strength[a] / Math.Max(cen.Strength[o], 1.0);
                if (ratio < _cfg.MinRatio) continue;
                strong++;
                var pos = new Vector2(data.Sites[s].Position.X, data.Sites[s].Position.Z);
                double dist = Vector2.Distance(cen.Centre[a], pos);
                if (dist > _cfg.Range) continue;
                double w = Math.Pow(cen.Strength[a], _cfg.StrengthExp) * ratio / (1 + dist / _cfg.DistScale);
                cands.Add((a, s, w, ratio));
            }
        }
        if (cands.Count == 0) { _noTarget++; Kmm.Log(Id, $"decision day={day:0.0}: no faction with a hostile weaker town in range (platoons={_censusPlatoons} members={_censusMembers} towns={_censusTowns} able={able} hostile={hostile} strong={strong})"); return; }
        double total = cands.Sum(x => x.w), r = Kmm.Roll(world, 17, (ulong)State.Seq) * total, acc = 0;
        var pick = cands[^1];
        foreach (var x in cands) { acc += x.w; if (r < acc) { pick = x; break; } }
        State.Seq++;
        string fid = FId(data, pick.a);
        string? camp = PickCampaign(world, pop, fid, pick.ratio >= _cfg.AssaultRatio);
        if (camp == null) { _noTarget++; Kmm.Log(Id, $"decision day={day:0.0}: {fid} has no usable campaign"); return; }
        var site = data.Sites[pick.site];
        var plan = new DirectorPlan
        {
            Id = State.Seq, Faction = fid, TownKey = SiteKey(site), Campaign = camp, Tag = "dir" + State.Seq,
            DueDay = day + _cfg.BuildupDays + (Kmm.Roll(world, 19, (ulong)State.Seq) * 2 - 1) * _cfg.BuildupJitterDays,
        };
        State.Plans.Add(plan);
        Kmm.Log(Id, $"decision day={day:0.0}: {fid} -> {site.Record?.Name} (owner {FId(data, cen.SiteOwner[pick.site])}) ratio={pick.ratio:0.00} campaign={camp} due day {plan.DueDay:0.0}");
        SpawnScouts(world, pop, cen, plan, pick.a, site);
    }

    void SpawnScouts(World world, PopulationSystem pop, Census cen, DirectorPlan plan, int faction, TownSite site)
    {
        var data = pop.Data;
        var fr = data.FactionRecord(faction);
        var templates = new List<string>();
        foreach (var link in fr.Squads.Concat(fr.SquadDefault))
        {
            var rec = data.Db.Find(link.Id);
            if (rec == null) continue;
            var t = SquadTemplate.From(rec);
            if (t.RoamingMilitary && !t.IsTrader && !t.IsUnique && t.Building == null) templates.Add(link.Id);
        }
        if (templates.Count == 0) { Kmm.Log(Id, $"acted scouts none: {plan.Faction} has no roaming military template"); return; }
        var around = new Vector2(site.Position.X, site.Position.Z);
        float radius = site.Town?.Radius ?? 1500f;
        float min = radius + _cfg.RingMargin, max = min + _cfg.RingWidth;
        int home = -1;
        for (int i = 0; i < cen.SiteOwner.Length; i++) if (cen.SiteOwner[i] == faction) { home = i; break; }
        for (int k = 0; k < _cfg.Scouts; k++)
        {
            string tid = templates[(int)(Kmm.Roll(world, 23, (ulong)(plan.Id * 8 + k)) * templates.Count) % templates.Count];
            int pid = -1;
            try
            {
                pid = pop.SpawnPlatoon(world, faction, tid, home, around, min, max, _cfg.ScoutMoney, _cfg.ScoutMembers);
                if (_first.Add("spawn")) Kmm.Log(Id, $"first SpawnPlatoon {(pid >= 0 ? "ok" : "returned -1")} template={tid}");
            }
            catch (Exception e) { if (_first.Add("spawnf")) Kmm.Log(Id, "first SpawnPlatoon failed: " + e.Message); continue; }
            if (pid < 0) continue;
            var p = world.Platoons.Find(pid);
            if (p == null) continue;
            p.ModTags[_c.Id] = plan.Tag + "s" + k;
            bool held = false, sent = false;
            try
            {
                held = PopulationSystem.HoldPlatoon(world, pid, _c.Id, true);
                if (_first.Add("hold")) Kmm.Log(Id, $"first HoldPlatoon {(held ? "ok" : "refused")}");
                sent = held && PopulationSystem.SendPlatoon(world, pid, _c.Id, around);
                if (_first.Add("send")) Kmm.Log(Id, $"first SendPlatoon {(sent ? "ok" : "refused")}");
            }
            catch (Exception e) { if (_first.Add("holdf")) Kmm.Log(Id, "first Hold/SendPlatoon failed: " + e.Message); }
            _scouts++;
            Kmm.Log(Id, $"acted scouts spawn={pid} template={tid} size={p.Size} held={held} sent={sent} spawnedDistToTown={Vector2.Distance(p.Position, around):0}");
        }
    }

    // Plans due: release the scouts (they go on running the vanilla AI), re-check the target, request the campaign.
    void RunPlans(World world, PopulationSystem pop, Census cen, double day)
    {
        if (State.Plans.Count == 0) return;
        var data = pop.Data;
        foreach (var plan in State.Plans.ToList())
        {
            if (day < plan.DueDay) continue;
            State.Plans.Remove(plan);
            int a = data.FactionIndex(plan.Faction);
            int s = -1;
            for (int i = 0; i < data.Sites.Count; i++) if (SiteKey(data.Sites[i]) == plan.TownKey) { s = i; break; }
            int near = 0; double nearest = double.MaxValue;
            foreach (var p in world.Platoons.All)
            {
                if (!p.ModTags.TryGetValue(_c.Id, out var t) || !t.StartsWith(plan.Tag + "s")) continue;
                if (s >= 0) { near++; nearest = Math.Min(nearest, Vector2.Distance(p.Position, new Vector2(data.Sites[s].Position.X, data.Sites[s].Position.Z))); }
                try { PopulationSystem.HoldPlatoon(world, p.Id, _c.Id, false); } catch { }
            }
            int owner = s >= 0 ? cen.SiteOwner[s] : -1;
            if (a < 0 || s < 0 || owner < 0 || owner == a || !data.Relations.IsHostile(a, owner))
            {
                _planCancel++;
                Kmm.Log(Id, $"plan {plan.Tag} cancelled: target or relation changed");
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
            if (ok) _campOk++; else _campFail++;
            Kmm.Log(Id, $"acted RequestCampaign {plan.Faction} -> {data.Sites[s].Record?.Name} campaign={plan.Campaign} ok={ok} scoutsFound={near} nearestScoutDist={(near > 0 ? nearest.ToString("0") : "-")}");
            if (ok) KmmEvents.Publish(world, "campaign", a, s, 0, plan.Campaign);
        }
    }

    void DailyLine(int day, PopulationSystem pop)
    {
        Kmm.Log(Id, $"day {day}: platoons={_censusPlatoons} members={_censusMembers} towns={_censusTowns} decisions={_decisions} no_target={_noTarget} " +
            $"scouts={_scouts} campaign_req={_campReq} campaign_ok={_campOk} campaign_fail={_campFail} plans_open={State.Plans.Count} plans_cancel={_planCancel} " +
            $"town_taken={_taken} rel_deltas={_deltas} raids_won={_raidWon} raids_lost={_raidLost}");
        _decisions = _noTarget = _scouts = _campReq = _campOk = _campFail = _planCancel = _taken = _deltas = _raidWon = _raidLost = 0;
    }
}
