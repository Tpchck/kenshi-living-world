using System.Numerics;
using System.Text.Json;
using Meitou.Data;
using Meitou.Data.Characters;
using Meitou.Data.Gameplay;
using Meitou.Data.Gameplay.Bodies;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Ai;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Items;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// rivals (P4, docs/modules/meitou/rivals.md): two parts, each with its own switch. Expeditions: a faction sends a real platoon to a relic
/// lair and back; its leader has the relic. Recruiters: a rival takes the best bar recruit (Defect).
/// </summary>
public sealed class RivalsFeature : IKmmFeature
{
    public string Id => "rivals";
    internal sealed record ExpeditionDossierRow(string Faction, string Target, string Status, bool ReturningWithRelic, float X = 0f, float Z = 0f, bool HasPos = false, float GoalX = 0f, float GoalZ = 0f, bool HasGoal = false, bool IsChampion = false, string RelicName = "");
    static volatile ExpeditionDossierRow[] _dossier = Array.Empty<ExpeditionDossierRow>();
    internal static ExpeditionDossierRow[] ReadDossier() => _dossier;
    internal static void PublishDossier(List<ExpeditionDossierRow> rows) => _dossier = rows.ToArray();
    public void Register(ModContext c) => c.AddSystem("kmm.rivals", _ => new RivalsSystem(), SystemAnchor.End);
}

sealed class RivalsConfig
{
    public ExpCfg expedition = new();
    public RecCfg recruit = new();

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
}

sealed class Expedition
{
    public int Seq; public string Faction = ""; public int FactionIdx; public int Site = -1; public string SiteSid = "", SiteGroup = "";
    public float X, Z, HomeX, HomeZ; public int Phase; public double StartDay; public string Relic = ""; public bool NeedCarry;
}

sealed class RivalsState
{
    public double NextExpDay = -1;
    public int Roll;
    public List<Expedition> Exps = new();
    public List<Expedition> Champions = new();
    public List<double> TakenDays = new();
    public int ExpSeq;
}

sealed class RivalsSystem : KmmStateSystem<RivalsState>, ITickSystem, IModSaveData, IPlatoonObserver, IRecruitObserver, IWorldReady, IStateHashed
{
    const string Id = "rivals", ExpPrefix = "exp:";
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
    readonly List<string> _pendingScoutReleases = new();

    // daily counters
    int _expStart, _expArrive, _expBack, _expLost, _expCarry, _expNoRelic, _expDeniedBudget, _expFail;
    int _raceStart, _raceTaken, _raceKept, _raceLapsed, _raceFail;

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
            if (p.ModTags.TryGetValue(ModId, out var t) && t.StartsWith(ExpPrefix)) _byTag[t] = p.Id;
    }

    Platoon? ByTag(World world, string tag)
    {
        Tags(world);
        return _byTag.TryGetValue(tag, out var id) && world.Platoons.Find(id) is { } p
            && p.ModTags.TryGetValue(ModId, out var t) && t == tag ? p : null;
    }

    static string ExpTag(Expedition e) => ExpPrefix + e.Seq;
    string ScoutMod(Expedition e) => ModId + ".exp:" + e.Seq;

    void TryWithholdScout(World world, Expedition ex, int homeSite)
    {
        if (world.Characters.Phase == TablePhase.Parallel) return;
        foreach (var sq in world.Squads.All)
        {
            if (sq.Dead || sq.Town != homeSite || sq.Faction != ex.FactionIdx || sq.Members.Count < 2) continue;
            foreach (var cid in sq.Members.ToList())
            {
                if (!WithheldResidents.Withhold(world, cid, ScoutMod(ex))) continue;
                FirstOk("WithheldResidents", true);
                Kmm.Log(Id, $"acted withhold_scout {ExpTag(ex)} site={homeSite} char={cid}");
                return;
            }
        }
    }

    void ReleaseScout(World world, Expedition ex)
    {
        string mod = ScoutMod(ex);
        if (world.Characters.Phase == TablePhase.Parallel)
        {
            if (!_pendingScoutReleases.Contains(mod)) _pendingScoutReleases.Add(mod);
            return;
        }
        int n = WithheldResidents.Release(world, mod);
        if (n > 0) Kmm.Log(Id, $"acted release_scout {ExpTag(ex)} count={n}");
    }

    void FlushPendingReleases(World world)
    {
        if (_pendingScoutReleases.Count == 0 || world.Characters.Phase == TablePhase.Parallel) return;
        foreach (var mod in _pendingScoutReleases)
        {
            int n = WithheldResidents.Release(world, mod);
            if (n > 0) Kmm.Log(Id, $"acted release_scout deferred {mod} count={n}");
        }
        _pendingScoutReleases.Clear();
    }

    public void PlatoonChanged(World world, in PlatoonNotice n)
    {
        try
        {
            var p = n.Platoon;
            if (!p.ModTags.TryGetValue(ModId, out var t)) return;
            if (!t.StartsWith(ExpPrefix)) return;
            if (n.Kind is PlatoonEvent.Added or PlatoonEvent.Removed) _tagsDirty = true;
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
                    KmmEvents.Publish(world, "expedition", e.FactionIdx, e.Site, 0, e.Relic.Length > 0 ? "back" : "empty");
                    Kmm.Log(Id, $"acted expedition_back platoon {p.Id} faction {e.Faction} lair {e.SiteSid} relic {(e.Relic.Length > 0 ? e.Relic : "none")}");
                }
                else if (e.Phase == 1)
                {
                    e.Phase = 2; _expBack++;
                    PopulationSystem.HoldPlatoon(world, p.Id, ModId, false);
                    ReleaseScout(world, e);
                    State.Exps.Remove(e);
                    if (e.Relic.Length > 0) State.Champions.Add(e);
                    Kmm.Log(Id, $"acted expedition_home platoon {p.Id} faction {e.Faction} champion={(e.Relic.Length > 0)} at {p.Position.X:0} {p.Position.Y:0}");
                }
            }
            else if (n.Kind == PlatoonEvent.Removed)
            {
                var e = State.Exps.FirstOrDefault(x => ExpTag(x) == t) ?? State.Champions.FirstOrDefault(x => ExpTag(x) == t);
                if (e == null) return;
                ReleaseScout(world, e);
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

    static readonly Vector4 ColRelicTag = new(0.95f, 0.32f, 0.24f, 1f);
    static readonly Vector4 ColExpTag = new(0.95f, 0.78f, 0.30f, 1f);

    public void Ready(World world, bool fromSave)
    {
        _lastHour = int.MinValue;
        _lastDay = int.MinValue;
        _loadChecked = false;
        _races.Clear();
        _tagsDirty = true;
        _pop = world.SystemOf<PopulationSystem>();
        if (_pop != null) PublishDossierAndTags(world, _pop);
        else
        {
            RivalsFeature.PublishDossier(new());
            KmmNameTags.PublishRivals(new());
        }
    }

    static string RelicDisplayName(GameDatabase? db, string sid)
    {
        if (string.IsNullOrEmpty(sid)) return "";
        var name = db?.Find(sid)?.Name;
        return string.IsNullOrWhiteSpace(name) ? sid : name;
    }

    void PublishDossierAndTags(World world, PopulationSystem pop)
    {
        var exList = new List<RivalsFeature.ExpeditionDossierRow>();
        var tags = new Dictionary<CharacterId, KmmNameTags.CharacterTag>();
        var sites = pop.Data.Sites;
        var db = pop.Data.Db;
        var chars = world.Characters;
        foreach (var ex in State.Exps)
        {
            string fac = db?.Find(ex.Faction)?.Name ?? ex.Faction;
            string tgt = ex.Site >= 0 && ex.Site < sites.Count ? (sites[ex.Site].Record?.Name ?? ex.SiteSid) : ex.SiteSid;
            bool hasRelic = ex.Phase >= 1 && !string.IsNullOrEmpty(ex.Relic);
            string relicName = hasRelic ? RelicDisplayName(db, ex.Relic) : "";
            string st = hasRelic ? "RETURNING WITH RELIC!" : ex.Phase >= 1 ? "RETURNING EMPTY" : "MARCHING TO RUINS";
            var pl = ByTag(world, ExpTag(ex));
            float mx = pl != null ? pl.Position.X : ex.X;
            float mz = pl != null ? pl.Position.Y : ex.Z;
            float gx = hasRelic ? ex.HomeX : ex.X;
            float gz = hasRelic ? ex.HomeZ : ex.Z;
            exList.Add(new(fac, tgt, st, hasRelic, mx, mz, float.IsFinite(mx) && float.IsFinite(mz), gx, gz, float.IsFinite(gx) && float.IsFinite(gz), IsChampion: false, RelicName: relicName));
            if (pl != null && pl.State == PlatoonState.Loaded && pl.SquadId >= 0 && world.Squads.Find(pl.SquadId) is { Dead: false } sq
                && !sq.Leader.IsNone && chars.IsAlive(sq.Leader))
            {
                var col = hasRelic ? ColRelicTag : ColExpTag;
                tags[sq.Leader] = new KmmNameTags.CharacterTag(
                    ForceVisible: true,
                    NameColour: col,
                    Subtitle: hasRelic ? $"RELIC CARRIER · {fac}" : $"RELIC EXPEDITION · {fac}",
                    SubtitleColour: col);
            }
        }
        foreach (var ch in State.Champions)
        {
            var pl = ByTag(world, ExpTag(ch));
            if (pl == null) continue;
            string fac = db?.Find(ch.Faction)?.Name ?? ch.Faction;
            string tgt = ch.Site >= 0 && ch.Site < sites.Count ? (sites[ch.Site].Record?.Name ?? ch.SiteSid) : ch.SiteSid;
            string relicName = RelicDisplayName(db, ch.Relic);
            string st = $"RELIC CHAMPION ({relicName})";
            float mx = pl.Position.X;
            float mz = pl.Position.Y;
            float gx = ch.HomeX;
            float gz = ch.HomeZ;
            exList.Add(new(fac, tgt, st, ReturningWithRelic: false, mx, mz, float.IsFinite(mx) && float.IsFinite(mz), gx, gz, float.IsFinite(gx) && float.IsFinite(gz), IsChampion: true, RelicName: relicName));
            if (pl.State == PlatoonState.Loaded && pl.SquadId >= 0 && world.Squads.Find(pl.SquadId) is { Dead: false } sq
                && !sq.Leader.IsNone && chars.IsAlive(sq.Leader))
            {
                tags[sq.Leader] = new KmmNameTags.CharacterTag(
                    ForceVisible: true,
                    NameColour: ColRelicTag,
                    Subtitle: $"RELIC CHAMPION · {relicName}",
                    SubtitleColour: ColRelicTag);
            }
        }
        RivalsFeature.PublishDossier(exList);
        KmmNameTags.PublishRivals(tags);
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
                $"race_start={_raceStart} race_taken={_raceTaken} race_kept={_raceKept} race_lapsed={_raceLapsed} race_fail={_raceFail} races={_races.Count}");
            _expStart = _expArrive = _expBack = _expLost = _expCarry = _expNoRelic = _expDeniedBudget = _expFail = 0;
            _raceStart = _raceTaken = _raceKept = _raceLapsed = _raceFail = 0;
            _lastDay = day;
        }
        _pop ??= world.SystemOf<PopulationSystem>();
        if (_pop == null) return;
        FlushPendingReleases(world);
        int hr = (int)Math.Floor(world.GameHours);
        if (hr != _lastHour) PublishDossierAndTags(world, _pop);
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
                foreach (var lost in State.Exps.Where(e => ByTag(world, ExpTag(e)) == null).ToList())
                {
                    ReleaseScout(world, lost);
                    State.Exps.Remove(lost);
                }
                State.Champions.RemoveAll(e => ByTag(world, ExpTag(e)) == null);
            }
            double days = world.GameHours / 24.0;
            if (_cfg.expedition.enabled) ExpeditionStep(world, _pop, days);
            if (_cfg.recruit.enabled) RecruitStep(world, _pop, days);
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
                ReleaseScout(world, e);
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

        // faction: by a roll weighted by wealth among the rich ones and those with a relic role (they are poor, and the relics are theirs), each with a town
        var townsOf = new Dictionary<int, List<int>>();
        for (int i = 0; i < data.Sites.Count; i++)
        {
            int o = data.FactionOfSite(i);
            if (!townsOf.TryGetValue(o, out var l)) townsOf[o] = l = new();
            l.Add(i);
        }
        var cand = new List<(int F, string Id, double W)>();
        for (int f = 0; f < data.Factions.Count; f++)
        {
            string fid = data.FactionId(f) ?? "";
            if (!_wealth.TryGetValue(fid, out var w) || (w < cfg.min_wealth && !_exotic.Contains(fid)) || data.IsPlayerFaction(world, f)) continue;
            if (!townsOf.ContainsKey(f) || FactionTemplates.For(pop, f, "military").Count == 0) continue;
            if (State.Exps.Any(e => e.FactionIdx == f) || State.Champions.Any(e => e.FactionIdx == f)) continue;
            cand.Add((f, fid, w));
        }
        if (cand.Count == 0) return;
        double tot = cand.Sum(c => c.W), r = Kmm.Roll(world, 22, (ulong)State.Roll++) * tot, acc = 0;
        var pick = cand[^1];
        foreach (var c in cand) { acc += c.W; if (r < acc) { pick = c; break; } }

        var held = townsOf[pick.F];
        // lair: one of the third of lairs nearest to any town of the faction, of those that hold something it may take when there is one;
        // home: the faction's town nearest to that lair
        Vector2 SitePos(int i) { var sp = data.Sites[i].Position; return new Vector2(sp.X, sp.Z); }
        float Near(Vector2 q) => held.Min(i => Vector2.DistanceSquared(SitePos(i), q));
        bool exotic = _exotic.Contains(pick.Id);
        var lairs = _lairs.OrderBy(l => Near(new Vector2(l.X, l.Z))).Take(Math.Max(4, _lairs.Count / 3)).ToList();
        var taken = new HashSet<string>(State.Champions.Concat(State.Exps).Select(e => e.Relic));
        List<string> Prizes(string g) => _relics.Where(x => x.G == g && !taken.Contains(x.Sid) && (exotic || !_whMods.Contains(ModOfSid(x.Sid)))).Select(x => x.Sid).Distinct().ToList();
        if (carried < budgetCap && lairs.Where(l => Prizes(l.G).Count > 0).ToList() is { Count: > 0 } rich) lairs = rich;
        var lair = lairs[(int)(Kmm.Roll(world, 23, (ulong)State.Roll++) * lairs.Count) % lairs.Count];
        var lairAt = new Vector2(lair.X, lair.Z);
        int home = held.OrderBy(i => Vector2.DistanceSquared(SitePos(i), lairAt)).ThenBy(i => i).First();
        var homeAt = SitePos(home);
        var templates = FactionTemplates.For(pop, pick.F, "military");
        string tid = templates[(int)(Kmm.Roll(world, 25, (ulong)State.Roll++) * templates.Count) % templates.Count];

        string relic = "";
        if (carried >= budgetCap) _expDeniedBudget++;
        else
        {
            var opts = Prizes(lair.G);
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
        TryWithholdScout(world, ex, home);
        _expStart++;
        KmmEvents.Publish(world, "expedition", pick.F, site, 0, "out");
        Kmm.Log(Id, $"acted expedition_out {ExpTag(ex)} platoon {pid} faction {pick.Id} template {tid} size {pl.Size} from town {data.Sites[home].Record?.Name} lair {lair.Sid} ({lair.Name}) relic {(relic.Length > 0 ? relic : "none")} budget {carried}/{budgetCap}");
    }

    // A platoon that was never near the player has no characters, so the relic is given when it first loads (or at once to a stored member).
    // A weapon is worn in place of the one on the back; what has no weapon slot lies in the pack.
    static bool Wear(Inventory inv, ItemInstance item, CharacterCold cold)
    {
        if (item.AttachSlot != (int)AttachSlot.Weapon) return false;
        if (InventoryCommands.TryEquip(inv, item, cold)) return true;
        var old = inv.Items.FirstOrDefault(i => i.Section == "back");
        if (old == null) return false;
        inv.Items.Remove(old);
        if (InventoryCommands.TryEquip(inv, item, cold)) { inv.Add(old); return true; }
        inv.Items.Add(old);
        return false;
    }

    void TryCarry(World world)
    {
        if (_pop == null) return;
        foreach (var e in State.Exps.Concat(State.Champions).ToList())
        {
            if (!e.NeedCarry) continue;
            var p = ByTag(world, ExpTag(e));
            if (p == null) { e.NeedCarry = false; continue; }
            CharacterCold? cold = null; bool loaded = false;
            if (p.State == PlatoonState.Loaded && p.SquadId >= 0 && world.Squads.Find(p.SquadId) is { } sq)
            {
                var id = sq.Leader;
                if (!id.IsNone && world.Characters.IsAlive(id)) { cold = world.Characters.Cold(id.Slot); loaded = true; }
            }
            else if (p.Stored is { } st)
            {
                var m = st.Members.FirstOrDefault(x => x.Leader) ?? st.Members.FirstOrDefault();
                cold = m?.Cold;
            }
            if (cold?.Inventory is not { } inv) continue;   // not loaded yet and no stored members: try again later
            e.NeedCarry = false;
            var item = _pop.Data.Items.Create(e.Relic, 1, _cfg.expedition.relic_quality);
            bool worn = item != null && Wear(inv, item, cold);
            bool ok = worn || item != null && inv.Add(item);
            if (worn && loaded) CharacterRefresh.Refresh(_pop.Data, cold, CharacterRefreshKind.Equipment);
            FirstOk("Inventory.Add(relic)", ok, item == null ? "unknown item record " + e.Relic : "no room in the pack");
            if (ok) { _expCarry++; Kmm.Log(Id, $"acted relic_carry {ExpTag(e)} platoon {p.Id} faction {e.Faction} relic {e.Relic} worn={worn} loaded={loaded}"); }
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

    public void Hash(ref StateHasher h)
    {
        h.Add(State.NextExpDay);
        h.Add(State.Roll);
        h.Add(State.ExpSeq);
        h.Add(State.Exps.Count);
        foreach (var e in State.Exps.OrderBy(x => x.Seq))
        {
            h.Add(e.Seq); h.Add(Kmm.Hash(e.Faction)); h.Add(e.FactionIdx); h.Add(e.Site);
            h.Add(Kmm.Hash(e.SiteSid)); h.Add(e.Phase); h.Add(e.StartDay); h.Add(Kmm.Hash(e.Relic));
            h.Add(e.NeedCarry ? 1 : 0); h.Add(e.X); h.Add(e.Z);
        }
        h.Add(State.Champions.Count);
        foreach (var e in State.Champions.OrderBy(x => x.Seq))
        {
            h.Add(e.Seq); h.Add(Kmm.Hash(e.Faction)); h.Add(Kmm.Hash(e.SiteSid)); h.Add(Kmm.Hash(e.Relic));
        }
        h.Add(State.TakenDays.Count);
        foreach (var d in State.TakenDays) h.Add(d);
    }
}
