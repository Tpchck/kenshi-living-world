using System.Collections.Concurrent;
using System.Text.RegularExpressions;
using Meitou.Data.Gameplay;
using Meitou.Data.Gameplay.Bodies;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Combat;
using Meitou.Simulation.Items;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Grimdark;

/// <summary>config/grimdark.json: tunables for power-armour ballistics, firearm lethality, and battlefield armour wear.</summary>
public sealed class GrimdarkConfig
{
    public bool Enabled = true;
    public bool PowerArmourFloor = true;
    public float PowerArmourMinCut = 0.86f;
    public float PowerArmourMinBlunt = 0.72f;
    public float PowerArmourMinCutIntoStun = 0.82f;
    public bool PowerArmourAntiStagger = true;
    public float PowerArmourStaggerLightMult = 1.2f;
    public float PowerArmourStaggerHeavyMult = 1.6f;
    public string PowerArmourRx = "power (armou?r|combat|boots|helm|leg|gaunt|greave)|terminator|mark[- ]?x|mkx|astartes|ceramite|dreadnought";

    public bool ProjectileLethality = true;
    public float ProjectileBleedMult = 1.25f;
    public float ProjectileStunFrac = 0.08f;

    public bool ArmourWear = true;
    public float WearHitMin = 18f;
    public float WearPerHit = 0.015f;
    public float WearPerHitPowerArmour = 0.005f;
    public float WearMax = 0.35f;
    public float WearRecoverTownPerDay = 0.22f;
    public float WearRecoverFieldPerDay = 0.08f;

    public bool AntiCheeseXp = true;
    public float TrainingDummyMult = 0.65f;
    public float StealthCheeseMultMid = 0.75f;
    public float StealthCheeseMultHigh = 0.55f;
    public float WoundedCombatGritMult = 1.15f;
    public bool TacticalTargeting = true;
    public float ProjectileSpeedMult = 1.15f;
    public float BleedingCombatSpeedMult = 0.90f;
    public bool VitalityScaling = true;
}

public sealed class GrimdarkState
{
    public int LastDay = int.MinValue;
    public Dictionary<ulong, float> Wear = new();
}

/// <summary>
/// Grimdark realism combat system: ceramite/power-armour deflection, lethal firearms bleeding/shock, and lightweight
/// battlefield armour wear that recovers automatically when resting in towns or patching in the field.
/// </summary>
sealed class GrimdarkCombatFeature : IKmmFeature
{
    public string Id => "grimdark";
    internal static StatusEffect? BattleWornEffect;
    internal static StatusEffect? CeramitePlateEffect;
    internal static volatile float LivePlayerMaxWear;
    internal static volatile int LivePlayerWornCount;

    public void Register(ModContext c)
    {
        BattleWornEffect = c.AddStatusEffect(new StatusEffect("kmm.battle_worn_armour", "Battle-Worn Armour")
        {
            Description = "Heavy blows have battered your armour, reducing its protection. Rest in a town to repair it.",
            Tone = StatusEffectTone.Bad,
            Tags = ["derived"],
        });
        CeramitePlateEffect = c.AddStatusEffect(new StatusEffect("kmm.ceramite_plate", "Ceramite Plate")
        {
            Description = "Encased in powered ceramite armour — deflecting light blades and resisting combat stagger.",
            Tone = StatusEffectTone.Good,
            Tags = ["derived"],
        });
        c.AddSystem("kmm.grimdark", _ => new GrimdarkCombatSystem(Kmm.Config<GrimdarkConfig>("grimdark")), SystemAnchor.End);
    }
}

sealed class GrimdarkCombatSystem : KmmStateSystem<GrimdarkState>, ITickSystem, IModSaveData, ICombatHitFilter, IArmourFilter, IBlowReactionFilter, ICombatHitObserver, IExperienceFilter, ITargetScoreFilter, ICombatSpeedFilter, IPartMaxFilter, IEquipObserver, IWorldReady, IStateHashed
{
    readonly GrimdarkConfig _c;
    readonly Regex _paRx;
    readonly ConcurrentDictionary<string, bool> _paCache = new(StringComparer.Ordinal);
    readonly object _gate = new();
    long _hitsBoosted, _paDeflects, _paNoStagger, _wearHits;
    long _lastPaTick = -1;
    CharacterId _lastPaVictim = CharacterId.None;
    bool _firstHit, _firstArmour, _firstStagger, _firstWear, _firstEquip;
    int _firstXp, _firstTarget, _firstSpeed, _firstPartMax, _wearCount;
    int _lastPaAnnounceDay = int.MinValue;

    public void EquipChanged(World world, in EquipChange change)
    {
        if (!_c.Enabled || !_c.PowerArmourFloor) return;
        if (!world.Characters.TryResolveNext(change.Character, out int s) || world.Characters.Cold(s) is not { IsPlayer: true }) return;
        if (!IsPowerArmour(world, change.ItemRecord)) return;
        if (!_firstEquip) { _firstEquip = true; Kmm.Log("grimdark", $"first IEquipObserver power_armour ok: equipped={change.Equipped} item={change.ItemRecord}"); }
        if (change.Equipped)
        {
            GrimdarkCombatFeature.CeramitePlateEffect?.Apply(world, change.Character, 240f);
            int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
            if (day != _lastPaAnnounceDay)
            {
                _lastPaAnnounceDay = day;
                KmmEvents.Publish(world, "power_armour_donned", -1, -1, 0, world.Characters.NameOf(change.Character));
            }
        }
        else
        {
            GrimdarkCombatFeature.CeramitePlateEffect?.Remove(world, change.Character);
        }
    }

    public GrimdarkCombatSystem(GrimdarkConfig c)
    {
        _c = c;
        _paRx = new Regex(string.IsNullOrWhiteSpace(c.PowerArmourRx) ? "^$" : c.PowerArmourRx, RegexOptions.IgnoreCase | RegexOptions.Compiled);
    }

    bool IsPowerArmour(World world, string? recSid)
    {
        if (string.IsNullOrEmpty(recSid)) return false;
        if (_paCache.TryGetValue(recSid, out var hit)) return hit;
        var db = world.SystemOf<PopulationSystem>()?.Data.Db;
        if (db == null) return false;
        var name = db.Find(recSid)?.Name ?? "";
        bool res = !string.IsNullOrEmpty(name) && _paRx.IsMatch(name);
        _paCache[recSid] = res;
        return res;
    }

    static ulong KeyOf(World world, CharacterId id)
    {
        if (id.IsNone || !world.Characters.TryResolveNext(id, out int s) || world.Characters.Cold(s) is not { } c) return 0;
        return c.LastingId.Value != 0 ? c.LastingId.Value : (ulong)c.SpawnedTick * 1000003UL + (ulong)s;
    }

    // ---------- IPartMaxFilter (parallel, pure read): veteran toughness resilience (+10%/+18%) vs starvation fragility (-10%) ----------
    public float Max(World world, in PartMaxAsk ask)
    {
        if (!_c.Enabled || !_c.VitalityScaling || ask.Max <= 0f) return ask.Max;
        if (!world.Characters.TryResolveNext(ask.Character, out int s) || world.Characters.Cold(s) is not { } c) return ask.Max;
        if (c.Fighter?.IsAnimal == true) return ask.Max;
        float mult = 1f;
        if (c.Stats is { } st)
        {
            float tough = st[StatsEnumerated.Toughness];
            if (tough >= 85f) mult *= 1.18f;
            else if (tough >= 60f) mult *= 1.10f;
        }
        if (c.Medical is { ReallyHungry: true } && !c.Race.IsRobot)
            mult *= 0.90f;
        if (mult == 1f) return ask.Max;
        float next = ask.Max * mult;
        if (!float.IsFinite(next) || next <= 1f) return ask.Max;
        if (Interlocked.Exchange(ref _firstPartMax, 1) == 0)
            Kmm.Log("grimdark", $"first IPartMaxFilter ok: mult={mult:0.00} {ask.Max:0.0}->{next:0.0}");
        return next;
    }

    // ---------- ICombatSpeedFilter (parallel, pure read): brisker projectile ballistics + severe bleeding fatigue ----------
    public float Rate(World world, in CombatSpeedAsk ask)
    {
        if (!_c.Enabled || ask.Rate <= 0f) return ask.Rate;
        float mult = 1f;
        if (ask.Kind == CombatSpeedKind.Projectile && _c.ProjectileSpeedMult != 1f)
        {
            mult = _c.ProjectileSpeedMult;
        }
        else if (ask.Kind is CombatSpeedKind.Attack or CombatSpeedKind.Block && _c.BleedingCombatSpeedMult != 1f)
        {
            if (world.Characters.TryResolveNext(ask.Character, out int cs) && world.Characters.Cold(cs)?.Medical is { Bleeding: > 0.25f })
                mult = _c.BleedingCombatSpeedMult;
        }
        if (mult == 1f) return ask.Rate;
        float next = ask.Rate * mult;
        if (!float.IsFinite(next) || next <= 0f) return ask.Rate;
        if (Interlocked.Exchange(ref _firstSpeed, 1) == 0)
            Kmm.Log("grimdark", $"first ICombatSpeedFilter ok: kind={ask.Kind} mult={mult:0.00}");
        return next;
    }

    // ---------- ITargetScoreFilter (parallel, pure read): press staggered/bleeding foes in melee; turrets focus elites ----------
    public float Score(World world, in TargetScoreAsk ask)
    {
        if (!_c.Enabled || !_c.TacticalTargeting || ask.Score <= 0f) return ask.Score;
        float mult = 1f;
        if (ask.Kind == TargetChoiceKind.Fight)
        {
            if (ask.Candidate.Staggered) mult = 1.18f;
            else if (world.Characters.TryResolveNext(ask.Target, out int ts) && world.Characters.Cold(ts) is { } tgt)
            {
                if (tgt.Medical is { Bleeding: > 0.15f }) mult = 1.15f;
                // Shek Kingdom warrior honour: seek glory against elite opponents in melee
                else if (tgt.Stats is { } tst && tst[StatsEnumerated.MeleeAttack] >= 50f
                    && world.Characters.TryResolveNext(ask.Chooser, out int cs) && world.Characters.Cold(cs) is { } ch
                    && world.SystemOf<PopulationSystem>()?.Data.FactionId(ch.Faction) == "1082-gamedata.base")
                    mult = 1.15f;
            }
        }
        else if (ask.Kind == TargetChoiceKind.Turret)
        {
            if (world.Characters.TryResolveNext(ask.Target, out int ts) && world.Characters.Cold(ts)?.Stats is { } st && (st[StatsEnumerated.MeleeAttack] >= 55f || st[StatsEnumerated.Strength] >= 60f))
                mult = 1.20f;
        }
        if (mult == 1f) return ask.Score;
        float next = ask.Score * mult;
        if (!float.IsFinite(next)) return ask.Score;
        if (Interlocked.Exchange(ref _firstTarget, 1) == 0)
            Kmm.Log("grimdark", $"first ITargetScoreFilter ok: kind={ask.Kind} mult={mult:0.00}");
        return next;
    }

    // ---------- IExperienceFilter (parallel, pure read): curb dummy/stealth cheese, reward bloody combat grit ----------
    public float Gain(World world, in ExperienceGain gain)
    {
        if (!_c.Enabled || !_c.AntiCheeseXp || gain.Amount <= 0f) return gain.Amount;
        float mult = 1f;
        switch (gain.Source)
        {
            case ExperienceSource.Training:
                mult = _c.TrainingDummyMult;
                break;
            case ExperienceSource.Stealth:
            case ExperienceSource.Assassination:
            case ExperienceSource.Thievery:
                if (gain.Level >= 65f) mult = _c.StealthCheeseMultHigh;
                else if (gain.Level >= 40f) mult = _c.StealthCheeseMultMid;
                break;
            case ExperienceSource.Combat:
            case ExperienceSource.Injury:
                if (world.Characters.TryResolveNext(gain.Character, out int s)
                    && world.Characters.Cold(s)?.Medical is { Bleeding: > 0.05f })
                    mult = _c.WoundedCombatGritMult;
                break;
        }
        if (mult == 1f) return gain.Amount;
        float next = gain.Amount * mult;
        if (!float.IsFinite(next) || next < 0f) return gain.Amount;
        if (Interlocked.Exchange(ref _firstXp, 1) == 0)
            Kmm.Log("grimdark", $"first IExperienceFilter ok: src={gain.Source} lvl={gain.Level:0} mult={mult:0.00}");
        return next;
    }

    // ---------- ICombatHitFilter: lethal firearms & projectile shock ----------
    public void HitLanding(World world, ref PendingHit hit)
    {
        if (!_c.Enabled || !_c.ProjectileLethality || hit.Cancelled) return;
        if (hit.Source != CombatHitSource.Projectile) return;
        var p = hit.Packet;
        if (p.Pierce <= 0f) return;
        float bleed = Math.Max(0f, p.BleedMultiplier * _c.ProjectileBleedMult);
        float stun = Math.Max(0f, p.Stun + p.Pierce * _c.ProjectileStunFrac);
        if (!float.IsFinite(bleed) || !float.IsFinite(stun)) return;
        hit.Packet = p with { BleedMultiplier = bleed, Stun = stun };
        _hitsBoosted++;
        if (!_firstHit)
        {
            _firstHit = true;
            Kmm.Log("grimdark", $"first ICombatHitFilter projectile ok: pierce={p.Pierce:0.0} bleed={p.BleedMultiplier:0.00}->{bleed:0.00}");
        }
    }

    // ---------- IArmourFilter: power-armour deflection + battlefield wear ----------
    public ArmourPiece Piece(World world, in ArmourAsk ask)
    {
        if (!_c.Enabled) return ask.Piece;
        var piece = ask.Piece;
        string? recSid = ask.Item?.Record;
        bool pa = IsPowerArmour(world, recSid);
        float cut = piece.CutDefence;
        float blunt = piece.BluntDefence;
        float cis = piece.CutIntoStun;
        bool changed = false;

        if (_c.PowerArmourFloor && pa)
        {
            _lastPaTick = ask.Tick;
            _lastPaVictim = ask.Wearer;
            float nc = Math.Clamp(Math.Max(cut, _c.PowerArmourMinCut), 0f, 0.9f);
            float nb = Math.Clamp(Math.Max(blunt, _c.PowerArmourMinBlunt), 0f, 0.8f);
            float ns = Math.Clamp(Math.Max(cis, _c.PowerArmourMinCutIntoStun), 0f, 1f);
            if (nc != cut || nb != blunt || ns != cis)
            {
                cut = nc; blunt = nb; cis = ns; changed = true;
                _paDeflects++;
                if (!_firstArmour)
                {
                    _firstArmour = true;
                    Kmm.Log("grimdark", $"first IArmourFilter power_armour ok: {recSid} cut={cut:0.00} blunt={blunt:0.00}");
                }
            }
        }

        if (_c.ArmourWear && Volatile.Read(ref _wearCount) > 0)
        {
            ulong key = KeyOf(world, ask.Wearer);
            float wear = 0f;
            if (key != 0) lock (_gate) State.Wear.TryGetValue(key, out wear);
            if (wear > 0.001f)
            {
                float mult = Math.Clamp(1f - wear, 0.5f, 1f);
                cut = Math.Clamp(cut * mult, 0f, 0.9f);
                blunt = Math.Clamp(blunt * mult, 0f, 0.8f);
                changed = true;
            }
        }

        float pierce = Math.Max(0f, piece.PierceDefence);
        float cCut = Math.Clamp(cut, 0f, 0.9f);
        float cBlunt = Math.Clamp(blunt, 0f, 0.8f);
        float cCis = Math.Clamp(cis, 0f, 1f);
        if (pierce != piece.PierceDefence || cCut != piece.CutDefence || cBlunt != piece.BluntDefence || cCis != piece.CutIntoStun)
            changed = true;
        if (!changed || !float.IsFinite(cCut) || !float.IsFinite(cBlunt) || !float.IsFinite(cCis) || !float.IsFinite(pierce)) return ask.Piece;
        return piece with { CutDefence = cCut, BluntDefence = cBlunt, PierceDefence = pierce, CutIntoStun = cCis };
    }

    // ---------- IBlowReactionFilter: power armour resists light stagger and downgrades heavy knockback ----------
    public BlowReactionKind Reaction(World world, in BlowReactionAsk ask)
    {
        if (!_c.Enabled || !_c.PowerArmourAntiStagger || ask.Kind == BlowReactionKind.None) return ask.Kind;
        if (ask.Tick != _lastPaTick || ask.Victim != _lastPaVictim) return ask.Kind;
        if (ask.Kind == BlowReactionKind.Light && ask.StaggerDamage < ask.Threshold * _c.PowerArmourStaggerLightMult)
        {
            _paNoStagger++;
            if (!_firstStagger) { _firstStagger = true; Kmm.Log("grimdark", $"first IBlowReactionFilter power_armour ok: Light->None (stagger={ask.StaggerDamage:0.0})"); }
            return BlowReactionKind.None;
        }
        if (ask.Kind == BlowReactionKind.Heavy && ask.StaggerDamage < ask.Threshold * _c.PowerArmourStaggerHeavyMult)
        {
            _paNoStagger++;
            if (!_firstStagger) { _firstStagger = true; Kmm.Log("grimdark", $"first IBlowReactionFilter power_armour ok: Heavy->Light (stagger={ask.StaggerDamage:0.0})"); }
            return BlowReactionKind.Light;
        }
        return ask.Kind;
    }

    // ---------- ICombatHitObserver: accumulate battlefield wear on heavy absorbed hits ----------
    public void HitResolved(World world, in CombatHit hit)
    {
        if (!_c.Enabled || !_c.ArmourWear) return;
        float absorbed = hit.Absorbed.Cut + hit.Absorbed.Blunt + hit.Absorbed.Pierce;
        float dmg = absorbed + hit.Damage.Cut + hit.Damage.Blunt + hit.Damage.Pierce;
        if (absorbed < 2f || dmg < _c.WearHitMin) return;
        ulong key = KeyOf(world, hit.Victim);
        if (key == 0) return;
        float add = hit.Source == CombatHitSource.Projectile ? _c.WearPerHit * 1.25f : _c.WearPerHit;
        bool victimIsPlayer = world.Characters.TryResolveNext(hit.Victim, out int vs) && world.Characters.Cold(vs)?.IsPlayer == true;
        if (SurvivalFeature.PlayerInHarshBiome && victimIsPlayer)
            add *= 1.25f;
        bool shatteredNow = false;
        float nextVal = 0f;
        lock (_gate)
        {
            float cur = State.Wear.GetValueOrDefault(key);
            float next = Math.Min(_c.WearMax, cur + add);
            nextVal = next;
            if (next != cur)
            {
                State.Wear[key] = next;
                _wearHits++;
                if (victimIsPlayer && cur < 0.22f && next >= 0.22f) shatteredNow = true;
                if (victimIsPlayer && next > GrimdarkCombatFeature.LivePlayerMaxWear)
                    GrimdarkCombatFeature.LivePlayerMaxWear = next;
                if (!_firstWear)
                {
                    _firstWear = true;
                    Kmm.Log("grimdark", $"first armour wear ok: dmg={dmg:0.0} wear={next:0.000}");
                }
            }
            if (State.Wear.Count > 512)
            {
                var drop = State.Wear.OrderBy(kv => kv.Value).Take(64).Select(kv => kv.Key).ToList();
                foreach (var k in drop) State.Wear.Remove(k);
            }
            Volatile.Write(ref _wearCount, State.Wear.Count);
        }
        if (shatteredNow)
        {
            string nm = world.Characters.NameOf(hit.Victim);
            if (!string.IsNullOrEmpty(nm))
                KmmEvents.Publish(world, "armour_shattered", -1, -1, nextVal, nm);
        }
    }

    // ---------- daily maintenance & logging ----------
    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int day = (int)Math.Floor(world.GameHours / 24.0);
        lock (_gate) { if (day == State.LastDay) return; State.LastDay = day; }
        var pop = world.SystemOf<PopulationSystem>();
        int wornCount;
        lock (_gate)
        {
            var keys = State.Wear.Keys.ToList();
            foreach (var k in keys)
            {
                float rec = _c.WearRecoverFieldPerDay;
                var id = world.LastingIds.Find(new LastingId(k));
                if (pop != null && !id.IsNone && world.Characters.TryResolveNext(id, out int slot))
                {
                    var pos = world.Characters.Previous[slot].Position;
                    if (pop.Data.TownAt(pos) >= 0) rec = _c.WearRecoverTownPerDay;
                    else
                    {
                        foreach (var pt in world.Buildings.Towns)
                        {
                            if (pt.Twin || !pop.Data.IsPlayerFaction(world, pt.Owner)) continue;
                            float dx = pt.Position.X - pos.X, dz = pt.Position.Z - pos.Z;
                            if (dx * dx + dz * dz <= pt.Radius * pt.Radius) { rec = _c.WearRecoverTownPerDay * 1.25f; break; }
                        }
                    }
                }
                float next = State.Wear[k] - rec;
                if (next <= 0.001f)
                {
                    State.Wear.Remove(k);
                    if (!id.IsNone) GrimdarkCombatFeature.BattleWornEffect?.Remove(world, id);
                }
                else
                {
                    State.Wear[k] = next;
                    if (!id.IsNone)
                    {
                        if (next >= 0.15f) GrimdarkCombatFeature.BattleWornEffect?.Apply(world, id, 26.0);
                        else if (next < 0.10f) GrimdarkCombatFeature.BattleWornEffect?.Remove(world, id);
                    }
                }
            }
            wornCount = State.Wear.Count;
            Volatile.Write(ref _wearCount, wornCount);
            RefreshPlayerWearLocked(world);
        }
        Kmm.Log("grimdark", $"day {day}: proj_boosted={Interlocked.Exchange(ref _hitsBoosted, 0)} pa_deflects={Interlocked.Exchange(ref _paDeflects, 0)} pa_nostagger={Interlocked.Exchange(ref _paNoStagger, 0)} wear_hits={Interlocked.Exchange(ref _wearHits, 0)} worn_chars={wornCount}");
    }

    void RefreshPlayerWearLocked(World world)
    {
        float maxW = 0f;
        int cnt = 0;
        var t = world.Characters;
        for (int i = 0; i < t.HighWater; i++)
        {
            if (t.Cold(i) is not { IsPlayer: true, Medical.Dead: false } c) continue;
            ulong k = c.LastingId.Value != 0 ? c.LastingId.Value : (ulong)c.SpawnedTick * 1000003UL + (ulong)i;
            if (State.Wear.TryGetValue(k, out float w) && w > 0.01f)
            {
                if (w > maxW) maxW = w;
                if (w >= 0.15f) cnt++;
            }
        }
        GrimdarkCombatFeature.LivePlayerMaxWear = maxW;
        GrimdarkCombatFeature.LivePlayerWornCount = cnt;
    }

    public void Ready(World world, bool fromSave)
    {
        lock (_gate)
        {
            Volatile.Write(ref _wearCount, State.Wear.Count);
            RefreshPlayerWearLocked(world);
        }
    }

    public void Hash(ref StateHasher h)
    {
        lock (_gate)
            foreach (var kv in State.Wear.OrderBy(x => x.Key))
            {
                h.Add(kv.Key);
                h.Add(kv.Value);
            }
    }
}
