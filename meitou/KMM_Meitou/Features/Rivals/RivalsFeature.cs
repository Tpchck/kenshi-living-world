using System.Numerics;
using System.Text.Json;
using Meitou.Data.Gameplay;
using Meitou.Data.Gameplay.Bodies;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Ai;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// rivals (P4, docs/modules/meitou/rivals.md): three small parts, each with its own switch. Expeditions: a rich faction sends a real
/// platoon to a relic lair and back; the relic rides in its leader's pack. Recruiters: a rival takes the best bar recruit (Defect).
/// Elite: a rich faction at enmity with a grown player fields its elite squad.
/// </summary>
public sealed class RivalsFeature : IKmmFeature
{
    public string Id => "rivals";
    public void Register(ModContext c) => c.AddSystem("kmm.rivals", _ => new RivalsSystem(), SystemAnchor.End);
}

sealed class RivalsConfig
{
    public ExpCfg expedition = new();
    public RecCfg recruit = new();
    public EliteCfg elite = new();

    public sealed class ExpCfg
    {
        public bool enabled = true; public double first_day = 3, every_days = 6, jitter_days = 3;
        public int max_active = 2, members = 5, max_champions = 4; public double max_days = 25, min_wealth = 900;
        public float relic_quality = 60, arrive_dist = 600; public float[] spawn_ring = { 150, 500 };
    }
    public sealed class RecCfg
    {
        public bool enabled = true; public string template_prefix = "Recruits list"; public float near_r = 4000;
        public double race_hours_min = 24, race_hours_max = 48, week_days = 7, min_skill = 8; public int max_per_week = 1;
        public string wander_package = "2675-gamedata.base"; public List<string> factions = new();
    }
    public sealed class EliteCfg
    {
        public bool enabled = true; public double min_wealth = 1500, refill_days = 21, rest_hours = 12; public int top_two = 3, squad_size = 5;
        public float neighbour_r = 9000, ring_min = 150, ring_max = 500;
        public List<Unit> units = new();
    }
    public sealed class Unit { public string faction = "", name = "", squad = ""; }
}

sealed class Expedition
{
    public int Seq; public string Faction = ""; public int FactionIdx; public int Site = -1; public string SiteSid = "", SiteGroup = "";
    public float X, Z, HomeX, HomeZ; public int Phase; public double StartDay; public string Relic = ""; public bool NeedCarry;
}

sealed class EliteLeg { public bool AtBase; public double GoOn = -1; }

sealed class RivalsState
{
    public double NextExpDay = -1;
    public int Roll;
    public List<Expedition> Exps = new();
    public List<Expedition> Champions = new();
    public List<double> TakenDays = new();
    public int ExpSeq;
    /// <summary>Elite slots "factionId#n" -> game day the squad was last seen lost (-1: never lost / alive).</summary>
    public Dictionary<string, double> EliteLost = new();
    public Dictionary<string, EliteLeg> EliteLegs = new();     // by tag: where it walks, and the hour it goes on
}

sealed class RivalsSystem : KmmStateSystem<RivalsState>, ITickSystem, IModSaveData, IPlatoonObserver, IRecruitObserver
{
    const string Id = "rivals", ExpPrefix = "exp:", ElitePrefix = "elite:";
    readonly RivalsConfig _cfg = Kmm.Config<RivalsConfig>(Id);
    readonly HashSet<string> _first = new();
    string ModId => Kmm.Context.Id;
    PopulationSystem? _pop;
    int _lastHour = int.MinValue, _lastDay = int.MinValue;
    bool _loaded, _loadChecked;

    // data of the build (conductor.json wealth and exotic flag; relicrace.json lairs and relics; budget.json)
    readonly Dictionary<string, double> _wealth = new();
    readonly HashSet<string> _exotic = new();
    readonly List<(string Sid, string Name, float X, float Z, string G)> _lairs = new();
    readonly List<(string Sid, string G, int Tier)> _relics = new();
    readonly HashSet<string> _whMods = new(StringComparer.OrdinalIgnoreCase);
    double _shareMax = 0.02;

    // recruit races of this run (not saved: after a load the races start again)
    readonly Dictionary<CharacterId, double> _races = new();
    readonly Dictionary<string, bool> _recTemplate = new();

    // daily counters
    int _expStart, _expArrive, _expBack, _expLost, _expCarry, _expNoRelic, _expDeniedBudget, _expFail;
    int _raceStart, _raceTaken, _raceKept, _raceLapsed, _raceFail;
    int _eliteGate, _eliteSpawn, _eliteFail, _eliteLost, _eliteMove;

    void FirstOk(string call, bool ok, string why = "")
    {
        if (!_first.Add(call)) return;
        Kmm.Log(Id, ok ? $"first {call} ok" : $"first {call} failed: {why}");
    }

    // ---------------------------------------------------------------- observers
    // Tagged platoons of this run by tag; rebuilt lazily after any platoon change (ids change at every load, the tag is what links).
    readonly Dictionary<string, int> _byTag = new();
    bool _tagsDirty = true;

    void Tags(World world)
    {
        if (!_tagsDirty) return;
        _tagsDirty = false; _byTag.Clear();
        foreach (var p in world.Platoons.All)
            if (p.ModTags.TryGetValue(ModId, out var t) && (t.StartsWith(ExpPrefix) || t.StartsWith(ElitePrefix))) _byTag[t] = p.Id;
    }

    Platoon? ByTag(World world, string tag)
    {
        Tags(world);
        return _byTag.TryGetValue(tag, out var id) && world.Platoons.Find(id) is { } p
            && p.ModTags.TryGetValue(ModId, out var t) && t == tag ? p : null;
    }

    static string ExpTag(Expedition e) => ExpPrefix + e.Seq;

    public void PlatoonChanged(World world, in PlatoonNotice n)
    {
        try
        {
            var p = n.Platoon;
            if (!p.ModTags.TryGetValue(ModId, out var t)) return;
            bool exp = t.StartsWith(ExpPrefix), elite = t.StartsWith(ElitePrefix);
            if (!exp && !elite) return;
            if (n.Kind is PlatoonEvent.Added or PlatoonEvent.Removed) _tagsDirty = true;
            if (elite)
            {
                if (n.Kind == PlatoonEvent.Arrived)
                {
                    // it rests where it came to; the hourly step sends it on
                    if (State.EliteLegs.TryGetValue(t, out var leg) && leg.GoOn < 0)
                        leg.GoOn = world.GameHours + _cfg.elite.rest_hours * (0.5 + Kmm.Roll(world, 43, (ulong)State.Roll++));
                }
                else if (n.Kind == PlatoonEvent.Removed)
                {
                    string slot = t[ElitePrefix.Length..];
                    State.EliteLost[slot] = world.GameHours / 24.0; State.EliteLegs.Remove(t);
                    _eliteLost++;
                    Kmm.Log(Id, $"elite_lost slot {slot} platoon {p.Id} gone {n.Gone}");
                }
                return;
            }
            if (n.Kind == PlatoonEvent.Arrived)
            {
                var e = State.Exps.FirstOrDefault(x => ExpTag(x) == t);
                if (e == null) return;
                if (e.Phase == 0)
                {
                    e.Phase = 1; _expArrive++;
                    if (e.Relic.Length > 0) e.NeedCarry = true;
                    bool sent = PopulationSystem.SendPlatoon(world, p.Id, ModId, new Vector2(e.HomeX, e.HomeZ));
                    FirstOk("SendPlatoon(home)", sent, "refused");
                    KmmEvents.Publish(world, "expedition", e.FactionIdx, e.Site, 0, "back");
                    Kmm.Log(Id, $"acted expedition_back platoon {p.Id} faction {e.Faction} lair {e.SiteSid} relic {(e.Relic.Length > 0 ? e.Relic : "none")}");
                }
                else if (e.Phase == 1)
                {
                    e.Phase = 2; _expBack++;
                    PopulationSystem.HoldPlatoon(world, p.Id, ModId, false);
                    State.Exps.Remove(e);
                    if (e.Relic.Length > 0) State.Champions.Add(e);
                    Kmm.Log(Id, $"acted expedition_home platoon {p.Id} faction {e.Faction} champion={(e.Relic.Length > 0)}");
                }
            }
            else if (n.Kind == PlatoonEvent.Removed)
            {
                var e = State.Exps.FirstOrDefault(x => ExpTag(x) == t) ?? State.Champions.FirstOrDefault(x => ExpTag(x) == t);
                if (e == null) return;
                State.Exps.Remove(e); State.Champions.Remove(e);
                _expLost++;
                KmmEvents.Publish(world, "expedition", e.FactionIdx, e.Site, 0, "lost");
                Kmm.Log(Id, $"expedition_lost platoon {p.Id} faction {e.Faction} phase {e.Phase} relic {(e.Relic.Length > 0 ? e.Relic : "none")} gone {n.Gone}");
            }
        }
        catch (Exception ex) { _expFail++; Kmm.Log(Id, "platoon observer failed: " + ex.Message); }
    }

    public void RecruitChanged(World world, in RecruitChange change)
    {
        if (change.Joined && _races.Remove(change.Character)) _raceKept++;
    }

    // ---------------------------------------------------------------- tick
    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int day = (int)Math.Floor(world.GameHours / 24.0);
        if (_lastDay == int.MinValue) _lastDay = day;
        if (day != _lastDay)
        {
            Kmm.Log(Id, $"day {_lastDay}: exp_start={_expStart} exp_arrive={_expArrive} exp_back={_expBack} exp_lost={_expLost} exp_carry={_expCarry} " +
                $"exp_no_relic={_expNoRelic} exp_denied_budget={_expDeniedBudget} exp_fail={_expFail} exp_live={State.Exps.Count} champions={State.Champions.Count} | " +
                $"race_start={_raceStart} race_taken={_raceTaken} race_kept={_raceKept} race_lapsed={_raceLapsed} race_fail={_raceFail} races={_races.Count} | " +
                $"elite_spawn={_eliteSpawn} elite_lost={_eliteLost} elite_move={_eliteMove} elite_fail={_eliteFail} elites={_byTag.Keys.Count(k => k.StartsWith(ElitePrefix))}");
            _expStart = _expArrive = _expBack = _expLost = _expCarry = _expNoRelic = _expDeniedBudget = _expFail = 0;
            _raceStart = _raceTaken = _raceKept = _raceLapsed = _raceFail = _eliteGate = _eliteSpawn = _eliteFail = _eliteLost = _eliteMove = 0;
            _lastDay = day;
        }

        _pop ??= world.SystemOf<PopulationSystem>();
        if (_pop == null) return;
        try { TryCarry(world); } catch (Exception e) { _expFail++; Kmm.Log(Id, "carry failed: " + e.Message); }

        int hour = (int)Math.Floor(world.GameHours);
        if (hour == _lastHour) return;
        _lastHour = hour;
        try
        {
            LoadData();
            if (!_loadChecked)
            {
                _loadChecked = true;
                // an expedition of the save keeps its hold; one that the save lost (platoon gone) leaves the list
                _tagsDirty = true;
                State.Exps.RemoveAll(e => ByTag(world, ExpTag(e)) == null);
                State.Champions.RemoveAll(e => ByTag(world, ExpTag(e)) == null);
            }
            double days = world.GameHours / 24.0;
            if (_cfg.expedition.enabled) ExpeditionStep(world, _pop, days);
            if (_cfg.recruit.enabled) RecruitStep(world, _pop, days);
            if (_cfg.elite.enabled) EliteStep(world, _pop, days);
        }
        catch (Exception e) { Kmm.Log(Id, "step failed: " + e); }
    }

    // ---------------------------------------------------------------- data
    void LoadData()
    {
        if (_loaded) return;
        _loaded = true;
        try
        {
            if (Kmm.DataFile("conductor.json") is { } cp)
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(cp));
                if (doc.RootElement.TryGetProperty("factions", out var fs))
                    foreach (var f in fs.EnumerateObject())
                    {
                        if (f.Value.TryGetProperty("wealth", out var w) && w.TryGetDouble(out var wd)) _wealth[f.Name] = wd;
                        if (f.Value.TryGetProperty("relic", out var r) && r.ValueKind == JsonValueKind.String) _exotic.Add(f.Name);
                    }
            }
            if (Kmm.DataFile("relicrace.json") is { } rp)
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(rp));
                foreach (var s in doc.RootElement.GetProperty("sites").EnumerateArray())
                    _lairs.Add((s.GetProperty("sid").GetString() ?? "", s.GetProperty("name").GetString() ?? "", s.GetProperty("x").GetSingle(),
                        s.GetProperty("z").GetSingle(), s.GetProperty("g").GetString() ?? ""));
                foreach (var r in doc.RootElement.GetProperty("relics").EnumerateArray())
                    foreach (var g in r.GetProperty("g").EnumerateArray())
                        _relics.Add((r.GetProperty("sid").GetString() ?? "", g.GetString() ?? "", r.GetProperty("tier").GetInt32()));
            }
            if (Kmm.DataFile("budget.json") is { } bp)
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(bp));
                if (doc.RootElement.TryGetProperty("share_max", out var sm)) _shareMax = sm.GetDouble();
                if (doc.RootElement.TryGetProperty("wh_mods", out var wm))
                    foreach (var m in wm.EnumerateArray()) if (m.GetString() is { } s) _whMods.Add(s);
            }
            Kmm.Log(Id, $"data wealth={_wealth.Count} exotic={_exotic.Count} lairs={_lairs.Count} relic_rows={_relics.Count} wh_mods={_whMods.Count} share_max={_shareMax}");
        }
        catch (Exception e) { Kmm.Log(Id, "data read failed: " + e.Message); }
    }

    static string ModOfSid(string sid) { int i = sid.IndexOf('-'); return i >= 0 ? sid[(i + 1)..] : sid; }

    // ---------------------------------------------------------------- expeditions
    void ExpeditionStep(World world, PopulationSystem pop, double days)
    {
        var cfg = _cfg.expedition;
        var data = pop.Data;
        // an expedition that has been out too long goes back to the faction's own AI (hold released)
        foreach (var e in State.Exps.ToList())
            if (days - e.StartDay > cfg.max_days)
            {
                if (ByTag(world, ExpTag(e)) is { } tp) PopulationSystem.HoldPlatoon(world, tp.Id, ModId, false);
                State.Exps.Remove(e);
                Kmm.Log(Id, $"expedition_timeout {ExpTag(e)} faction {e.Faction} phase {e.Phase}");
            }

        if (State.NextExpDay < 0) State.NextExpDay = cfg.first_day;
        if (days < State.NextExpDay || _lairs.Count == 0) return;
        State.NextExpDay = days + cfg.every_days + (Kmm.Roll(world, 21, (ulong)State.Roll++) * 2 - 1) * cfg.jitter_days;
        if (State.Exps.Count >= cfg.max_active) return;

        // the champions of the world stay inside the origin budget: at most share_max of the live non-player platoons, and max_champions
        int live = world.Platoons.All.Count(p => !p.Dead && !p.Wild && !data.IsPlayerFaction(world, p.Faction));
        int budgetCap = Math.Min(cfg.max_champions, (int)Math.Floor(_shareMax * live));
        int carried = State.Champions.Count + State.Exps.Count(e => e.Relic.Length > 0);

        // faction: richest by a weighted roll among those with enough wealth and a free roaming platoon of size
        var cand = new List<(int F, string Id, double W)>();
        for (int f = 0; f < data.Factions.Count; f++)
        {
            string fid = data.FactionId(f) ?? "";
            if (!_wealth.TryGetValue(fid, out var w) || w < cfg.min_wealth || data.IsPlayerFaction(world, f)) continue;
            if (State.Exps.Any(e => e.FactionIdx == f) || State.Champions.Any(e => e.FactionIdx == f)) continue;
            cand.Add((f, fid, w));
        }
        if (cand.Count == 0) return;
        double tot = cand.Sum(c => c.W), r = Kmm.Roll(world, 22, (ulong)State.Roll++) * tot, acc = 0;
        var pick = cand[^1];
        foreach (var c in cand) { acc += c.W; if (r < acc) { pick = c; break; } }

        var held = new List<int>();
        for (int i = 0; i < data.Sites.Count; i++) if (data.FactionOfSite(i) == pick.F) held.Add(i);
        if (held.Count == 0) return;
        // lair: one of the third of lairs nearest to any town of the faction; home: the faction's town nearest to that lair
        Vector2 SitePos(int i) { var sp = data.Sites[i].Position; return new Vector2(sp.X, sp.Z); }
        float Near(Vector2 q) => held.Min(i => Vector2.DistanceSquared(SitePos(i), q));
        bool exotic = _exotic.Contains(pick.Id);
        var lairs = _lairs.OrderBy(l => Near(new Vector2(l.X, l.Z))).Take(Math.Max(4, _lairs.Count / 3)).ToList();
        var lair = lairs[(int)(Kmm.Roll(world, 23, (ulong)State.Roll++) * lairs.Count) % lairs.Count];
        var lairAt = new Vector2(lair.X, lair.Z);
        int home = held.OrderBy(i => Vector2.DistanceSquared(SitePos(i), lairAt)).ThenBy(i => i).First();
        var homeAt = SitePos(home);
        var templates = FactionTemplates.For(data, pick.F, "military");
        if (templates.Count == 0) { Kmm.Log(Id, $"expedition none: {pick.Id} has no roaming military template"); return; }
        string tid = templates[(int)(Kmm.Roll(world, 25, (ulong)State.Roll++) * templates.Count) % templates.Count];

        string relic = "";
        if (carried >= budgetCap) _expDeniedBudget++;
        else
        {
            var taken = new HashSet<string>(State.Champions.Concat(State.Exps).Select(e => e.Relic));
            var opts = _relics.Where(x => x.G == lair.G && !taken.Contains(x.Sid) && (exotic || !_whMods.Contains(ModOfSid(x.Sid)))).Select(x => x.Sid).Distinct().ToList();
            if (opts.Count > 0) relic = opts[(int)(Kmm.Roll(world, 24, (ulong)State.Roll++) * opts.Count) % opts.Count];
        }
        if (relic.Length == 0) _expNoRelic++;

        int pid;
        try
        {
            pid = pop.SpawnPlatoon(world, pick.F, tid, home, homeAt, cfg.spawn_ring[0], cfg.spawn_ring[1], 0, cfg.members);
            FirstOk("SpawnPlatoon", pid >= 0, "no walkable point, unknown template or faction");
        }
        catch (Exception e) { FirstOk("SpawnPlatoon", false, e.Message); _expFail++; return; }
        if (pid < 0) { _expFail++; return; }
        var pl = world.Platoons.Find(pid);
        if (pl == null) { _expFail++; return; }
        var ex = new Expedition { Seq = ++State.ExpSeq, Faction = pick.Id, FactionIdx = pick.F, SiteSid = lair.Sid, SiteGroup = lair.G,
            X = lair.X, Z = lair.Z, HomeX = homeAt.X, HomeZ = homeAt.Y, StartDay = days, Relic = relic };
        pl.ModTags[ModId] = ExpTag(ex);
        _tagsDirty = true;
        bool held2 = PopulationSystem.HoldPlatoon(world, pid, ModId, true);
        FirstOk("HoldPlatoon", held2, "refused");
        bool sent = held2 && PopulationSystem.SendPlatoon(world, pid, ModId, lairAt);
        FirstOk("SendPlatoon(lair)", sent, "refused");
        if (!sent) { _expFail++; if (held2) PopulationSystem.HoldPlatoon(world, pid, ModId, false); return; }

        int site = -1; float sb = 1500 * 1500;
        for (int i = 0; i < data.Sites.Count; i++)
        {
            float d = Vector2.DistanceSquared(SitePos(i), lairAt);
            if (d < sb) { sb = d; site = i; }
        }
        ex.Site = site;
        State.Exps.Add(ex);
        _expStart++;
        KmmEvents.Publish(world, "expedition", pick.F, site, 0, "out");
        Kmm.Log(Id, $"acted expedition_out {ExpTag(ex)} platoon {pid} faction {pick.Id} template {tid} size {pl.Size} from town {data.Sites[home].Record?.Name} lair {lair.Sid} ({lair.Name}) relic {(relic.Length > 0 ? relic : "none")} budget {carried}/{budgetCap}");
    }

    // The relic goes into the leader's pack when the lair is reached: at once for a platoon with stored members, else when it first loads.
    void GiveRelic(World world, Expedition e) { if (e.Relic.Length > 0) e.NeedCarry = true; }

    void TryCarry(World world)
    {
        if (_pop == null) return;
        foreach (var e in State.Exps.Concat(State.Champions).ToList())
        {
            if (!e.NeedCarry) continue;
            var p = ByTag(world, ExpTag(e));
            if (p == null) { e.NeedCarry = false; continue; }
            global::Meitou.Simulation.Items.Inventory? inv = null;
            if (p.State == PlatoonState.Loaded && p.SquadId >= 0 && world.Squads.Find(p.SquadId) is { } sq)
            {
                var id = sq.Leader;
                if (!id.IsNone && world.Characters.IsAlive(id)) inv = world.Characters.Cold(id.Slot)?.Inventory;
            }
            else if (p.Stored is { } st)
            {
                var m = st.Members.FirstOrDefault(x => x.Leader) ?? st.Members.FirstOrDefault();
                inv = m?.Cold.Inventory;
            }
            if (inv == null) continue;   // not loaded yet and no stored members: try again later
            e.NeedCarry = false;
            var item = _pop.Data.Items.Create(e.Relic, 1, _cfg.expedition.relic_quality);
            bool ok = item != null && inv.Add(item);
            FirstOk("Inventory.Add(relic)", ok, item == null ? "unknown item record " + e.Relic : "no room in the pack");
            if (ok) { _expCarry++; Kmm.Log(Id, $"acted relic_carry {ExpTag(e)} relic {e.Relic}"); }
            else { _expFail++; e.Relic = ""; }
        }
    }

    // ---------------------------------------------------------------- recruiters
    bool IsRecruitSquad(PopulationData data, Squad s)
    {
        if (_recTemplate.TryGetValue(s.TemplateId, out var b)) return b;
        b = data.Db.Find(s.TemplateId)?.Name?.StartsWith(_cfg.recruit.template_prefix, StringComparison.OrdinalIgnoreCase) == true;
        _recTemplate[s.TemplateId] = b;
        return b;
    }

    double Skill(CharacterCold c) => c.Stats is { } st ? (st[StatsEnumerated.MeleeAttack] + st[StatsEnumerated.MeleeDefence]) / 2.0 : 0;

    void RecruitStep(World world, PopulationSystem pop, double days)
    {
        var cfg = _cfg.recruit;
        var data = pop.Data;
        // settle the races whose time has come
        foreach (var kv in _races.ToList())
        {
            if (world.GameHours < kv.Value) continue;
            _races.Remove(kv.Key);
            Take(world, pop, kv.Key, days);
        }
        if (_races.Count > 0) return;   // one race at a time
        State.TakenDays.RemoveAll(d => days - d > cfg.week_days);
        if (State.TakenDays.Count >= cfg.max_per_week) return;

        // the player's position: the first living member of a player squad
        Vector2? at = null;
        var hot = world.Characters.Previous;
        foreach (var s in world.Squads.All.OrderBy(x => x.Id))
        {
            if (s.Dead || !data.IsPlayerFaction(world, s.Faction)) continue;
            foreach (var id in s.Members)
                if (world.Characters.IsAlive(id)) { var p3 = hot[id.Slot].Position; at = new Vector2(p3.X, p3.Z); break; }
            if (at != null) break;
        }
        if (at == null) return;

        CharacterId best = CharacterId.None; double bs = cfg.min_skill;
        foreach (var s in world.Squads.All.OrderBy(x => x.Id))
        {
            if (s.Dead || s.Members.Count == 0 || data.IsPlayerFaction(world, s.Faction) || !IsRecruitSquad(data, s)) continue;
            foreach (var id in s.Members)
            {
                if (!world.Characters.IsAlive(id)) continue;
                var p3 = hot[id.Slot].Position;
                if (Vector2.Distance(at.Value, new Vector2(p3.X, p3.Z)) > cfg.near_r) continue;
                double k = world.Characters.Cold(id.Slot) is { } c ? Skill(c) : 0;
                if (k > bs) { bs = k; best = id; }
            }
        }
        if (best.IsNone) return;
        double hours = cfg.race_hours_min + Kmm.Roll(world, 31, (ulong)State.Roll++) * (cfg.race_hours_max - cfg.race_hours_min);
        _races[best] = world.GameHours + hours;
        _raceStart++;
        Kmm.Log(Id, $"race_start skill {bs:0} hours {hours:0}");
    }

    void Take(World world, PopulationSystem pop, CharacterId id, double days)
    {
        var data = pop.Data;
        var cfg = _cfg.recruit;
        if (!world.Characters.IsAlive(id) || !world.Characters.TryResolveNext(id, out int slot) || world.Characters.Cold(slot) is not { } cold) { _raceLapsed++; return; }
        if (data.IsPlayerFaction(world, cold.Faction)) { _raceKept++; return; }
        var fs = cfg.factions.Select(data.FactionIndex).Where(f => f >= 0 && f != cold.Faction && !data.IsPlayerFaction(world, f)).ToList();
        if (fs.Count == 0) { _raceFail++; return; }
        int f = fs[(int)(Kmm.Roll(world, 32, (ulong)State.Roll++) * fs.Count) % fs.Count];
        string name = cold.Name;
        bool ok = Defection.Defect(world, data, id, f);
        FirstOk("Defect", ok, "refused (caged, slave, unique claimed or parallel phase)");
        if (!ok) { _raceFail++; return; }
        int squad = world.Characters.Cold(slot)?.SquadId ?? -1;
        if (squad >= 0 && cfg.wander_package.Length > 0)
            world.Commands.Enqueue(new ChangeAi(squad, cfg.wander_package) { Tick = world.Tick + 1 });
        State.TakenDays.Add(days);
        _raceTaken++;
        Kmm.Log(Id, $"acted Defect recruit {name} to faction {data.FactionId(f)} squad {squad}");
    }

    // ---------------------------------------------------------------- elite
    // The richest factions keep elite squads of their own: one for each faction with wealth >= min_wealth, two for the `top_two` richest. A squad is a
    // persistent platoon based at the faction's strongest town (largest radius of the towns it holds) that walks between that town and the faction's
    // other towns near it. A lost squad is refilled `refill_days` after the loss, only while the base town is still held. Nothing reads the player.
    void EliteStep(World world, PopulationSystem pop, double days)
    {
        var cfg = _cfg.elite;
        var data = pop.Data;
        Tags(world);
        var rich = new List<(int F, string Id, double W)>();
        for (int f = 0; f < data.Factions.Count; f++)
        {
            string fid = data.FactionId(f) ?? "";
            if (_wealth.TryGetValue(fid, out var w) && w >= cfg.min_wealth && !data.IsPlayerFaction(world, f)) rich.Add((f, fid, w));
        }
        rich = rich.OrderByDescending(r => r.W).ThenBy(r => r.F).ToList();
        for (int rank = 0; rank < rich.Count; rank++)
        {
            var (f, fid, _) = rich[rank];
            int want = rank < cfg.top_two ? 2 : 1;
            int baseSite = StrongestTown(data, f);
            for (int n = 0; n < want; n++)
            {
                string slot = fid + "#" + n, tag = ElitePrefix + slot;
                var live = ByTag(world, tag);
                if (baseSite < 0)
                {
                    // the base is lost: the squad goes back to its faction's own AI and is not refilled
                    if (live != null && live.HoldOwner == ModId) PopulationSystem.HoldPlatoon(world, live.Id, ModId, false);
                    continue;
                }
                if (live != null)
                {
                    if (live.HoldOwner != ModId && !live.Held) { if (PopulationSystem.HoldPlatoon(world, live.Id, ModId, true)) EliteNext(world, live, tag); }
                    else if (State.EliteLegs.TryGetValue(tag, out var leg) && leg.GoOn >= 0 && world.GameHours >= leg.GoOn) EliteNext(world, live, tag);
                    continue;
                }
                if (State.EliteLost.TryGetValue(slot, out var lost) && lost >= 0 && days - lost < cfg.refill_days) continue;
                _eliteGate++;
                SpawnElite(world, pop, f, fid, slot, tag, baseSite);
            }
        }
    }

    static int StrongestTown(PopulationData data, int f)
    {
        int best = -1; float r = -1;
        for (int i = 0; i < data.Sites.Count; i++)
        {
            if (data.FactionOfSite(i) != f) continue;
            float rad = data.Sites[i].Town?.Radius ?? 0;
            if (data.Sites[i].Town?.Type == TownType.Town) rad += 100000;   // a real town before any camp, mine or outpost
            if (rad > r) { r = rad; best = i; }
        }
        return best;
    }

    void SpawnElite(World world, PopulationSystem pop, int f, string fid, string slot, string tag, int baseSite)
    {
        var cfg = _cfg.elite; var data = pop.Data;
        string? tid = null; string name = fid;
        var unit = cfg.units.FirstOrDefault(u => u.faction == fid);
        if (unit != null && data.Db.Find(unit.squad) != null) { tid = unit.squad; name = unit.name; }
        else
        {
            var t = FactionTemplates.For(data, f, "military");
            if (t.Count > 0) tid = t[(int)(Kmm.Roll(world, 41, (ulong)State.Roll++) * t.Count) % t.Count];
        }
        if (tid == null) { _eliteFail++; FirstOk("SpawnPlatoon(elite)", false, "no template for " + fid); return; }
        var bp = data.Sites[baseSite].Position;
        int pid = pop.SpawnPlatoon(world, f, tid, baseSite, new Vector2(bp.X, bp.Z), cfg.ring_min, cfg.ring_max, 0, cfg.squad_size);
        FirstOk("SpawnPlatoon(elite)", pid >= 0, "unknown template " + tid + " or no walkable point");
        if (pid < 0) { _eliteFail++; return; }
        var pl = world.Platoons.Find(pid);
        if (pl == null) { _eliteFail++; return; }
        pl.ModTags[ModId] = tag;
        _tagsDirty = true;
        State.EliteLost[slot] = -1;
        _eliteSpawn++;
        Kmm.Log(Id, $"acted elite_spawn {name} {tag} platoon {pid} template {tid} base {data.Sites[baseSite].Record?.Name}");
        if (PopulationSystem.HoldPlatoon(world, pid, ModId, true)) EliteNext(world, pl, tag);
        else { _eliteFail++; FirstOk("HoldPlatoon(elite)", false, "refused"); }
    }

    // Next leg of an elite squad's round: from the base to one of the faction's other towns near it, and back.
    void EliteNext(World world, Platoon p, string tag)
    {
        var pop = _pop; if (pop == null) return;
        var data = pop.Data;
        int baseSite = StrongestTown(data, p.Faction);
        if (baseSite < 0) { PopulationSystem.HoldPlatoon(world, p.Id, ModId, false); return; }
        var bp = data.Sites[baseSite].Position; var b2 = new Vector2(bp.X, bp.Z);
        var near = new List<int>();
        for (int i = 0; i < data.Sites.Count; i++)
        {
            if (i == baseSite || data.FactionOfSite(i) != p.Faction) continue;
            var sp = data.Sites[i].Position;
            if (Vector2.Distance(b2, new Vector2(sp.X, sp.Z)) <= _cfg.elite.neighbour_r) near.Add(i);
        }
        Vector2 target = b2;
        // from the base to a neighbour, from a neighbour back to the base
        if (!State.EliteLegs.TryGetValue(tag, out var leg)) State.EliteLegs[tag] = leg = new EliteLeg { AtBase = true };
        if (near.Count == 0) { PopulationSystem.HoldPlatoon(world, p.Id, ModId, true); leg.GoOn = -1; leg.AtBase = true; return; }   // its only town: it stands guard there
        if (leg.AtBase)
        {
            int k = near[(int)(Kmm.Roll(world, 42, (ulong)State.Roll++) * near.Count) % near.Count];
            var sp = data.Sites[k].Position; target = new Vector2(sp.X, sp.Z);
        }
        bool sent = PopulationSystem.SendPlatoon(world, p.Id, ModId, target);
        FirstOk("SendPlatoon(elite)", sent, "refused");
        leg.GoOn = -1;
        if (sent) { leg.AtBase = !leg.AtBase; _eliteMove++; Kmm.Log(Id, $"acted elite_move {tag} platoon {p.Id} to ({target.X:0},{target.Y:0})"); }
        else _eliteFail++;
    }
}
