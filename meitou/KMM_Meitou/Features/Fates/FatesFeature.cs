using System.Numerics;
using Meitou.Data;
using Meitou.Data.Fcs;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Locks;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Fates;

/// <summary>
/// P3: when the head of an organised faction falls or is jailed, its fate plays out by its level (docs/modules/meitou/fates.md;
/// ADR 0014/0015). Reads: deaths and captures (observers), the engine's own world states of the heads (conditions on uniques), a platoon
/// census. Acts: the faction's reserved world states; the data's own squads of that fate then come out of the regions' spawn tables.
/// Publishes KmmEvents boss_down and gang_fate.
/// </summary>
public sealed class FatesFeature : IKmmFeature
{
    public string Id => "fates";

    internal static FatesConfig Cfg = new();
    internal static GangFile? Data;
    internal static readonly Dictionary<string, ModWorldState> Claims = new(StringComparer.Ordinal);
    internal static readonly Dictionary<string, string> HeadOf = new(StringComparer.Ordinal);   // character record -> faction id
    internal sealed record FactionFateRow(string Faction, string Level, string State, int DaysInState = 0);
    static volatile FactionFateRow[] _fates = Array.Empty<FactionFateRow>();
    internal static FactionFateRow[] ReadFates() => _fates;
    internal static void PublishFates(FactionFateRow[] rows) => _fates = rows;
    internal static string? LeaderFactionName(string? recordId)
    {
        if (string.IsNullOrEmpty(recordId) || Data == null) return null;
        if (!HeadOf.TryGetValue(recordId, out var fid) || !Data.Gangs.TryGetValue(fid, out var g)) return null;
        return string.IsNullOrWhiteSpace(g.Name) ? fid : g.Name;
    }
    static int _claimFailed;

    public void Register(ModContext c)
    {
        Cfg = Kmm.Config<FatesConfig>("fates");
        if (!Cfg.Enabled) { Kmm.Log("fates", "off by config"); return; }
        var path = Kmm.DataFile("gang_fates.json");
        if (path == null) { Kmm.Log("fates", "no gang_fates.json: idle"); return; }
        try { Data = Kmm.ReadJson<GangFile>(path); }
        catch (Exception e) { Kmm.Log("fates", $"gang_fates.json not read: {e.Message}"); return; }
        if (Data == null || !Data.Enabled || Data.Gangs.Count == 0) { Kmm.Log("fates", "gang_fates.json empty or disabled: idle"); Data = null; return; }

        foreach (var (fid, g) in Data.Gangs)
        {
            if (g.Chief != "") HeadOf[g.Chief] = fid;
            foreach (var l in g.Leaders) if (l.Sid != "") HeadOf[l.Sid] = fid;
            if (!Cfg.WorldStates) continue;
            foreach (var key in Gang.StateKeys)
            {
                var sid = g.StateSid(key);
                if (sid == "" || Claims.ContainsKey(sid)) continue;
                if (c.Data.Find(sid) is not { Type: FcsRecordType.WorldEventState }) { _claimFailed++; continue; }
                try { Claims[sid] = c.AddWorldState(sid); }
                catch (Exception e) { _claimFailed++; Kmm.Log("fates", $"claim {sid} failed: {e.Message}"); }
            }
        }
        var per = Data.Gangs.Values.GroupBy(g => g.Level).OrderBy(x => x.Key).Select(x => $"{x.Key} {x.Count()}");
        Kmm.Log("fates", $"data: {Data.Gangs.Count} factions ({string.Join(", ", per)}), heads {HeadOf.Count}, " +
            $"world states claimed {Claims.Count}, refused {_claimFailed}");
        if (Cfg.WorldStates) Markets.Register(c);
        c.AddSystem("kmm.fates", ctx => new FatesSystem(ctx.Find<PopulationSystem>()), SystemAnchor.End);
    }
}

sealed class FatesSystem : KmmStateSystem<FState>, ITickSystem, IModSaveData, ICharacterDeathObserver, ICharacterSpawnObserver, IHeldStateObserver, IWorldReady, IStateHashed
{
    static readonly string[] Order = { "stay", "headless", "revived", "starving", "splinter", "joined", "extinct", "slaughtered" };
    static readonly string[] SOrder = { "stay", "regency", "decline", "fracture", "broken" };
    static readonly string[] HOrder = { "stay", "normal", "thinned", "swelling" };

    readonly PopulationSystem? _pop;
    readonly GangFile _d;
    readonly FatesConfig _cfg = FatesFeature.Cfg;
    readonly HashSet<string> _first = new();
    readonly Dictionary<string, int> _n = new();   // counters of the current game day
    long _lastHour = long.MinValue;
    int _lastDay = int.MinValue;
    bool _hot;
    // census (once per game hour, only when a roll needs it)
    long _censusHour = long.MinValue;
    readonly Dictionary<int, (int Alive, int Dead)> _census = new();
    readonly Dictionary<int, int> _towns = new();
    readonly string[] _sortedGangs;
    public FatesSystem(PopulationSystem? pop) { _pop = pop; _d = FatesFeature.Data!; _sortedGangs = _d.Gangs.Keys.OrderBy(k => k, StringComparer.Ordinal).ToArray(); }

    void Count(string k, int v = 1) => _n[k] = _n.GetValueOrDefault(k) + v;
    void First(string call, bool ok, string why = "")
    {
        if (!_first.Add(call + (ok ? " ok" : " failed"))) return;
        Kmm.Log("fates", ok ? $"first {call} ok" : $"first {call} failed: {why}");
    }
    static ulong Hash(string s) { ulong h = 1469598103934665603UL; foreach (var ch in s) { h ^= ch; h *= 1099511628211UL; } return h; }
    double Between(World w, string fid, double[] r)
    {
        int k = State.Rolls.GetValueOrDefault(fid); State.Rolls[fid] = k + 1;
        return r[0] + Kmm.Roll(w, Hash(fid), (ulong)k) * (r[1] - r[0]);
    }
    string? Pick(World w, string fid, List<(string Name, double W)> list)
    {
        double total = 0; foreach (var e in list) total += e.W;
        if (total <= 0) return "stay";
        int k = State.Rolls.GetValueOrDefault(fid); State.Rolls[fid] = k + 1;
        double at = Kmm.Roll(w, Hash(fid) ^ 0x9E3779B97F4A7C15UL, (ulong)k) * total;
        string pick = "stay";
        foreach (var e in list) { pick = e.Name; at -= e.W; if (at <= 0) break; }
        return pick;
    }
    bool Is(string sid) => sid != "" && _pop != null && _pop.States.IsTrue(sid);
    static bool Vanished(string st) => st is "joined" or "extinct" or "slaughtered";
    int FactionIndex(string fid) => _pop?.Data.FactionIndex(fid) ?? -1;

    // ---- observers: remember where the head fell; the hourly step decides ----
    public void CharacterSpawned(World world, in CharacterSpawned spawn)
    {
        if (!spawn.IsUnique) return;
        First("ICharacterSpawnObserver", true);
        if (spawn.IsRespawn && FatesFeature.HeadOf.TryGetValue(spawn.RecordId, out var fid))
        {
            Count("heads_respawned");
            Kmm.Log("fates", $"head respawned rec={spawn.RecordId} fid={fid} count={spawn.RespawnCount}");
            _hot = true;
        }
    }
    public void Died(World world, in CharacterDeath death)
    {
        if (death.Record == "" || !FatesFeature.HeadOf.TryGetValue(death.Record, out var fid)) return;
        Remember(world, fid, death.Victim);
        Count("deaths_seen");
    }
    public void HeldStateChanged(World world, in HeldStateChange change)
    {
        if (change.After != HeldState.Imprisoned) return;
        var rec = world.Uniques.RecordOf(change.Character);
        if (rec == null || !FatesFeature.HeadOf.TryGetValue(rec, out var fid)) return;
        Remember(world, fid, change.Character);
        Count("captures_seen");
    }
    void Remember(World world, string fid, CharacterId id)
    {
        try
        {
            if (world.Characters.TryResolveNext(id, out int slot))
            {
                var p = world.Characters.Next[slot].Position;
                State.Where[fid] = new[] { p.X, p.Z };
            }
        }
        catch (Exception e) { Kmm.Log("fates", $"position of a fallen head not read: {e.Message}"); }
        _hot = true;
    }

    void PublishFates(double day)
    {
        if (State.G.Count == 0)
        {
            if (FatesFeature.ReadFates().Length != 0) FatesFeature.PublishFates(Array.Empty<FatesFeature.FactionFateRow>());
            return;
        }
        var rows = new List<FatesFeature.FactionFateRow>(State.G.Count);
        foreach (var (fid, rec) in State.G)
        {
            if (rec.St == "stay" || !_d.Gangs.TryGetValue(fid, out var g)) continue;
            int daysInState = Math.Max(0, (int)Math.Floor(day - rec.Since));
            rows.Add(new FatesFeature.FactionFateRow(string.IsNullOrWhiteSpace(g.Name) ? fid : g.Name, g.Level, rec.St, daysInState));
        }
        rows.Sort((a, b) => string.Compare(a.Faction, b.Faction, StringComparison.OrdinalIgnoreCase));
        FatesFeature.PublishFates(rows.Count > 0 ? rows.ToArray() : Array.Empty<FatesFeature.FactionFateRow>());
    }

    public void Ready(World world, bool fromSave)
    {
        _lastDay = int.MinValue;
        _lastHour = long.MinValue;
        _censusHour = long.MinValue;
        _census.Clear();
        _towns.Clear();
        _first.Clear();
        _hot = false;
        _n.Clear();
        foreach (var (fid, rec) in State.G) if (_d.Gangs.TryGetValue(fid, out var g)) Apply(world, fid, g, rec);
        PublishFates(world.GameHours / 24.0);
        Kmm.Log("fates", $"ready fromSave={fromSave}: {State.G.Count} records");
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        if (_pop == null) return;
        int day = (int)Math.Floor(world.GameHours / 24.0);
        if (day != _lastDay)
        {
            if (_lastDay != int.MinValue)
                Kmm.Log("fates", $"day {_lastDay}: " + string.Join(" ", new[] { "boss_down", "fates", "rolls", "states_set", "states_cleared",
                    "deaths_seen", "captures_seen", "heads_respawned" }.Select(k => $"{k}={_n.GetValueOrDefault(k)}")) +
                    $" records={State.G.Count}");
            _n.Clear(); _lastDay = day;
        }
        long hour = (long)Math.Floor(world.GameHours);
        if (_hot || hour != _lastHour)
        {
            _hot = false; _lastHour = hour;
            try { Step(world, world.GameHours / 24.0); }
            catch (Exception e) { Kmm.Log("fates", $"step failed: {e}"); }
        }
    }

    // ---- the state machine (ADR 0014/0015) ----
    void Step(World world, double day)
    {
        foreach (var fid in _sortedGangs)
        {
            var g = _d.Gangs[fid];
            switch (g.Level)
            {
                case "state": StateStep(world, fid, g, day); break;
                case "hive": HiveStep(world, fid, g, day); break;
                case "horde": HordeStep(world, fid, g, day); break;
                default: GangStep(world, fid, g, day); break;
            }
        }
        if (_cfg.WorldStates) Markets.Step(world, State, f => FactionIndex(f) >= 0);
        PublishFates(day);
        First("PopulationSystem.States.IsTrue", true);
    }

    void BossDown(World world, string fid, string who)
    {
        if (State.Fallen.Contains(fid)) return;
        State.Fallen.Add(fid);
        Count("boss_down");
        KmmEvents.Publish(world, "boss_down", FactionIndex(fid), 0, 0, who);
    }
    void Fate(World world, string fid, string fate, int heir = 0)
    {
        Count("fates");
        KmmEvents.Publish(world, "gang_fate", FactionIndex(fid), heir, 0, fate);
        Kmm.Log("fates", $"fate {_d.Gangs[fid].Name}: {fate}");
    }

    void GangStep(World world, string fid, Gang g, double day)
    {
        if (g.Down == "") return;
        State.G.TryGetValue(fid, out var r);
        bool down = Is(g.Down), free = g.Free == "" ? !down : Is(g.Free);
        if (r == null)
        {
            if (!down) { State.Before.Remove(fid); return; }
            // caged with no capture seen: the data put him there (a cage in someone's vault), the gang has long lived without him
            if (!State.Where.ContainsKey(fid) && world.Uniques.Find(g.Chief) is { State: UniqueState.Imprisoned })
            {
                if (!State.Before.Contains(fid)) { State.Before.Add(fid); Kmm.Log("fates", $"{g.Name}: the chief is a prisoner since before the game, no fate"); }
                return;
            }
            r = new Rec { St = "headless", Since = day, Next = day + Between(world, fid, _d.Params.FirstDays) };
            State.G[fid] = r;
            BossDown(world, fid, "chief");
            Fate(world, fid, "headless");
            Apply(world, fid, g, r);
        }
        else if (free && !Vanished(r.St))
        {
            State.G.Remove(fid); State.Fallen.Remove(fid);
            Fate(world, fid, "restored");
            Apply(world, fid, g, null);
        }
        else if (r.St == "revived" && r.Heir > 0 && r.Heir <= g.Heirs.Count && Is(g.Heirs[r.Heir - 1].Down))
        {
            Enter(world, fid, g, r, "headless", day);
            Fate(world, fid, "heir_fell", r.Heir);
        }
        else if (r.St == "joined")
        {
            if (State.G.TryGetValue(g.Host, out var h) && Vanished(h.St)) { Enter(world, fid, g, r, "extinct", day); Fate(world, fid, "extinct"); }
        }
        else if (!Vanished(r.St) && r.St != "revived" && day >= r.Next) RollGang(world, fid, g, r, day);
    }

    (double S, double F, double M, double E) Factors(World world, string fid)
    {
        long hour = (long)Math.Floor(world.GameHours);
        if (hour != _censusHour && _pop != null)
        {
            _censusHour = hour; _census.Clear(); _towns.Clear();
            foreach (var p in world.Platoons.All)
            {
                if (p.Faction < 0) continue;
                var c = _census.GetValueOrDefault(p.Faction);
                _census[p.Faction] = (p.Dead || p.Imprisoned) ? (c.Alive, c.Dead + 1) : (c.Alive + 1, c.Dead);
            }
            for (int i = 0; i < _pop.Data.Sites.Count; i++)
            {
                int f = _pop.Data.FactionOfSite(i);
                if (f >= 0) _towns[f] = _towns.GetValueOrDefault(f) + 1;
            }
        }
        int fi = FactionIndex(fid);
        var cc = _census.GetValueOrDefault(fi);
        double s = cc.Alive + cc.Dead > 0 ? (double)cc.Alive / (cc.Alive + cc.Dead) : 0.5;
        double food = _towns.GetValueOrDefault(fi) == 0 ? _cfg.TownlessFood : _cfg.NeutralFood;
        return (s, food, _cfg.NeutralMoney, 0);
    }
    bool HoldsWorld(string fid)
    {
        int fi = FactionIndex(fid);
        return _census.GetValueOrDefault(fi).Alive > 0 || _towns.GetValueOrDefault(fi) > 0;
    }
    bool FractureHolds(string fid)
    {
        foreach (var p in _d.Gangs[fid].SplinterOf)
            if (State.G.TryGetValue(p, out var r) && r.St == "fracture" && _d.Gangs.TryGetValue(p, out var pg) && pg.Level == "state") return true;
        return false;
    }

    void RollGang(World world, string fid, Gang g, Rec r, double day)
    {
        var k = Factors(world, fid);
        Count("rolls");
        var baseW = _d.Params.Base.GetValueOrDefault(r.St) ?? new();
        var mult = new Dictionary<string, double>
        {
            ["stay"] = 1, ["headless"] = 0.5 + k.F, ["revived"] = (0.3 + k.S) * (0.3 + k.M), ["starving"] = (1.2 - k.F) * (1.2 - k.M),
            ["splinter"] = 0.3 + k.S, ["joined"] = 1.2 - k.S, ["extinct"] = (1.5 - k.S) * (1.5 - k.F), ["slaughtered"] = (0.2 + 1.6 * k.E) * (1.2 - k.S),
        };
        bool hostOk = g.Host != "" && _d.Gangs.ContainsKey(g.Host) && (!State.G.TryGetValue(g.Host, out var hr) || hr.St == "revived");
        var can = new Dictionary<string, bool>
        {
            ["stay"] = true, ["headless"] = true,
            ["revived"] = State.Used.GetValueOrDefault(fid) < g.Heirs.Count && !FractureHolds(fid) && HoldsWorld(fid),
            ["starving"] = g.StarvingOk, ["splinter"] = g.SplinterOk, ["joined"] = hostOk, ["extinct"] = true, ["slaughtered"] = g.SlaughterOk,
        };
        var km = _d.Params.Kinds.GetValueOrDefault(g.Kind) ?? new();
        var list = new List<(string, double)>();
        foreach (var name in Order)
        {
            double w = baseW.GetValueOrDefault(name) * (can[name] ? mult[name] : 0) * (km.TryGetValue(name, out var m) ? m : 1);
            if (w > 0) list.Add((name, w));
        }
        var pick = Pick(world, fid, list) ?? "stay";
        if (pick == "stay" || pick == r.St) { r.Next = day + Between(world, fid, _d.Params.RollDays); return; }
        if (pick == "revived") { State.Used[fid] = State.Used.GetValueOrDefault(fid) + 1; r.Heir = State.Used[fid]; }
        Enter(world, fid, g, r, pick, day);
        Fate(world, fid, pick, r.Heir);
    }

    void Enter(World world, string fid, Gang g, Rec r, string st, double day)
    {
        r.St = st; r.Since = day;
        r.Next = day + Between(world, fid, _d.Params.RollDays);
        Apply(world, fid, g, r);
    }

    // hive: the queen jailed (quiet) or dead (the hive dies with her); the data's own states carry the rest
    void HiveStep(World world, string fid, Gang g, double day)
    {
        State.G.TryGetValue(fid, out var r);
        bool dead = Is(g.Dead), down = Is(g.Down), free = Is(g.Free);
        if (dead && r?.St != "dead")
        {
            State.G[fid] = new Rec { St = "dead", Since = day };
            BossDown(world, fid, "queen"); Fate(world, fid, "dead");
        }
        else if (r == null && down && !dead)
        {
            State.G[fid] = new Rec { St = "captive", Since = day };
            BossDown(world, fid, "queen"); Fate(world, fid, "captive");
        }
        else if (r is { St: "captive" } && free)
        {
            State.G.Remove(fid); State.Fallen.Remove(fid); Fate(world, fid, "freed");
        }
    }

    void HordeStep(World world, string fid, Gang g, double day)
    {
        var P = _d.Params.Horde;
        if (!State.G.TryGetValue(fid, out var r))
        {
            r = new Rec { St = "normal", Since = day, Next = day + Between(world, fid, P.FirstDays) };
            State.G[fid] = r;
        }
        if (day < r.Next) return;
        var k = Factors(world, fid);
        Count("rolls");
        var baseW = P.Base.GetValueOrDefault(r.St) ?? new();
        var mult = new Dictionary<string, double>
        {
            ["stay"] = 1, ["normal"] = 1, ["thinned"] = (1.2 - k.S) * (1.2 - k.F),
            ["swelling"] = (k.S > 0.8 && k.F > 0.6) ? k.S * k.F : 0,
        };
        var can = new Dictionary<string, bool> { ["stay"] = true, ["normal"] = true, ["thinned"] = g.ThinOk, ["swelling"] = g.SwellOk };
        var list = new List<(string, double)>();
        foreach (var name in HOrder) { double w = baseW.GetValueOrDefault(name) * (can[name] ? mult[name] : 0); if (w > 0) list.Add((name, w)); }
        var pick = Pick(world, fid, list) ?? "stay";
        r.Next = day + Between(world, fid, P.RollDays);
        if (pick == "stay" || pick == r.St) return;
        r.St = pick; r.Since = day;
        Apply(world, fid, g, r);
        Fate(world, fid, pick);
    }

    // state: a chain of named leaders; succession -> regency / decline / fracture / broken; never vanishes
    void StateStep(World world, string fid, Gang g, double day)
    {
        if (g.Leaders.Count == 0) return;
        var P = _d.Params.State;
        State.G.TryGetValue(fid, out var r);
        bool head = Is(g.Leaders[0].Down);
        if (r == null)
        {
            if (!head) return;
            r = new Rec { St = "succession", Since = day, Next = day + Between(world, fid, P.FirstDays), Towns0 = _towns.GetValueOrDefault(FactionIndex(fid), -1) };
            if (r.Towns0 < 0) { Factors(world, fid); r.Towns0 = _towns.GetValueOrDefault(FactionIndex(fid)); }
            State.G[fid] = r;
            BossDown(world, fid, g.Leaders[0].Name); Fate(world, fid, "succession");
            return;
        }
        if (g.Leaders[0].Free != "" && Is(g.Leaders[0].Free))
        {
            State.G.Remove(fid); State.Fallen.Remove(fid);
            Fate(world, fid, "restored"); Apply(world, fid, g, null);
            return;
        }
        if (r.St == "regency" && r.Regent > 0 && r.Regent < g.Leaders.Count && Is(g.Leaders[r.Regent].Down))
        {
            r.Regent = 0; r.St = "succession"; r.Next = day + Between(world, fid, P.FirstDays);
            Fate(world, fid, "regent_fell"); return;
        }
        if (day < r.Next) return;
        var k = Factors(world, fid);
        Count("rolls");
        int nd = 0, nl = 0;
        for (int i = 0; i < g.Leaders.Count; i++) { if (Is(g.Leaders[i].Down)) nd++; else if (i > 0) nl++; }
        double lost = 0;
        int now = _towns.GetValueOrDefault(FactionIndex(fid));
        if (r.Towns0 > 0) lost = Math.Clamp((r.Towns0 - now) / (double)r.Towns0 / 0.5, 0, 1);
        double b = Math.Clamp((nd + lost) / 4.0, 0, 1);
        bool shards = _d.Gangs.Values.Any(o => o.SplinterOf.Contains(fid));
        var baseW = P.Base.GetValueOrDefault(r.St) ?? new();
        var mult = new Dictionary<string, double>
        {
            ["stay"] = 1, ["regency"] = (0.2 + Math.Min(1, nl / 2.0)) * (0.3 + k.S), ["decline"] = (1.2 - k.F) * (0.6 + b),
            ["fracture"] = (0.3 + b) * (1.2 - k.S), ["broken"] = (0.1 + b) * (1.3 - k.S),
        };
        var can = new Dictionary<string, bool> { ["stay"] = true, ["regency"] = nl > 0, ["decline"] = true, ["fracture"] = shards, ["broken"] = nl == 0 || b >= 0.75 };
        var list = new List<(string, double)>();
        foreach (var name in SOrder) { double w = baseW.GetValueOrDefault(name) * (can[name] ? mult[name] : 0); if (w > 0) list.Add((name, w)); }
        var pick = Pick(world, fid, list) ?? "stay";
        r.Next = day + Between(world, fid, P.RollDays);
        if (pick == "stay" || pick == r.St) return;
        r.St = pick; r.Since = day;
        if (pick == "regency")
            for (int i = 1; i < g.Leaders.Count; i++) if (!Is(g.Leaders[i].Down)) { r.Regent = i; break; }
        Apply(world, fid, g, r);
        Fate(world, fid, pick);
    }

    // ---- lever 1: the faction's reserved world states ----
    static readonly Dictionary<string, string[]> Flags = new()
    {
        ["headless"] = Array.Empty<string>(), ["starving"] = new[] { "starving" }, ["splinter"] = new[] { "splinter" }, ["revived"] = new[] { "led" },
        ["joined"] = new[] { "gone", "joined" }, ["extinct"] = new[] { "gone" }, ["slaughtered"] = new[] { "gone", "slaughtered" },
    };
    void Apply(World world, string fid, Gang g, Rec? r)
    {
        if (!_cfg.WorldStates) return;
        string[] keys; Func<string, bool> want;
        switch (g.Level)
        {
            case "state": keys = new[] { "broken" }; want = _ => r?.St == "broken"; break;
            case "hive": return;
            case "horde": keys = new[] { "thin", "swell" }; want = k => k == "thin" ? r?.St == "thinned" : r?.St == "swelling"; break;
            default:
                keys = new[] { "led", "gone", "starving", "slaughtered", "splinter", "joined", "second" };
                var on = r != null && Flags.TryGetValue(r.St, out var f) ? f : Array.Empty<string>();
                want = k => k == "second" ? r is { St: "revived", Heir: 2 } : on.Contains(k);
                break;
        }
        foreach (var key in keys)
        {
            var sid = g.StateSid(key);
            if (sid == "" || !FatesFeature.Claims.TryGetValue(sid, out var h)) continue;
            try
            {
                if (r == null)
                {
                    if (h.Value(world) == null) continue;
                    h.Clear(world); Count("states_cleared");
                    Kmm.Log("fates", $"acted world_state clear {g.Name} {key}");
                }
                else
                {
                    bool v = want(key);
                    if ((h.Value(world) ?? false) == v) continue;   // a reserved state is false on its own conditions
                    h.Set(world, v); Count("states_set");
                    Kmm.Log("fates", $"acted world_state set {g.Name} {key}={v}");
                }
                First("ModWorldState.Set", true);
            }
            catch (Exception e) { First("ModWorldState.Set", false, e.Message); }
        }
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(State.G.Count);
        foreach (var kv in State.G.OrderBy(x => x.Key, StringComparer.Ordinal))
        {
            h.Add(Kmm.Hash(kv.Key));
            h.Add(Kmm.Hash(kv.Value.St)); h.Add(kv.Value.Since); h.Add(kv.Value.Next);
            h.Add(kv.Value.Heir); h.Add(kv.Value.Regent); h.Add(kv.Value.Towns0);
        }
        h.Add(State.Used.Count);
        foreach (var kv in State.Used.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
        h.Add(State.Where.Count);
        foreach (var kv in State.Where.OrderBy(x => x.Key, StringComparer.Ordinal))
        {
            h.Add(Kmm.Hash(kv.Key));
            h.Add(kv.Value.Length);
            for (int i = 0; i < kv.Value.Length; i++) h.Add(kv.Value[i]);
        }
        h.Add(State.Before.Count);
        foreach (var b in State.Before.OrderBy(x => x, StringComparer.Ordinal)) h.Add(Kmm.Hash(b));
        h.Add(State.Fallen.Count);
        foreach (var f in State.Fallen.OrderBy(x => x, StringComparer.Ordinal)) h.Add(Kmm.Hash(f));
        h.Add(State.Rolls.Count);
        foreach (var kv in State.Rolls.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
        h.Add(State.Holders.Count);
        foreach (var kv in State.Holders.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(Kmm.Hash(kv.Value)); }
    }
}
