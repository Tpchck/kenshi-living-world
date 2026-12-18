using System.Numerics;
using System.Text.Json;
using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Crime;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// racket (P1, P4; docs/modules/meitou/racket.md): gangs grow by crime. Reads ICrimeObserver (their crimes), IBountyPaymentObserver
/// (a head collected), a census of platoons and towns. Acts: CrimeSystem.AssignBounty on a boss, a real collector platoon
/// (SpawnPlatoon, HoldPlatoon, SendPlatoon) that takes money from the town's real purses or, refused, a relation delta and
/// RequestCampaign; RequestCampaign between gangs for turf. Publishes KmmEvents "bounty" (A boss character slot, B faction, Value amount).
/// </summary>
public sealed class RacketFeature : IKmmFeature
{
    public string Id => "racket";
    public void Register(ModContext c) => c.AddSystem("kmm.racket", _ => new RacketSystem(), SystemAnchor.End);
}

sealed class RacketConfig
{
    public int census_hours = 1;
    public Dictionary<string, double> crime_weights = new();
    public double bounty_at = 40, bounty_base = 3000, bounty_per_point = 120, bounty_max = 40000, bounty_cooldown_days = 10, boss_lost_days = 6;
    public double collect_at = 15, collect_cooldown_days = 6, town_cooldown_days = 12;
    public float small_town_radius = 2200, reach = 30000, arrive_radius = 700;
    public float[] ring = { 100, 400 };
    public double collect_hours = 14;
    public long collector_money = 0;
    public double take_share = 0.15, take_max = 6000, take_min = 200, pay_chance = 0.6, pay_chance_hostile = 0.2;
    public float refuse_delta = -12, turf_delta = -10;
    public double turf_at = 60, turf_ratio = 1.5, turf_cooldown_days = 15, decay_per_day = 0.97;
}

public sealed class RGang
{
    public double Notoriety;                 // a decision number fed by real crimes (ICrimeObserver), decays
    public Dictionary<string, double> Victims = new();   // victim faction id -> crime score (who books the bounty)
    public bool Active;                      // a wanted boss with a bounty
    public string BossName = "";
    public int BountyAmount;
    public string BountyFaction = "";
    public double ActiveSince;
    public double NextBountyDay, NextCollectDay, NextTurfDay;
    public bool HasPos; public float LastX, LastZ;   // where a crime of this gang was last seen (a start place when it has no squad off screen)
    public long Taken;                       // cats really moved to this gang's collectors
    public int Collected;                    // heads the player collected
}

public sealed class RCollector
{
    public int Platoon;
    public string Gang = "", TownKey = "";
    public double DueHour;
}

public sealed class RState
{
    public Dictionary<string, RGang> Gangs = new();
    public List<RCollector> Collectors = new();
    public Dictionary<string, double> TownTaxed = new();   // town key -> day of the last visit
    public int RollCounter;
    public int LastDay = int.MinValue;
}

sealed class RacketSystem : KmmStateSystem<RState>, ITickSystem, IModSaveData, ICrimeObserver, IBountyPaymentObserver
{
    const string Id = "racket";
    const string Tag = "collector:";   // tag value "collector:<gang>:<town key>"; the mod id is shared with other features, so only this prefix is ours
    readonly RacketConfig _cfg = Kmm.Config<RacketConfig>(Id);
    readonly HashSet<string> _first = new();
    readonly object _gate = new();
    string ModId => Kmm.Context.Id;

    // gang data (gang_fates.json: level "gang"): faction id -> (name, chief record)
    Dictionary<string, (string Name, string Chief)>? _gangs;
    Dictionary<string, List<string>>? _campaigns;
    Dictionary<int, string> _idx = new();      // faction index -> gang id
    Dictionary<string, int> _fidx = new();     // faction id -> index
    PopulationSystem? _pop;
    // transient: a loaded squad leader seen committing a crime, by gang (never saved; handles die with the load)
    readonly Dictionary<string, CharacterId> _cand = new();
    readonly Dictionary<string, CharacterId> _boss = new();
    int _lastHour = int.MinValue;
    bool _loadChecked;

    // daily counters
    int _crimes, _crimesSeen, _bounties, _bountyNoBoss, _bountyRefused, _heads, _expired, _collectors, _noBase, _arrived, _paid, _refused, _campaigns2, _turf, _failed;
    long _cats;

    void FirstOk(string call, bool ok, string why = "")
    {
        if (!_first.Add(call + ok)) return;
        Kmm.Log(Id, ok ? $"first {call} ok" : $"first {call} failed: {why}");
    }

    // ---------- data ----------
    void LoadData(PopulationData data)
    {
        if (_gangs != null) return;
        _gangs = new(); _campaigns = new();
        try
        {
            var p = Kmm.DataFile("gang_fates.json");
            if (p != null)
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(p));
                if (doc.RootElement.TryGetProperty("gangs", out var gs))
                    foreach (var g in gs.EnumerateObject())
                    {
                        string level = g.Value.TryGetProperty("level", out var lv) ? lv.GetString() ?? "" : "";
                        if (level != "gang") continue;
                        string name = g.Value.TryGetProperty("name", out var nm) ? nm.GetString() ?? g.Name : g.Name;
                        string chief = g.Value.TryGetProperty("chief", out var ch) ? ch.GetString() ?? "" : "";
                        _gangs[g.Name] = (name, chief);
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
                        foreach (var kind in new[] { "raid", "assault" })
                            if (f.Value.TryGetProperty(kind, out var arr))
                                foreach (var id in arr.EnumerateArray()) if (id.GetString() is { } s) list.Add(s);
                        _campaigns[f.Name] = list;
                    }
            }
        }
        catch (Exception e) { Kmm.Log(Id, "data read failed: " + e.Message); }
        foreach (var fid in _gangs.Keys.ToList())
        {
            int i = data.FactionIndex(fid);
            if (i < 0) { _gangs.Remove(fid); continue; }
            _idx[i] = fid; _fidx[fid] = i;
        }
        Kmm.Log(Id, $"data gangs={_gangs.Count} campaign factions={_campaigns.Count}");
    }

    RGang G(string fid) { if (!State.Gangs.TryGetValue(fid, out var g)) State.Gangs[fid] = g = new RGang(); return g; }

    // ---------- ICrimeObserver: read only; the hourly step acts ----------
    public void CrimeNoted(World world, in CrimeEvent crime)
    {
        try
        {
            FirstOk("ICrimeObserver", true);
            if (_gangs == null) return;
            if (crime.Kind == CrimeEventKind.Pending)
            {
                _crimesSeen++;
                if (!world.Characters.TryResolveNext(crime.Culprit, out int slot) || world.Characters.Cold(slot) is not { } c) return;
                if (!_idx.TryGetValue(c.Faction, out var fid)) return;
                if (crime.VictimFaction == c.Faction) return;
                if (!_cfg.crime_weights.TryGetValue(crime.Code.ToString(), out var w) || w <= 0) return;
                var pop = _pop; string vf = pop?.Data.FactionId(crime.VictimFaction) ?? "";
                lock (_gate)
                {
                    var g = G(fid);
                    g.Notoriety += w; _crimes++;
                    var cp = world.Characters.Next[slot].Position; g.HasPos = true; g.LastX = cp.X; g.LastZ = cp.Z;
                    if (vf != "") g.Victims[vf] = g.Victims.GetValueOrDefault(vf) + w;
                    var sq = c.SquadId >= 0 ? world.Squads.Find(c.SquadId) : null;
                    _cand[fid] = sq != null && !sq.Leader.IsNone ? sq.Leader : crime.Culprit;
                }
            }
            else if (crime.Kind is CrimeEventKind.Expired or CrimeEventKind.Cleared)
            {
                lock (_gate)
                    foreach (var kv in _boss.ToList())
                        if (kv.Value == crime.Culprit && State.Gangs.TryGetValue(kv.Key, out var g) && g.Active)
                        {
                            g.Active = false; g.Notoriety *= 0.5; g.NextBountyDay = world.GameHours / 24.0 + _cfg.bounty_cooldown_days; _expired++;
                            _boss.Remove(kv.Key);
                            Kmm.Log(Id, $"bounty of {g.BossName} ({kv.Key}) ended: {crime.Kind}");
                        }
            }
        }
        catch (Exception e) { _failed++; Kmm.Log(Id, "CrimeNoted failed: " + e.Message); }
    }

    // ---------- IBountyPaymentObserver ----------
    public void BountyPaid(World world, in BountyPayment payment)
    {
        try
        {
            FirstOk("IBountyPaymentObserver", true);
            lock (_gate)
                foreach (var kv in _boss.ToList())
                    if (kv.Value == payment.Target && State.Gangs.TryGetValue(kv.Key, out var g) && g.Active)
                    {
                        g.Active = false; g.Collected++; g.Notoriety = 0;
                        g.NextBountyDay = world.GameHours / 24.0 + _cfg.bounty_cooldown_days; _heads++;
                        _boss.Remove(kv.Key);
                        Kmm.Log(Id, $"acted head_collected {kv.Key} boss {g.BossName} paid {payment.Amount} by faction {payment.PayingFaction}");
                    }
        }
        catch (Exception e) { _failed++; Kmm.Log(Id, "BountyPaid failed: " + e.Message); }
    }

    // ---------- tick ----------
    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int day = (int)Math.Floor(world.GameHours / 24.0);
        if (State.LastDay == int.MinValue) State.LastDay = day;
        if (day != State.LastDay)
        {
            Kmm.Log(Id, $"day {State.LastDay}: crimes_seen={_crimesSeen} crimes_gang={_crimes} bounties={_bounties} no_boss={_bountyNoBoss} refused={_bountyRefused} " +
                $"heads={_heads} bounty_ended={_expired} collectors={_collectors} no_base={_noBase} arrived={_arrived} paid={_paid} refused_towns={_refused} " +
                $"cats_taken={_cats} campaigns={_campaigns2} turf={_turf} failed={_failed} active={State.Gangs.Values.Count(g => g.Active)} gangs={State.Gangs.Count}");
            _crimesSeen = _crimes = _bounties = _bountyNoBoss = _bountyRefused = _heads = _expired = _collectors = _noBase = _arrived = _paid = _refused = _campaigns2 = _turf = _failed = 0;
            _cats = 0;
            foreach (var g in State.Gangs.Values) g.Notoriety *= _cfg.decay_per_day;
            State.LastDay = day;
        }
        int hour = (int)Math.Floor(world.GameHours);
        if (_lastHour != int.MinValue && hour - _lastHour < _cfg.census_hours) return;
        _lastHour = hour;
        try { Step(world); }
        catch (Exception e) { _failed++; Kmm.Log(Id, "step failed: " + e.GetType().Name + " " + e.Message); }
    }

    void Step(World world)
    {
        _pop ??= world.SystemOf<PopulationSystem>();
        if (_pop == null) return;
        var data = _pop.Data;
        LoadData(data);
        if (_gangs!.Count == 0) return;
        double now = world.GameHours, day = now / 24.0;

        if (!_loadChecked)
        {
            _loadChecked = true;
            // platoon ids and holds do not cross a load: release only the holds of our tagged collectors and relink them by tag
            State.Collectors.Clear();
            foreach (var p in world.Platoons.All.OrderBy(x => x.Id).ToList())
            {
                if (!p.ModTags.TryGetValue(ModId, out var tv) || !tv.StartsWith(Tag, StringComparison.Ordinal)) continue;
                var parts = tv.Split(':', 3);
                if (p.HoldOwner == ModId) PopulationSystem.HoldPlatoon(world, p.Id, ModId, false);
                if (parts.Length < 3 || p.Dead) continue;
                var col = new RCollector { Platoon = p.Id, Gang = parts[1], TownKey = parts[2], DueHour = now + _cfg.collect_hours };
                State.Collectors.Add(col);
                ResendCollector(world, data, p, col);
            }
        }

        ResolveBosses(world, data, day);
        Bounties(world, data, day);
        Collectors(world, data, day);
        Turf(world, data, day);
    }

    // ---------- bosses and bounties ----------
    CharacterId ChiefHandle(World world, string fid)
    {
        string chief = _gangs![fid].Chief;
        if (chief == "") return CharacterId.None;
        var e = world.Uniques.Find(chief);
        if (e == null || e.Away || e.Handle.IsNone || !world.Characters.IsAlive(e.Handle)) return CharacterId.None;
        return e.Handle;
    }

    CharacterId LeaderOf(World world, int faction)
    {
        foreach (var s in world.Squads.All.OrderBy(x => x.Id))
            if (s.Faction == faction && !s.Dead && !s.TownOwn && !s.Wild && !s.Leader.IsNone && world.Characters.IsAlive(s.Leader)) return s.Leader;
        return CharacterId.None;
    }

    // after a load: find the active bosses again by name; an active one lost for boss_lost_days ends
    void ResolveBosses(World world, PopulationData data, double day)
    {
        foreach (var (fid, g) in State.Gangs.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            if (!g.Active) continue;
            if (_boss.TryGetValue(fid, out var h) && world.Characters.IsAlive(h)) continue;
            _boss.Remove(fid);
            CharacterId found = CharacterId.None;
            int f = _fidx[fid];
            foreach (var s in world.Squads.All.OrderBy(x => x.Id))
            {
                if (s.Faction != f || s.Dead || s.Leader.IsNone) continue;
                if (world.Characters.TryResolveNext(s.Leader, out int slot) && world.Characters.Cold(slot)?.Name == g.BossName) { found = s.Leader; break; }
            }
            if (!found.IsNone) { _boss[fid] = found; g.ActiveSince = day; continue; }
            if (day - g.ActiveSince > _cfg.boss_lost_days)
            {
                g.Active = false; g.NextBountyDay = day + _cfg.bounty_cooldown_days; _expired++;
                Kmm.Log(Id, $"bounty of {g.BossName} ({fid}) dropped: boss not seen for {_cfg.boss_lost_days} days");
            }
        }
    }

    void Bounties(World world, PopulationData data, double day)
    {
        var crime = world.SystemOf<CrimeSystem>();
        if (crime == null) return;
        foreach (var (fid, g) in State.Gangs.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            if (g.Active || g.Notoriety < _cfg.bounty_at || day < g.NextBountyDay) continue;
            var boss = ChiefHandle(world, fid);
            if (boss.IsNone && _cand.TryGetValue(fid, out var c) && world.Characters.IsAlive(c)) boss = c;
            if (boss.IsNone) boss = LeaderOf(world, _fidx[fid]);
            if (boss.IsNone) { _bountyNoBoss++; continue; }
            if (!world.Characters.TryResolveNext(boss, out int slot) || world.Characters.Cold(slot) is not { } cold) { _bountyNoBoss++; continue; }
            int amount = (int)Math.Min(_cfg.bounty_max, _cfg.bounty_base + g.Notoriety * _cfg.bounty_per_point);
            string? paidBy = null; int got = -1;
            foreach (var v in g.Victims.OrderByDescending(x => x.Value).ThenBy(x => x.Key, StringComparer.Ordinal))
            {
                int vf = data.FactionIndex(v.Key);
                if (vf < 0 || _fidx.ContainsKey(v.Key)) continue;
                try { got = crime.AssignBounty(world, boss, vf, amount); }
                catch (Exception e) { FirstOk("AssignBounty", false, e.Message); got = -1; }
                FirstOk("AssignBounty", got > 0, "returned -1 (no booking faction or not in world)");
                if (got > 0) { paidBy = v.Key; break; }
            }
            if (got <= 0) { _bountyRefused++; g.NextBountyDay = day + 1; continue; }
            g.Active = true; g.BossName = cold.Name; g.BountyAmount = got; g.BountyFaction = paidBy!; g.ActiveSince = day;
            g.Victims.Clear(); _boss[fid] = boss; _bounties++;
            KmmEvents.Publish(world, "bounty", boss.Slot, data.FactionIndex(paidBy!), got, fid);
            Kmm.Log(Id, $"acted AssignBounty gang {fid} ({_gangs![fid].Name}) boss {g.BossName} amount {got} booked by {paidBy} notoriety {g.Notoriety:0}");
        }
    }

    // ---------- collectors: protection money from small towns ----------
    static string SiteKey(TownSite s) => !string.IsNullOrEmpty(s.InstanceId) ? s.InstanceId : (s.Record?.Id ?? s.Index.ToString());

    void Collectors(World world, PopulationData data, double day)
    {
        double hours = world.GameHours;
        // 1. live collectors: arrival or timeout
        foreach (var col in State.Collectors.ToList())
        {
            var p = world.Platoons.Find(col.Platoon);
            if (p == null || p.Dead) { State.Collectors.Remove(col); continue; }
            int s = Array.FindIndex(data.Sites.ToArray(), x => SiteKey(x) == col.TownKey);
            if (s < 0) { Release(world, p, col); continue; }
            var sp = new Vector2(data.Sites[s].Position.X, data.Sites[s].Position.Z);
            float reach = _cfg.arrive_radius + (data.Sites[s].Town?.Radius ?? 0f);
            if (Vector2.Distance(p.Position, sp) <= reach) { _arrived++; Settle(world, data, p, col, s, day); Release(world, p, col); }
            else if (hours >= col.DueHour) Release(world, p, col);
        }
        // 2. new collectors
        if (State.Collectors.Count >= _gangs!.Count) return;
        var census = new Dictionary<int, (Vector2 Sum, int N, int Base)>();
        foreach (var p in world.Platoons.All.OrderBy(x => x.Id))
        {
            if (p.Dead || p.Imprisoned || p.Captive || p.Wild || !_idx.ContainsKey(p.Faction)) continue;
            var c = census.GetValueOrDefault(p.Faction);
            census[p.Faction] = (c.Sum + p.Position, c.N + 1, (p.Campaign == null && !p.Pinned && p.HoldOwner == null && !p.Held) ? p.Id : c.Base);
        }
        foreach (var (fid, g) in State.Gangs.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            if (g.Notoriety < _cfg.collect_at || day < g.NextCollectDay || State.Collectors.Any(c => c.Gang == fid)) continue;
            int gi = _fidx[fid];
            census.TryGetValue(gi, out var cen);
            // start place: a platoon of the gang, else a site it owns, else where its crime was last seen
            Vector2 centre; Vector2 around; int home = -1;
            if (cen.Base != 0) { centre = cen.Sum / cen.N; around = world.Platoons.Find(cen.Base)!.Position; home = world.Platoons.Find(cen.Base)!.Origin; }
            else
            {
                int own = -1;
                for (int s = 0; s < data.Sites.Count && own < 0; s++) if (CampaignTown.OfSite(s).Owner(world, data) == gi) own = s;
                if (own >= 0) { centre = around = new Vector2(data.Sites[own].Position.X, data.Sites[own].Position.Z); home = own; }
                else if (g.HasPos) centre = around = new Vector2(g.LastX, g.LastZ);
                else { _noBase++; continue; }
            }
            int best = -1; float bestD = _cfg.reach;
            for (int s = 0; s < data.Sites.Count; s++)
            {
                var site = data.Sites[s];
                int owner = CampaignTown.OfSite(s).Owner(world, data);
                if (owner < 0 || owner == gi || _idx.ContainsKey(owner) || data.IsPlayerFaction(world, owner) || data.Relations.IsAlly(gi, owner)) continue;
                if ((site.Town?.Radius ?? float.MaxValue) > _cfg.small_town_radius) continue;
                if (State.TownTaxed.TryGetValue(SiteKey(site), out var last) && day - last < _cfg.town_cooldown_days) continue;
                float d = Vector2.Distance(centre, new Vector2(site.Position.X, site.Position.Z));
                if (d < bestD) { bestD = d; best = s; }
            }
            g.NextCollectDay = day + _cfg.collect_cooldown_days;
            if (best < 0) continue;
            SpawnCollector(world, data, fid, gi, best, around, home);
        }
    }

    void SpawnCollector(World world, PopulationData data, string fid, int gi, int site, Vector2 around, int home)
    {
        var templates = FactionTemplates.For(data, gi, "military");
        if (templates.Count == 0) { _failed++; return; }
        string tid = templates[(int)(Kmm.Roll(world, 41, (ulong)State.RollCounter++) * templates.Count) % templates.Count];
        int pid = -1;
        try { pid = _pop!.SpawnPlatoon(world, gi, tid, home, around, _cfg.ring[0], _cfg.ring[1], _cfg.collector_money, 0); }
        catch (Exception e) { FirstOk("SpawnPlatoon", false, e.Message); _failed++; return; }
        FirstOk("SpawnPlatoon", pid >= 0, "returned -1");
        if (pid < 0) { _failed++; return; }
        var pl = world.Platoons.Find(pid);
        if (pl == null) return;
        string tkey = SiteKey(data.Sites[site]);
        pl.ModTags[ModId] = Tag + fid + ":" + tkey;
        var col = new RCollector { Platoon = pid, Gang = fid, TownKey = tkey, DueHour = world.GameHours + _cfg.collect_hours };
        State.Collectors.Add(col); _collectors++;
        bool sent = ResendCollector(world, data, pl, col);
        Kmm.Log(Id, $"acted collector gang {fid} platoon {pid} ({tid}) -> {data.Sites[site].Record?.Name} sent={sent}");
    }

    /// <summary>The squad templates a faction's roaming collector may be made from (one place, to be replaced by the shared lookup).</summary>
    bool ResendCollector(World world, PopulationData data, Platoon p, RCollector col)
    {
        int s = Array.FindIndex(data.Sites.ToArray(), x => SiteKey(x) == col.TownKey);
        if (s < 0) return false;
        bool held = PopulationSystem.HoldPlatoon(world, p.Id, ModId, true);
        FirstOk("HoldPlatoon", held, "refused");
        bool sent = held && PopulationSystem.SendPlatoon(world, p.Id, ModId, new Vector2(data.Sites[s].Position.X, data.Sites[s].Position.Z));
        FirstOk("SendPlatoon", sent, "refused");
        if (!sent && held) PopulationSystem.HoldPlatoon(world, p.Id, ModId, false);
        if (col.DueHour < world.GameHours) col.DueHour = world.GameHours + _cfg.collect_hours;
        return sent;
    }

    void Release(World world, Platoon p, RCollector col)
    {
        PopulationSystem.HoldPlatoon(world, p.Id, ModId, false);
        State.Collectors.Remove(col);
    }

    static long PurseOf(World world, Platoon p) => p.State == PlatoonState.Loaded && p.SquadId >= 0 && world.Squads.Find(p.SquadId) is { } s ? s.Money : p.Money;
    static void AddPurse(World world, Platoon p, long d)
    {
        if (p.State == PlatoonState.Loaded && p.SquadId >= 0 && world.Squads.Find(p.SquadId) is { } s) s.Money = Math.Max(0, s.Money + d);
        else p.Money = Math.Max(0, p.Money + d);
    }

    // the collector reached the town: it pays (real purses move) or it is punished (relation delta, raid request)
    void Settle(World world, PopulationData data, Platoon col, RCollector rc, int site, double day)
    {
        int gi = col.Faction;
        int owner = CampaignTown.OfSite(site).Owner(world, data);
        State.TownTaxed[rc.TownKey] = day;
        var g = G(rc.Gang);
        string town = data.Sites[site].Record?.Name ?? rc.TownKey;
        if (owner < 0) return;
        bool hostile = data.Relations.IsHostile(gi, owner);
        double chance = hostile ? _cfg.pay_chance_hostile : _cfg.pay_chance;
        double roll = Kmm.Roll(world, 43, (ulong)State.RollCounter++);

        // the town's real purses: loaded traders of the town and the town owner's platoons that belong to it and are not loaded
        var purses = new List<(Squad? S, Platoon? P, long M)>();
        foreach (var s in world.Squads.All)
            if (s.Shop != null && s.Town == site && s.Money > 0 && world.Players.Of(s.Faction) == null) purses.Add((s, null, s.Money));
        foreach (var p in world.Platoons.All)
            if (p.Origin == site && p.Faction == owner && p.State != PlatoonState.Loaded && p.Money > 0 && !p.Dead) purses.Add((null, p, p.Money));
        long total = purses.Sum(x => x.M);
        long take = (long)Math.Min(_cfg.take_max, total * _cfg.take_share);

        if (roll < chance && take >= _cfg.take_min)
        {
            long moved = 0;
            foreach (var (s, p, m) in purses)
            {
                long part = (long)Math.Floor((double)take * m / total);
                if (part <= 0) continue;
                if (s != null) s.Money -= part; else p!.Money -= part;
                moved += part;
            }
            AddPurse(world, col, moved);
            g.Taken += moved; g.Notoriety += 1; _paid++; _cats += moved;
            FirstOk("Squad.Money/Platoon.Money", true);
            Kmm.Log(Id, $"acted protection_paid gang {rc.Gang} town {town} owner {data.FactionId(owner)} cats {moved} from {purses.Count} purses");
            return;
        }
        _refused++;
        try
        {
            PlayerRelations.Add(world, data.Relations, gi, owner, _cfg.refuse_delta, new RelationCause(RelationCauseType.Deed), "racket refused");
            FirstOk("PlayerRelations.Add", true);
        }
        catch (Exception e) { FirstOk("PlayerRelations.Add", false, e.Message); }
        bool ok = RequestRaid(world, data, rc.Gang, gi, site);
        Kmm.Log(Id, $"acted protection_refused gang {rc.Gang} town {town} owner {data.FactionId(owner)} purse {total} roll {roll:0.00}/{chance:0.00} raid_requested={ok}");
    }

    bool RequestRaid(World world, PopulationData data, string fid, int gi, int site)
    {
        if (_campaigns == null || !_campaigns.TryGetValue(fid, out var list)) return false;
        var ids = list.Where(i => _pop!.CampaignOf(i) != null).ToList();
        if (ids.Count == 0) return false;
        string camp = ids[(int)(Kmm.Roll(world, 47, (ulong)State.RollCounter++) * ids.Count) % ids.Count];
        bool ok = false;
        try { ok = _pop!.RequestCampaign(world, gi, camp, CampaignTown.OfSite(site), 0f); FirstOk("RequestCampaign", ok, "refused"); }
        catch (Exception e) { FirstOk("RequestCampaign", false, e.Message); }
        if (ok) { _campaigns2++; KmmEvents.Publish(world, "campaign", gi, site, 0, camp); }
        return ok;
    }

    // ---------- turf: a gang takes another gang's town by force ----------
    void Turf(World world, PopulationData data, double day)
    {
        var men = new Dictionary<int, int>();
        foreach (var p in world.Platoons.All)
            if (!p.Dead && !p.Imprisoned && !p.Captive && _idx.ContainsKey(p.Faction)) men[p.Faction] = men.GetValueOrDefault(p.Faction) + Math.Max(p.Size, 1);
        foreach (var (fid, g) in State.Gangs.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            if (g.Notoriety < _cfg.turf_at || day < g.NextTurfDay) continue;
            int gi = _fidx[fid]; int mine = men.GetValueOrDefault(gi);
            if (mine <= 0) continue;
            int best = -1; double bestR = _cfg.turf_ratio;
            for (int s = 0; s < data.Sites.Count; s++)
            {
                int owner = CampaignTown.OfSite(s).Owner(world, data);
                if (owner < 0 || owner == gi || !_idx.ContainsKey(owner) || !data.Relations.IsHostile(gi, owner)) continue;
                double r = mine / (double)Math.Max(men.GetValueOrDefault(owner), 1);
                if (r >= bestR) { bestR = r; best = s; }
            }
            g.NextTurfDay = day + _cfg.turf_cooldown_days;
            if (best < 0) continue;
            int o = CampaignTown.OfSite(best).Owner(world, data);
            try { PlayerRelations.Add(world, data.Relations, gi, o, _cfg.turf_delta, new RelationCause(RelationCauseType.Deed), "racket turf"); } catch { }
            bool ok = RequestRaid(world, data, fid, gi, best);
            _turf++;
            Kmm.Log(Id, $"acted turf gang {fid} -> {data.Sites[best].Record?.Name} (held by {data.FactionId(o)}) ratio {bestR:0.0} raid_requested={ok}");
        }
    }
}
