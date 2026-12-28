using Meitou.Data.Gameplay;
using Meitou.Simulation;
using Meitou.Simulation.Aggro;

namespace Kmm.Meitou.Features.Diplomacy;

/// <summary>Per-world system of the diplomacy feature: the decision (old Lua evaluate), the condition and effect handlers' state, the daily counters.</summary>
public sealed class DiploSystem : KmmStateSystem<DiploState>, ITickSystem, IModSaveData, IWorldReady, IStateHashed
{
    readonly DiploConfig _cfg;
    int[] _strength = Array.Empty<int>();     // characters per faction, from the hourly census
    int? _censusHour;                           // null: the census is due now
    int _lastDay = int.MinValue;
    readonly object _gate = new();
    readonly HashSet<string> _decided = new();   // (day, speaker faction, kind) already logged
    static readonly Dictionary<int, int> EmptyMap = new();
    static volatile Dictionary<int, int> _pactSnapshot = EmptyMap;
    static volatile Dictionary<int, int> _paidSnapshot = EmptyMap;
    static volatile int _pauseDaysSnapshot = 7;
    static int _firstCond, _firstEffect;
    int _decisions, _paid, _pacts, _outcomes;
    long _paidCats;
    readonly int[] _byTier = new int[4];

    public DiploSystem(DiploConfig cfg) { _cfg = cfg; }

    public static DiploSystem? Of(World w) => w.SystemOf<DiploSystem>();

    static int Day(World w) => (int)Math.Floor(w.GameHours / 24.0);

    internal static bool HasActivePact(int factionIdx, int day)
    {
        var map = _pactSnapshot;
        return map.Count > 0 && map.TryGetValue(factionIdx, out int until) && day < until;
    }

    internal static bool HasActivePact(int factionIdx, double day)
    {
        var map = _pactSnapshot;
        return map.Count > 0 && map.TryGetValue(factionIdx, out int until) && day < until;
    }

    internal static bool HasTollPause(int factionIdx, double day)
    {
        var map = _paidSnapshot;
        return map.Count > 0 && map.TryGetValue(factionIdx, out int paid) && day < paid + _pauseDaysSnapshot;
    }

    void RefreshSnapshots(int day)
    {
        lock (_gate)
        {
            int pauseDays = _cfg.PauseDays;
            _pauseDaysSnapshot = pauseDays;
            if (State.PactUntil.Count == 0)
            {
                _pactSnapshot = EmptyMap;
            }
            else
            {
                Dictionary<int, int>? active = null;
                foreach (var kv in State.PactUntil)
                {
                    if (kv.Value <= day) continue;
                    active ??= new Dictionary<int, int>();
                    active[kv.Key] = kv.Value;
                }
                _pactSnapshot = active ?? EmptyMap;
            }
            if (State.PaidDay.Count == 0)
            {
                _paidSnapshot = EmptyMap;
            }
            else
            {
                Dictionary<int, int>? activePaid = null;
                foreach (var kv in State.PaidDay)
                {
                    if (kv.Value + pauseDays <= day) continue;
                    activePaid ??= new Dictionary<int, int>();
                    activePaid[kv.Key] = kv.Value;
                }
                _paidSnapshot = activePaid ?? EmptyMap;
            }
        }
    }

    public void Ready(World world, bool fromSave)
    {
        _censusHour = null;
        _lastDay = int.MinValue;
        _strength = Array.Empty<int>();
        lock (_gate)
        {
            _decided.Clear();
            _pactSnapshot = EmptyMap;
            _paidSnapshot = EmptyMap;
            _pauseDaysSnapshot = _cfg.PauseDays;
        }
        PublishPacts(world);
    }

    void PublishPacts(World world)
    {
        var rel = Relations(world);
        int day = Day(world);
        RefreshSnapshots(day);
        var pacts = _pactSnapshot;
        if (rel == null || pacts.Count == 0)
        {
            DiplomacyFeature.PublishPacts(new());
            return;
        }
        var rows = new List<DiplomacyFeature.PactRow>();
        foreach (var (fid, until) in pacts)
        {
            int left = until - day;
            if (left <= 0) continue;
            string fname = rel.FactionOf(fid)?.Name ?? $"Faction #{fid}";
            rows.Add(new DiplomacyFeature.PactRow(fname, left, "TRUCE / PACT"));
        }
        rows.Sort((a, b) => a.DaysLeft.CompareTo(b.DaysLeft));
        DiplomacyFeature.PublishPacts(rows);
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int day = Day(world);
        int hour = (int)Math.Floor(world.GameHours);
        if (_censusHour is not { } counted || hour - counted >= Math.Max(1, _cfg.CensusHours))
        {
            _censusHour = hour;
            var rel = Relations(world);
            int n = rel?.Total ?? 0;
            var s = new int[Math.Max(n, 1)];
            var t = world.Characters;
            for (int i = 0; i < t.HighWater; i++)
                if (t.Cold(i) is { } c && (uint)c.Faction < (uint)s.Length) s[c.Faction]++;
            _strength = s;
            RefreshSnapshots(day);
            if (rel is { } known) Truces.Step(world, known, State, _cfg.PauseDays);
        }
        if (day != _lastDay)
        {
            if (_lastDay != int.MinValue)
                Kmm.Log("diplomacy", $"day {day}: decisions={_decisions} accept={_byTier[0]} counter={_byTier[1] + _byTier[2]} refuse={_byTier[3]} " +
                    $"paid={_paid} cats={_paidCats} pacts={_pacts} outcomes={_outcomes} cool={State.Cool.Count} pactsOpen={State.PactUntil.Count(p => p.Value > day)}");
            PublishPacts(world);
            lock (_gate) { if (_decided.Count > 256) _decided.Clear(); }
            _lastDay = day;
        }
    }

    static FactionRelations? Relations(World w) => w.SystemOf<AggroSystem>()?.Relations;
    static int FactionOf(World w, CharacterId id) => w.Characters.TryResolveNext(id, out int s) && w.Characters.Cold(s) is { } c ? c.Faction : -1;
    static int Player(World w) => w.Players.Factions.Count > 0 ? w.Players.Factions[0].Index : -1;

    public bool OwnerHostile(World w, CharacterId speaker)
    {
        if (Interlocked.Exchange(ref _firstCond, 1) == 0) Kmm.Log("diplomacy", "first AddDialogueCondition call reached the handler");
        var rel = Relations(w); int f = FactionOf(w, speaker), p = Player(w);
        return rel != null && f >= 0 && p >= 0 && f != p && rel.Get(f, p) <= _cfg.HostileRel;
    }

    /// <summary>The faction's answer for a kind (one of Tiers); the same for every ask of the same day (the roll is seeded by speaker, kind and day).</summary>
    public string? Decide(World w, CharacterId speaker, int kind, out double u)
    {
        u = 0;
        if (Interlocked.Exchange(ref _firstCond, 1) == 0) Kmm.Log("diplomacy", "first AddDialogueCondition call reached the handler");
        var rel = Relations(w); int fid = FactionOf(w, speaker), pf = Player(w);
        if (rel == null || fid < 0 || pf < 0 || fid == pf) return null;
        string key = fid + "|" + DiplomacyFeature.Kinds[kind];
        int day = Day(w);
        int asked = 0;
        lock (_gate)
            if (State.Cool.TryGetValue(key, out int cd) && day - cd < _cfg.RefuseCooldownDays) asked = State.Asked.GetValueOrDefault(key, 1);
        double jitter = (Kmm.Roll(w, (ulong)speaker.Slot, (ulong)(day * 8 + kind)) * 2 - 1) * _cfg.Jitter;
        var tier = Evaluate(w, rel, fid, pf, kind, asked, jitter, out u, out string why);
        string tag = day + "|" + key;
        bool first;
        lock (_gate) first = _decided.Add(tag);
        if (first)
        {
            Interlocked.Increment(ref _decisions); Interlocked.Increment(ref _byTier[Array.IndexOf(DiplomacyFeature.Tiers, tier)]);
            Kmm.Log("diplomacy", $"decision faction {fid} {DiplomacyFeature.Kinds[kind]} -> {tier} U={u:0.00} [{why}]");
        }
        return tier;
    }

    string Evaluate(World w, FactionRelations rel, int fid, int pf, int kind, int asked, double jitter, out double U, out string why)
    {
        var str = _strength;
        double S(int f) => (uint)f < (uint)str.Length ? str[f] : 0;
        double r = rel.Get(fid, pf);       // fid's view of the player, -100..100
        double fp = S(fid);
        double pp = Math.Max(1, S(pf)) * _cfg.PlayerPowerPerChar;
        double ratio = fp / Math.Max(1, pp);
        double thr = 0; int common = 0;
        for (int o = 0; o < rel.Total; o++)
        {
            if (o == fid || o == pf || !rel.Knows(o) || rel.FactionOf(o) == null) continue;
            if (rel.Get(fid, o) <= -30 && S(o) > fp && fp > 0) thr += S(o) / Math.Max(1, fp);
            if (rel.Get(fid, o) <= -50 && rel.Get(o, pf) <= -50) common++;
        }
        double R = r / 100;
        double Clamp(double x, double a, double b) => x < a ? a : x > b ? b : x;
        var x = new Dictionary<string, double>
        {
            ["rel"] = R, ["weak"] = Clamp((1 / Math.Max(0.01, ratio) - 1) / 1.5, 0, 1), ["strong"] = Clamp((ratio - 1) / 3, 0, 1),
            ["threat"] = Clamp(thr / 3, 0, 1), ["common"] = Math.Min(1, common / 2.0), ["richp"] = Clamp(w.Player.Money / (double)_cfg.RichPlayerCats, 0, 1),
        };
        double b0; Dictionary<string, double> W;
        switch (kind)
        {
            case 0: b0 = 0.30 - (r <= -60 ? 0.25 : 0); W = new() { ["rel"] = .45, ["threat"] = .30, ["weak"] = .30, ["common"] = .15, ["strong"] = -.10 }; break;
            case 1: b0 = 0.35 - (r <= -30 ? 0.5 : 0); W = new() { ["rel"] = .35, ["richp"] = .30 }; break;
            case 2: b0 = -0.15 - (r < 10 ? 0.40 : 0); W = new() { ["rel"] = .50, ["common"] = .40, ["threat"] = .25, ["weak"] = .10 }; break;
            default: b0 = -0.25 - 0.20 * Math.Max(0, -R); W = new() { ["weak"] = .90, ["threat"] = .25 }; break;
        }
        U = b0; var parts = new List<(string, double)>();
        foreach (var (k, wt) in W) { double c = wt * x[k]; U += c; if (c != 0) parts.Add((k, c)); }
        U = U - _cfg.PesterPenalty * asked + jitter;
        why = string.Join(" ", parts.OrderByDescending(p => Math.Abs(p.Item2)).ThenBy(p => p.Item1, StringComparer.Ordinal).Take(3).Select(p => $"{p.Item1}{p.Item2:+0.00;-0.00}"));
        if (U >= _cfg.Accept) return "accept";
        if (_cfg.CounterKinds.Contains(DiplomacyFeature.Kinds[kind]) && U >= _cfg.Counter)
            return _cfg.Accept - U <= _cfg.CounterLargeGap ? "counter_s" : "counter_l";
        return "refuse";
    }

    /// <summary>A paying line was said (effect 1200 / 1201): the cats were already taken by the line's own DA_TAKE_MONEY; the taker is the speaker's faction.</summary>
    public void Paid(World w, CharacterId speaker, int cats, bool pact)
    {
        if (Interlocked.Exchange(ref _firstEffect, 1) == 0) Kmm.Log("diplomacy", "first AddDialogueEffect call reached the handler");
        int fid = FactionOf(w, speaker);
        if (fid < 0 || cats <= 0) { Kmm.Log("diplomacy", $"payment ignored: faction {fid} cats {cats}"); return; }
        int day = Day(w);
        int pactUntil = 0;
        lock (_gate)
        {
            State.PaidDay[fid] = day;
            if (pact)
            {
                pactUntil = Math.Max(State.PactUntil.GetValueOrDefault(fid), day) + Truces.Days(Relations(w)?.FactionOf(fid)?.Id, _cfg.PactDays);
                State.PactUntil[fid] = pactUntil;
            }
        }
        _paid++; _paidCats += cats;
        if (pact) _pacts++;
        _censusHour = null;   // the truce starts now, not with the next hour
        PublishPacts(w);
        KmmEvents.Publish(w, pact ? "pact" : "paid", fid, 0, cats, "diplomacy");
        Kmm.Log("diplomacy", $"acted {(pact ? "pact" : "pay")} faction {fid} cats {cats} paid day {day}" + (pact ? $" until day {pactUntil}" : ""));
    }

    /// <summary>The faction's reply line was said (1210 accepted / 1211 refused, Value = kind): refusals start the cooldown, an accepted one clears it.</summary>
    public void Outcome(World w, CharacterId speaker, int kind, bool accepted)
    {
        if (Interlocked.Exchange(ref _firstEffect, 1) == 0) Kmm.Log("diplomacy", "first AddDialogueEffect call reached the handler");
        int fid = FactionOf(w, speaker);
        if ((uint)kind >= (uint)DiplomacyFeature.Kinds.Length || fid < 0) return;
        string key = fid + "|" + DiplomacyFeature.Kinds[kind];
        lock (_gate)
        {
            if (accepted) { State.Cool.Remove(key); State.Asked.Remove(key); }
            else { State.Cool[key] = Day(w); State.Asked[key] = State.Asked.GetValueOrDefault(key) + 1; }
        }
        _outcomes++;
        Kmm.Log("diplomacy", $"acted outcome faction {fid} {DiplomacyFeature.Kinds[kind]} {(accepted ? "accepted" : "refused")}");
    }

    public void Hash(ref StateHasher h)
    {
        lock (_gate)
        {
            h.Add(State.Cool.Count);
            foreach (var kv in State.Cool.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
            h.Add(State.Asked.Count);
            foreach (var kv in State.Asked.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
            h.Add(State.PaidDay.Count);
            foreach (var kv in State.PaidDay.OrderBy(x => x.Key)) { h.Add(kv.Key); h.Add(kv.Value); }
            h.Add(State.PactUntil.Count);
            foreach (var kv in State.PactUntil.OrderBy(x => x.Key)) { h.Add(kv.Key); h.Add(kv.Value); }
        }
    }
}
