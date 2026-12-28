using Meitou.Data.Gameplay.Bodies;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Combat;
using Meitou.Simulation.Locks;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Trauma;

public sealed class TraumaRec
{
    public int Severity { get; set; }      // 1=Bruised/Shaken, 2=Concussed, 3=Shattered Nerve
    public float HoursLeft { get; set; }
}

public sealed class TraumaState
{
    public Dictionary<ulong, TraumaRec> Active { get; set; } = new();
    public int LastHour { get; set; } = int.MinValue;
    public int LastDay { get; set; } = int.MinValue;
}

/// <summary>
/// Post-knockout combat trauma & exhaustion (Feature #20): severe beatdowns leave lasting 1-3 day injuries
/// that penalize combat speed and limb resilience until recovered — recovering 3x faster in beds and 4x faster in
/// upgraded player outposts. Applies to both players and NPCs; toggled via MOD SETTINGS (CombatTrauma).
/// </summary>
sealed class TraumaFeature : IKmmFeature
{
    public string Id => "trauma";
    internal static StatusEffect? CombatTraumaEffect;
    internal sealed record TraumaInfo(int Severity, float HoursLeft);
    static readonly Dictionary<CharacterId, TraumaInfo> EmptyMap = new();
    static volatile Dictionary<CharacterId, TraumaInfo> _live = EmptyMap;
    static volatile int _liveCount;

    internal static bool TryGet(CharacterId id, out TraumaInfo info) => _live.TryGetValue(id, out info!);
    internal static int LiveCount => _liveCount;
    internal static void Publish(Dictionary<CharacterId, TraumaInfo> map)
    {
        _live = map.Count > 0 ? map : EmptyMap;
        _liveCount = map.Count;
    }

    internal static string SeverityLabel(int sev) => sev switch
    {
        1 => "Rattled",
        2 => "Shell-Shocked",
        _ => "Crippled Nerve",
    };

    public void Register(ModContext c)
    {
        CombatTraumaEffect = c.AddStatusEffect(new StatusEffect("kmm.combat_trauma", "Combat Trauma")
        {
            Description = "Severe beatdown left lingering trauma (Rattled / Shell-Shocked / Crippled Nerve), slowing attacks and weakening limb resilience. Rest in a bed to recover rapidly.",
            Tone = StatusEffectTone.Bad,
            Tags = ["injury"],
        });
        c.AddSystem("kmm.trauma", _ => new TraumaSystem(), SystemAnchor.End);
    }
}

sealed class TraumaSystem : KmmStateSystem<TraumaState>, ITickSystem, IModSaveData, IKnockoutObserver, ICombatSpeedFilter, IPartMaxFilter, IWorldReady, IStateHashed
{
    readonly object _gate = new();
    bool _firstTrauma, _refreshAfterLoad;
    int _refreshTicks;
    int _firstSpeed, _firstPart;
    int _inflictedDay, _recoveredDay;

    static ulong KeyOf(CharacterCold cold, int slot)
        => cold.LastingId.Value != 0 ? cold.LastingId.Value : (ulong)cold.SpawnedTick * 1000003UL + (ulong)slot;

    public void Ready(World world, bool fromSave)
    {
        _inflictedDay = _recoveredDay = 0;
        _firstTrauma = false;
        _firstSpeed = _firstPart = 0;
        lock (_gate)
        {
            RefreshLiveLocked(world);
            _refreshAfterLoad = fromSave && State.Active.Count > 0;
            _refreshTicks = 0;
        }
        Kmm.Log("trauma", $"ready fromSave={fromSave} stored={State.Active.Count} live={TraumaFeature.LiveCount}");
    }

    public void KnockoutChanged(World world, in KnockoutChange change)
    {
        if (!change.Unconscious || !KmmSettings.Instance.CombatTrauma) return;
        var t = world.Characters;
        if (!t.TryResolveNext(change.Character, out int slot) || t.Cold(slot) is not { Medical: { Dead: false } med } cold) return;
        if (cold.Fighter?.IsAnimal == true) return;

        float blood = med.Blood;
        bool severe = blood < 15f
            || (med.Parts.Count > 0 && (med.Parts[0].Flesh - med.Parts[0].Stun) < -25f)
            || (med.Parts.Count > 1 && (med.Parts[1].Flesh - med.Parts[1].Stun) < -25f);
        bool mild = blood < 40f
            || (med.Parts.Count > 0 && (med.Parts[0].Flesh - med.Parts[0].Stun) < 0f)
            || (med.Parts.Count > 1 && (med.Parts[1].Flesh - med.Parts[1].Stun) < 0f);
        if (!severe && !mild) return;

        ulong key = KeyOf(cold, slot);
        if (key == 0) return;

        int newSev;
        float hours;
        bool escalated;
        lock (_gate)
        {
            if (State.Active.Count > 512)
            {
                var drop = State.Active.OrderBy(kv => kv.Value.HoursLeft).Take(64).Select(kv => kv.Key).ToList();
                foreach (var k in drop) State.Active.Remove(k);
            }
            if (!State.Active.TryGetValue(key, out var rec))
            {
                newSev = severe ? 2 : 1;
                hours = severe ? 36f : 18f;
                State.Active[key] = new TraumaRec { Severity = newSev, HoursLeft = hours };
                escalated = true;
            }
            else if (severe && rec.Severity < 3)
            {
                newSev = rec.Severity + 1;
                hours = 24f * newSev;
                rec.Severity = newSev;
                rec.HoursLeft = Math.Max(rec.HoursLeft, hours);
                escalated = true;
            }
            else
            {
                newSev = rec.Severity;
                hours = Math.Max(rec.HoursLeft, 18f * newSev);
                rec.HoursLeft = hours;
                escalated = false;
            }
        }
        if (escalated) _inflictedDay++;
        if (cold.IsPlayer && escalated)
        {
            TraumaFeature.CombatTraumaEffect?.Apply(world, change.Character, hours);
            string nm = t.NameOf(change.Character);
            KmmEvents.Publish(world, "trauma_suffered", newSev, -1, hours, nm);
            if (!_firstTrauma)
            {
                _firstTrauma = true;
                Kmm.Log("trauma", $"first trauma ok: {nm} sev={newSev} ({TraumaFeature.SeverityLabel(newSev)}) {hours:0}h");
            }
        }
        if (cold.IsPlayer || escalated)
            lock (_gate) RefreshLiveLocked(world);
    }

    public float Rate(World world, in CombatSpeedAsk ask)
    {
        if (!KmmSettings.Instance.CombatTrauma || ask.Rate <= 0f) return ask.Rate;
        if (ask.Kind is not (CombatSpeedKind.Attack or CombatSpeedKind.Block)) return ask.Rate;
        if (!TraumaFeature.TryGet(ask.Character, out var info)) return ask.Rate;
        float mult = info.Severity switch { 1 => 0.93f, 2 => 0.86f, _ => 0.78f };
        float next = ask.Rate * mult;
        if (!float.IsFinite(next) || next <= 0f) return ask.Rate;
        if (Interlocked.Exchange(ref _firstSpeed, 1) == 0)
            Kmm.Log("trauma", $"first ICombatSpeedFilter ok: sev={info.Severity} mult={mult:0.00}");
        return next;
    }

    public float Max(World world, in PartMaxAsk ask)
    {
        if (!KmmSettings.Instance.CombatTrauma || ask.Max <= 0f) return ask.Max;
        if (!TraumaFeature.TryGet(ask.Character, out var info) || info.Severity < 2) return ask.Max;
        float mult = info.Severity >= 3 ? 0.85f : 0.92f;
        float next = ask.Max * mult;
        if (!float.IsFinite(next) || next <= 1f) return ask.Max;
        if (Interlocked.Exchange(ref _firstPart, 1) == 0)
            Kmm.Log("trauma", $"first IPartMaxFilter ok: sev={info.Severity} mult={mult:0.00}");
        return next;
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        if (_refreshAfterLoad && world.Characters.HighWater > 0)
        {
            bool done = false;
            int stored, live;
            lock (_gate)
            {
                RefreshLiveLocked(world);
                var t = world.Characters;
                foreach (var (k, rec) in State.Active)
                {
                    var cid = world.LastingIds.Find(new LastingId(k));
                    if (!cid.IsNone && t.TryResolveNext(cid, out int rs) && t.Cold(rs)?.IsPlayer == true)
                        TraumaFeature.CombatTraumaEffect?.Apply(world, cid, rec.HoursLeft);
                }
                _refreshTicks++;
                stored = State.Active.Count;
                live = TraumaFeature.LiveCount;
                if (live > 0 || _refreshTicks >= 300) { _refreshAfterLoad = false; done = true; }
            }
            if (done) Kmm.Log("trauma", $"reload trauma restored ok: stored={stored} live={live}");
        }
        int hour = (int)Math.Floor(world.GameHours);
        if (hour == State.LastHour) return;
        State.LastHour = hour;

        var pop = world.SystemOf<PopulationSystem>();
        lock (_gate)
        {
            if (State.Active.Count > 0)
            {
                var keys = State.Active.Keys.ToList();
                var t = world.Characters;
                foreach (var k in keys)
                {
                    var rec = State.Active[k];
                    float rate = 1.0f;
                    var cid = world.LastingIds.Find(new LastingId(k));
                    if (!cid.IsNone && t.TryResolveNext(cid, out int slot) && t.Cold(slot) is { } cold)
                    {
                        if (cold.InWhat != null && cold.InSomething == HeldState.Bed)
                        {
                            rate = 3.0f;
                            if (pop != null)
                            {
                                var pos = t.Previous[slot].Position;
                                foreach (var pt in world.Buildings.Towns)
                                {
                                    if (pt.Twin || !pop.Data.IsPlayerFaction(world, pt.Owner)) continue;
                                    float dx = pt.Position.X - pos.X, dz = pt.Position.Z - pos.Z;
                                    if (dx * dx + dz * dz <= pt.Radius * pt.Radius) { rate = 4.0f; break; }
                                }
                            }
                        }
                    }
                    rec.HoursLeft -= rate;
                    if (rec.HoursLeft <= 0.1f)
                    {
                        State.Active.Remove(k);
                        _recoveredDay++;
                        if (!cid.IsNone) TraumaFeature.CombatTraumaEffect?.Remove(world, cid);
                    }
                    else if (!cid.IsNone && t.TryResolveNext(cid, out int rs) && t.Cold(rs)?.IsPlayer == true)
                    {
                        TraumaFeature.CombatTraumaEffect?.Apply(world, cid, rec.HoursLeft);
                    }
                }
            }
            RefreshLiveLocked(world);
        }

        int day = hour / 24;
        if (day != State.LastDay)
        {
            if (State.LastDay != int.MinValue && (_inflictedDay > 0 || _recoveredDay > 0 || State.Active.Count > 0))
                Kmm.Log("trauma", $"day {State.LastDay}: inflicted={_inflictedDay} recovered={_recoveredDay} active={State.Active.Count}");
            _inflictedDay = _recoveredDay = 0;
            State.LastDay = day;
        }
    }

    void RefreshLiveLocked(World world)
    {
        if (State.Active.Count == 0)
        {
            TraumaFeature.Publish(new());
            return;
        }
        var map = new Dictionary<CharacterId, TraumaFeature.TraumaInfo>(Math.Min(64, State.Active.Count));
        var t = world.Characters;
        foreach (var (k, rec) in State.Active)
        {
            var cid = world.LastingIds.Find(new LastingId(k));
            if (!cid.IsNone && t.TryResolveNext(cid, out int slot) && t.Cold(slot)?.Medical?.Dead == false)
                map[cid] = new TraumaFeature.TraumaInfo(rec.Severity, rec.HoursLeft);
        }
        TraumaFeature.Publish(map);
    }

    public void Hash(ref StateHasher h)
    {
        lock (_gate)
        {
            h.Add(State.Active.Count);
            foreach (var kv in State.Active.OrderBy(x => x.Key))
            {
                h.Add(kv.Key);
                h.Add(kv.Value.Severity);
                h.Add(kv.Value.HoursLeft);
            }
        }
    }
}
