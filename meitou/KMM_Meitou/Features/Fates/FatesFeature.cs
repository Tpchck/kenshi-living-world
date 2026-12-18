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
/// census. Acts: the faction's reserved world states, aftermath platoons of the data's own squad templates where the head fell.
/// Publishes KmmEvents boss_down and gang_fate.
/// </summary>
public sealed class FatesFeature : IKmmFeature
{
    public string Id => "fates";

    internal static FatesConfig Cfg = new();
    internal static GangFile? Data;
    internal static readonly Dictionary<string, ModWorldState> Claims = new(StringComparer.Ordinal);
    internal static readonly Dictionary<string, string> HeadOf = new(StringComparer.Ordinal);   // character record -> faction id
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
        c.AddSystem("kmm.fates", ctx => new FatesSystem(ctx.Find<PopulationSystem>()), SystemAnchor.End);
    }
}

sealed class FatesSystem : KmmStateSystem<FState>, ITickSystem, IModSaveData, ICharacterDeathObserver, IHeldStateObserver, IWorldReady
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
    // aftermath templates by reserved state sid: (template, faction sid, leader name)
    Dictionary<string, List<(string Tpl, string? Faction, string Leader)>>? _tpls;

    public FatesSystem(PopulationSystem? pop) { _pop = pop; _d = FatesFeature.Data!; }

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

    public void Ready(World world, bool fromSave)
    {
        foreach (var (fid, rec) in State.G) if (_d.Gangs.TryGetValue(fid, out var g)) Apply(world, fid, g, rec);
        Kmm.Log("fates", $"ready fromSave={fromSave}: {State.G.Count} records, {State.Pending.Count} pending spawns");
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        if (_pop == null) return;
        int day = (int)Math.Floor(world.GameHours / 24.0);
        if (day != _lastDay)
        {
            if (_lastDay != int.MinValue)
                Kmm.Log("fates", $"day {_lastDay}: " + string.Join(" ", new[] { "boss_down", "fates", "rolls", "states_set", "states_cleared", "spawned",
                    "spawn_failed", "no_site", "deaths_seen", "captures_seen" }.Select(k => $"{k}={_n.GetValueOrDefault(k)}")) +
                    $" records={State.G.Count} pending={State.Pending.Count}");
            _n.Clear(); _lastDay = day;
        }
        long hour = (long)Math.Floor(world.GameHours);
        if (_hot || hour != _lastHour)
        {
            _hot = false; _lastHour = hour;
            try { Step(world, world.GameHours / 24.0); }
            catch (Exception e) { Kmm.Log("fates", $"step failed: {e}"); }
        }
        if (State.Pending.Count > 0) RunPending(world);
    }

    // ---- the state machine (ADR 0014/0015) ----
    void Step(World world, double day)
    {
        foreach (var fid in _d.Gangs.Keys.OrderBy(k => k, StringComparer.Ordinal))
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
        string? key = st switch { "starving" => "starving", "splinter" => "splinter", "slaughtered" => "slaughtered", "joined" => "joined", "revived" => "led", _ => null };
        if (key != null && _cfg.Aftermath)
            State.Pending.Add(new Pend { Fid = fid, Key = key, Heir = r.Heir, Due = world.GameHours + _cfg.SpawnDelayHours });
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

    // ---- lever 2: aftermath platoons of the data's own squad templates, where the head fell ----
    void BuildTemplates()
    {
        _tpls = new(StringComparer.Ordinal);
        var wanted = new HashSet<string>(_d.Gangs.Values.SelectMany(g => new[] { g.Led, g.Starving, g.Splinter, g.Slaughtered, g.Joined }).Where(s => s != ""));
        int n = 0;
        foreach (var rec in Kmm.Context.Data.OfType(FcsRecordType.SquadTemplate))
        {
            foreach (var w in rec.GetReferences("world state"))
            {
                if (w.Values.Value0 != 1 || !wanted.Contains(w.TargetStringId)) continue;
                var fac = rec.GetReferences("faction");
                var lead = rec.GetReferences("leader");
                string leaderName = lead.Count > 0 ? Kmm.Context.Data.Find(lead[0].TargetStringId)?.Name ?? "" : "";
                if (!_tpls.TryGetValue(w.TargetStringId, out var list)) _tpls[w.TargetStringId] = list = new();
                list.Add((rec.StringId, fac.Count > 0 ? fac[0].TargetStringId : null, leaderName));
                n++;
            }
        }
        Kmm.Log("fates", $"aftermath templates indexed: {n} under {_tpls.Count} states");
    }

    void RunPending(World world)
    {
        for (int i = State.Pending.Count - 1; i >= 0; i--)
        {
            var p = State.Pending[i];
            if (p.Due > world.GameHours) continue;
            State.Pending.RemoveAt(i);
            try { Spawn(world, p); } catch (Exception e) { Kmm.Log("fates", $"spawn failed for {p.Fid}: {e.Message}"); }
        }
    }

    void Spawn(World world, Pend p)
    {
        if (_pop == null || !_d.Gangs.TryGetValue(p.Fid, out var g)) return;
        // only while the fate still stands (the head may have come back meanwhile)
        if (!State.G.TryGetValue(p.Fid, out var r) || (p.Key == "led" ? r.St != "revived" : r.St != p.Key)) return;
        if (_tpls == null) BuildTemplates();
        var sid = g.StateSid(p.Key);
        if (sid == "" || !_tpls!.TryGetValue(sid, out var list) || list.Count == 0) { Count("no_template"); return; }
        if (p.Key == "led" && p.Heir >= 1 && p.Heir <= g.Heirs.Count)
        {
            var name = g.Heirs[p.Heir - 1].Name;
            list = list.Where(t => t.Leader == name).ToList();
            if (list.Count == 0) { Count("no_template"); return; }
        }
        int gf = FactionIndex(p.Fid);
        Vector2 around; int site = -1;
        if (State.Where.TryGetValue(p.Fid, out var xy)) around = new Vector2(xy[0], xy[1]);
        else
        {
            for (int i = 0; i < _pop.Data.Sites.Count; i++)
                if (_pop.Data.FactionOfSite(i) == gf) { var s = _pop.Data.Sites[i].Position; around = new Vector2(s.X, s.Z); goto placed; }
            Count("no_site"); return;
        }
        placed:
        double bestD = double.MaxValue;
        for (int i = 0; i < _pop.Data.Sites.Count; i++)
        {
            var s = _pop.Data.Sites[i].Position;
            double d = Vector2.DistanceSquared(new Vector2(s.X, s.Z), around);
            if (d < bestD) { bestD = d; site = i; }
        }
        if (site < 0) { Count("no_site"); return; }
        int start = (int)(Kmm.Roll(world, Hash(p.Fid), 77) * list.Count);
        for (int j = 0; j < Math.Min(_cfg.MaxSpawnsPerFall, list.Count); j++)
        {
            var t = list[(start + j) % list.Count];
            int fac = t.Faction != null && FactionIndex(t.Faction) >= 0 ? FactionIndex(t.Faction) : gf;
            if (fac < 0) { Count("spawn_failed"); continue; }
            int id = _pop.SpawnPlatoon(world, fac, t.Tpl, site, around, _cfg.MinRadius, _cfg.MaxRadius, _cfg.Money, _cfg.MaxMembers);
            if (id >= 0)
            {
                Count("spawned");
                First("PopulationSystem.SpawnPlatoon", true);
                Kmm.Log("fates", $"acted spawn_platoon {g.Name} {p.Key} template {t.Tpl} -> platoon {id} near site {site}");
            }
            else { Count("spawn_failed"); First("PopulationSystem.SpawnPlatoon", false, $"-1 for {t.Tpl}"); }
        }
    }
}
