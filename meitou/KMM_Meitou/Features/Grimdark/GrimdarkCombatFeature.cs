using System.Collections.Concurrent;
using System.Numerics;
using System.Text.RegularExpressions;
using Meitou.Data.Characters;
using Meitou.Data.Gameplay;
using Meitou.Data.Gameplay.Bodies;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Combat;
using Meitou.Simulation.Dialogue;
using Meitou.Simulation.Items;
using Meitou.Simulation.Population;
using Kmm.Meitou.Features.Reputation;
using Kmm.Meitou.Features.Sanity;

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
    internal static ModMeter? ArmourMeter;
    internal static volatile float LivePlayerMaxWear;
    internal static volatile Regex? SharedPowerArmourRx;
    internal static readonly ConcurrentDictionary<CharacterId, long> RecentPaDeflects = new();
    internal sealed record BattleReportRow(int Day, string Location, string Opponent, int DmgDealt, int DmgTaken, int HitsLanded, int HitsTaken, int ArmourWearEvents, int KosInflicted, int KosSuffered, string Region = "");
    static volatile BattleReportRow[] _battleReports = Array.Empty<BattleReportRow>();
    internal static BattleReportRow[] ReadBattleReports() => _battleReports;
    internal static void PublishBattleReports(BattleReportRow[] rows) => _battleReports = rows;
    static volatile Dictionary<CharacterId, float> _playerWearByChar = new();
    static readonly Dictionary<CharacterId, float> EmptyWear = new();

    internal static float WearOf(CharacterId id) => _playerWearByChar.TryGetValue(id, out float w) ? w : 0f;
    internal static void PublishPlayerWear(Dictionary<CharacterId, float> map) => _playerWearByChar = map.Count > 0 ? map : EmptyWear;
    internal static bool IsPowerArmourName(string? name) => !string.IsNullOrEmpty(name) && SharedPowerArmourRx is { } rx && rx.IsMatch(name);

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
        ArmourMeter = c.AddMedicalMeter("Armour");
        int firstFlash = 0;
        c.AddCombatHitFeed(hits =>
        {
            if (!KmmSettings.Instance.CeramiteFlash || RecentPaDeflects.IsEmpty) return;
            long now = Environment.TickCount64;
            for (int i = 0; i < hits.Count; i++)
            {
                var victim = hits[i].Victim;
                if (!RecentPaDeflects.TryRemove(victim, out long ts) || now - ts > 600) continue;
                c.Glow(GlowTarget.Worn(victim, AttachSlot.Body), new Vector3(0.82f, 0.92f, 1.0f), seconds: 0.25f, strength: 0.72f);
                if (Interlocked.Exchange(ref firstFlash, 1) == 0)
                    Kmm.Log("grimdark", "first ceramite deflection glow ok");
            }
        });
        c.AddSystem("kmm.grimdark", _ => new GrimdarkCombatSystem(Kmm.Config<GrimdarkConfig>("grimdark")), SystemAnchor.End);
    }
}

sealed class GrimdarkCombatSystem : KmmStateSystem<GrimdarkState>, ITickSystem, IModSaveData, ICombatHitFilter, IArmourFilter, IBlowReactionFilter, ICombatHitObserver, IKnockoutObserver, IExperienceFilter, ITargetScoreFilter, ICombatSpeedFilter, IPartMaxFilter, IEquipObserver, ICharacterSpawnObserver, IWorldReady, IStateHashed
{
    readonly GrimdarkConfig _c;
    readonly Regex _paRx;
    readonly ConcurrentDictionary<string, bool> _paCache = new(StringComparer.Ordinal);
    readonly Dictionary<ulong, double> _patchUntil = new();
    readonly List<ItemInstance> _lastTickPieces = new(8);
    readonly object _gate = new();
    readonly object _scratchGate = new();
    readonly object _battleGate = new();
    readonly HashSet<ulong> _wearSeeded = new();
    readonly List<GrimdarkCombatFeature.BattleReportRow> _recentBattles = new(6);
    bool _battleActive;
    double _lastBattleHour;
    float _battleDmgDealt, _battleDmgTaken;
    int _battleHitsLanded, _battleHitsTaken, _battleWearEvents, _battleKosInflicted, _battleKosSuffered;
    int _battleEnemyFac = -1;
    readonly Dictionary<int, int> _battleFacHits = new();
    string _battleLoc = "";
    string _battleRegion = "";
    readonly ConcurrentDictionary<CharacterId, byte> _scrapArmour = new();
    int _firstScrapBleed, _firstIronWillDmg, _firstBloodiedEdge;
    long _hitsBoosted, _paDeflects, _paNoStagger, _wearHits;
    long _lastPaTick = -1;
    CharacterId _lastPaVictim = CharacterId.None;
    long _lastWearTick = -1;
    CharacterId _lastWearVictim = CharacterId.None;
    bool _firstHit, _firstStagger, _firstWear, _firstEquip, _firstSpawnDur;
    bool _lastMetersPref = true;
    int _firstXp, _firstTarget, _firstSpeed, _firstPartMax, _firstArmour, _wearCount;
    int _lastWearSweepHour = int.MinValue;
    int _shekFaction = -2; // -2 unset, -1 absent
    int _lastPaAnnounceDay = int.MinValue;

    public void CharacterSpawned(World world, in CharacterSpawned spawn)
    {
        if (!_c.Enabled || !KmmSettings.Instance.ItemArmourDurability) return;
        var t = world.Characters;
        if (!t.TryResolveNext(spawn.Character, out int slot) || t.Cold(slot) is not { IsPlayer: false } cold) return;
        if (cold.Fighter?.IsAnimal == true) return;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null) return;
        SeedNpcArmourWear(world, pop, cold, slot, spawn.Faction, spawn.IsUnique);
    }

    int SeedNpcArmourWear(World world, PopulationSystem pop, CharacterCold cold, int slot, int faction, bool isUnique)
    {
        if (cold.Inventory is not { } inv) return 0;
        var db = pop.Data.Db;
        int minCond = 60, maxCond = 85;
        if (isUnique)
        {
            minCond = 92; maxCond = 100;
        }
        else if (faction >= 0 && faction < pop.Data.Factions.Count)
        {
            var fac = pop.Data.FactionRecord(faction);
            string fname = fac.Name ?? "";
            if (fac.FundamentalType == FundamentalType.Bandit
                || fname.Contains("Bandit", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Starving", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Hungry", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Cannibal", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Fogmen", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Shrieking", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Reaver", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Outlaw", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Vagrant", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Rebel", StringComparison.OrdinalIgnoreCase))
            {
                minCond = 25; maxCond = 58;
            }
            else if (fname.Contains("Holy Nation", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("United Cities", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Shek", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Tech Hunter", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Anti-Slaver", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Flotsam", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Paladin", StringComparison.OrdinalIgnoreCase)
                || fname.Contains("Samurai", StringComparison.OrdinalIgnoreCase))
            {
                minCond = 84; maxCond = 100;
            }
        }
        ulong seedBase = cold.LastingId.Value != 0 ? cold.LastingId.Value : (ulong)slot * 1000003UL;
        int touched = 0;
        bool hadArmour = false;
        for (int i = 0; i < inv.Items.Count; i++)
        {
            var item = inv.Items[i];
            if (!ArmourDurability.IsEquippedArmour(item, db)) continue;
            hadArmour = true;
            if (ArmourDurability.HasTag(item)) continue;
            bool pa = IsPowerArmour(world, item.Record);
            int lo = pa ? Math.Max(94, minCond) : minCond;
            int hi = pa ? 100 : maxCond;
            double r = Kmm.Roll(world, seedBase ^ Kmm.Hash(item.Record ?? ""), (ulong)i);
            int pct = lo + (int)Math.Floor(r * (hi - lo + 1));
            pct = Math.Clamp(pct, lo, hi);
            ArmourDurability.Set(item, pct);
            touched++;
        }
        if (hadArmour)
        {
            if (_wearSeeded.Count > 8192) _wearSeeded.Clear();
            _wearSeeded.Add(seedBase);
        }
        if (touched > 0 && !_firstSpawnDur)
        {
            _firstSpawnDur = true;
            Kmm.Log("grimdark", $"first faction spawn durability ok: fac={faction} pieces={touched} range={minCond}-{maxCond}%");
        }
        return touched;
    }

    public void EquipChanged(World world, in EquipChange change)
    {
        if (!_c.Enabled) return;
        if (!world.Characters.TryResolveNext(change.Character, out int s) || world.Characters.Cold(s) is not { IsPlayer: true }) return;
        if (KmmSettings.Instance.ItemArmourDurability)
            lock (_gate) RefreshPlayerWearLocked(world);
        if (!_c.PowerArmourFloor || !IsPowerArmour(world, change.ItemRecord)) return;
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
        GrimdarkCombatFeature.SharedPowerArmourRx = _paRx;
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
        if (c.Medical is { ReallyHungry: true } && c.Race is { IsRobot: false })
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
                    && ch.Faction >= 0 && ch.Faction == Volatile.Read(ref _shekFaction))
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
        if (!float.IsFinite(next) || next < 0f) return ask.Score;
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

    // ---------- ICombatHitFilter: lethal firearms & projectile shock + ruined (Scrap) armour bleed ----------
    public void HitLanding(World world, ref PendingHit hit)
    {
        if (!_c.Enabled || hit.Cancelled) return;
        var p = hit.Packet;
        bool changed = false;
        float bleed = p.BleedMultiplier;
        float stun = p.Stun;
        float cut = p.Cut;
        float blunt = p.Blunt;
        float pierce = p.Pierce;

        if (_c.ProjectileLethality && hit.Source == CombatHitSource.Projectile && p.Pierce > 0f)
        {
            if (bleed > 0f) bleed = Math.Max(0f, bleed * _c.ProjectileBleedMult);
            if (stun >= 0f) stun = Math.Max(0f, stun + p.Pierce * _c.ProjectileStunFrac);
            changed = true;
            Interlocked.Increment(ref _hitsBoosted);
            if (!_firstHit)
            {
                _firstHit = true;
                Kmm.Log("grimdark", $"first ICombatHitFilter projectile ok: pierce={p.Pierce:0.0} bleed={p.BleedMultiplier:0.00}->{bleed:0.00}");
            }
        }
        else if (hit.Source != CombatHitSource.Projectile && !hit.Attacker.IsNone)
        {
            // Iron Will clutch damage (+12% melee)
            bool atkBroken = false;
            if (KmmSettings.Instance.SanitySystem && SanityFeature.TryGet(hit.Attacker, out var av))
            {
                atkBroken = (ResolveState)av.Resolve == ResolveState.Broken;
                if ((ResolveState)av.Resolve == ResolveState.IronWill)
                {
                    if (cut > 0f) cut *= 1.12f;
                    if (blunt > 0f) blunt *= 1.12f;
                    if (pierce > 0f) pierce *= 1.12f;
                    changed = true;
                    if (Interlocked.Exchange(ref _firstIronWillDmg, 1) == 0)
                        Kmm.Log("grimdark", "first iron_will clutch damage ok (+12% melee)");
                }
            }
            // Bloodied Edge last stand (symmetrical for players & NPCs): low blood fuels desperate strikes (+10% melee), unless Shattered Mind
            if (!atkBroken && world.Characters.TryResolveNext(hit.Attacker, out int ats)
                && world.Characters.Cold(ats) is { Medical: { Dead: false, Blood: < 42f and > 5f } } ac
                && ac.Fighter?.IsAnimal != true)
            {
                if (cut > 0f) cut *= 1.10f;
                if (blunt > 0f) blunt *= 1.10f;
                if (pierce > 0f) pierce *= 1.10f;
                changed = true;
                if (Interlocked.Exchange(ref _firstBloodiedEdge, 1) == 0)
                    Kmm.Log("grimdark", "first bloodied_edge last stand ok (+10% melee)");
            }
        }

        // Bloodied victims stagger harder under incoming blows (+10% stun)
        if (world.Characters.TryResolveNext(hit.Victim, out int vts)
            && world.Characters.Cold(vts) is { Medical: { Dead: false, Blood: < 42f } } vcHit
            && vcHit.Fighter?.IsAnimal != true)
        {
            if (stun > 0f) { stun *= 1.10f; changed = true; }
        }

        if (KmmSettings.Instance.ItemArmourDurability && _scrapArmour.ContainsKey(hit.Victim))
        {
            if (bleed > 0f) bleed *= 1.20f;
            if (stun > 0f) stun *= 1.15f;
            changed = true;
            if (Interlocked.Exchange(ref _firstScrapBleed, 1) == 0)
                Kmm.Log("grimdark", "first scrap armour bleed penalty ok (+20% bleed, +15% stun)");
        }

        if (!changed || !float.IsFinite(bleed) || !float.IsFinite(stun) || !float.IsFinite(cut) || !float.IsFinite(blunt) || !float.IsFinite(pierce)) return;
        hit.Packet = p with { Cut = cut, Blunt = blunt, Pierce = pierce, BleedMultiplier = bleed, Stun = stun };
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
            lock (_scratchGate)
            {
                _lastPaTick = ask.Tick;
                _lastPaVictim = ask.Wearer;
            }
            float nc = Math.Clamp(Math.Max(cut, _c.PowerArmourMinCut), 0f, 0.9f);
            float nb = Math.Clamp(Math.Max(blunt, _c.PowerArmourMinBlunt), 0f, 0.8f);
            float ns = Math.Clamp(Math.Max(cis, _c.PowerArmourMinCutIntoStun), 0f, 1f);
            if (nc != cut || nb != blunt || ns != cis)
            {
                cut = nc; blunt = nb; cis = ns; changed = true;
                Interlocked.Increment(ref _paDeflects);
                if (GrimdarkCombatFeature.RecentPaDeflects.Count > 64) GrimdarkCombatFeature.RecentPaDeflects.Clear();
                GrimdarkCombatFeature.RecentPaDeflects[ask.Wearer] = Environment.TickCount64;
                if (Interlocked.Exchange(ref _firstArmour, 1) == 0)
                    Kmm.Log("grimdark", $"first IArmourFilter power_armour ok: {recSid} cut={cut:0.00} blunt={blunt:0.00}");
            }
        }

        lock (_scratchGate)
        {
            if (ask.Tick != _lastWearTick || ask.Wearer != _lastWearVictim)
            {
                _lastWearTick = ask.Tick;
                _lastWearVictim = ask.Wearer;
                _lastTickPieces.Clear();
            }
            if (ask.Item != null && _lastTickPieces.Count < 8)
                _lastTickPieces.Add(ask.Item);
        }

        if (_c.ArmourWear && KmmSettings.Instance.ItemArmourDurability && ask.Item != null)
        {
            int cond = ArmourDurability.Get(ask.Item);
            if (cond < 20)
            {
                if (_scrapArmour.Count > 512) _scrapArmour.Clear();
                _scrapArmour[ask.Wearer] = 1;
            }
            if (cond < 90)
            {
                float mult = ArmourDurability.DefenceMult(cond);
                cut = Math.Clamp(cut * mult, 0f, 0.9f);
                blunt = Math.Clamp(blunt * mult, 0f, 0.8f);
                changed = true;
            }
        }
        else if (_c.ArmourWear && !KmmSettings.Instance.ItemArmourDurability && Volatile.Read(ref _wearCount) > 0)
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
        long paTick; CharacterId paVictim;
        lock (_scratchGate) { paTick = _lastPaTick; paVictim = _lastPaVictim; }
        if (ask.Tick != paTick || ask.Victim != paVictim) return ask.Kind;
        if (ask.Kind == BlowReactionKind.Light && ask.StaggerDamage < ask.Threshold * _c.PowerArmourStaggerLightMult)
        {
            Interlocked.Increment(ref _paNoStagger);
            if (!_firstStagger) { _firstStagger = true; Kmm.Log("grimdark", $"first IBlowReactionFilter power_armour ok: Light->None (stagger={ask.StaggerDamage:0.0})"); }
            return BlowReactionKind.None;
        }
        if (ask.Kind == BlowReactionKind.Heavy && ask.StaggerDamage < ask.Threshold * _c.PowerArmourStaggerHeavyMult)
        {
            Interlocked.Increment(ref _paNoStagger);
            if (!_firstStagger) { _firstStagger = true; Kmm.Log("grimdark", $"first IBlowReactionFilter power_armour ok: Heavy->Light (stagger={ask.StaggerDamage:0.0})"); }
            return BlowReactionKind.Light;
        }
        return ask.Kind;
    }

    // ---------- ICombatHitObserver: accumulate battlefield wear on heavy absorbed hits ----------
    public void HitResolved(World world, in CombatHit hit)
    {
        if (!_c.Enabled) return;
        float absorbed = hit.Absorbed.Cut + hit.Absorbed.Blunt + hit.Absorbed.Pierce;
        float dmg = absorbed + hit.Damage.Cut + hit.Damage.Blunt + hit.Damage.Pierce;
        if (!world.Characters.TryResolveNext(hit.Victim, out int vs) || world.Characters.Cold(vs) is not { } vc) return;
        bool victimIsPlayer = vc.IsPlayer;
        bool attackerIsPlayer = !hit.Attacker.IsNone && world.Characters.TryResolveNext(hit.Attacker, out int ats) && world.Characters.Cold(ats) is { IsPlayer: true };
        if (KmmSettings.Instance.BattleDebriefs && (victimIsPlayer || attackerIsPlayer) && dmg > 0f)
        {
            lock (_battleGate)
            {
                if (!_battleActive)
                {
                    _battleActive = true;
                    _battleDmgDealt = _battleDmgTaken = 0f;
                    _battleHitsLanded = _battleHitsTaken = _battleWearEvents = _battleKosInflicted = _battleKosSuffered = 0;
                    _battleEnemyFac = -1;
                    _battleFacHits.Clear();
                    _battleLoc = "";
                    _battleRegion = "";
                }
                _lastBattleHour = world.GameHours;
                if (attackerIsPlayer && !victimIsPlayer)
                {
                    _battleDmgDealt += dmg;
                    _battleHitsLanded++;
                    if (vc.Faction >= 0)
                    {
                        _battleFacHits[vc.Faction] = _battleFacHits.GetValueOrDefault(vc.Faction) + 1;
                        if (_battleEnemyFac < 0) _battleEnemyFac = vc.Faction;
                    }
                }
                if (victimIsPlayer)
                {
                    _battleDmgTaken += dmg;
                    _battleHitsTaken++;
                    if (absorbed >= 2f && dmg >= _c.WearHitMin) _battleWearEvents++;
                    if (!attackerIsPlayer && !hit.Attacker.IsNone && world.Characters.TryResolveNext(hit.Attacker, out int as2) && world.Characters.Cold(as2) is { } ac2 && ac2.Faction >= 0)
                    {
                        _battleFacHits[ac2.Faction] = _battleFacHits.GetValueOrDefault(ac2.Faction) + 1;
                        if (_battleEnemyFac < 0) _battleEnemyFac = ac2.Faction;
                    }
                }
                if (_battleLoc.Length == 0 || _battleRegion.Length == 0)
                {
                    var popB = world.SystemOf<PopulationSystem>();
                    if (popB != null)
                    {
                        var pos = world.Characters.Previous[vs].Position;
                        if (_battleLoc.Length == 0)
                        {
                            int site = popB.Data.TownAt(pos);
                            if (site >= 0 && site < popB.Data.Sites.Count)
                                _battleLoc = (popB.Data.Sites[site].Record?.Name ?? "").Trim();
                            else if (world.Buildings.Towns.Count > 0)
                            {
                                foreach (var pt in world.Buildings.Towns)
                                {
                                    if (pt.Twin || !popB.Data.IsPlayerFaction(world, pt.Owner)) continue;
                                    float dx = pt.Position.X - pos.X, dz = pt.Position.Z - pos.Z;
                                    if (dx * dx + dz * dz <= pt.Radius * pt.Radius)
                                    {
                                        _battleLoc = string.IsNullOrWhiteSpace(pt.Name) ? "Your Outpost" : pt.Name.Trim();
                                        break;
                                    }
                                }
                            }
                        }
                        if (_battleRegion.Length == 0 && popB.Data.BiomeGroupAt(new Vector2(pos.X, pos.Z)) is { } bid && popB.Data.Db.Find(bid)?.Name is { } bn)
                            _battleRegion = bn.Trim();
                    }
                }
            }
        }
        if (!_c.ArmourWear) return;
        if (absorbed < 2f || dmg < _c.WearHitMin) return;

        if (KmmSettings.Instance.ItemArmourDurability && vc.Inventory is { } inv)
        {
            bool shatteredNow = false;
            int minAfter = 100;
            bool hitAny = false;
            ItemInstance[]? pieces = null;
            lock (_scratchGate)
            {
                if (hit.Tick == _lastWearTick && hit.Victim == _lastWearVictim && _lastTickPieces.Count > 0)
                    pieces = _lastTickPieces.ToArray();
            }
            if (pieces != null)
            {
                for (int i = 0; i < pieces.Length; i++)
                {
                    var item = pieces[i];
                    bool pa = IsPowerArmour(world, item.Record);
                    int loss = pa ? 1 : (hit.Source == CombatHitSource.Projectile ? 2 : 1);
                    if (victimIsPlayer && SurvivalFeature.PlayerInHarshBiome) loss += 1;
                    int cur = ArmourDurability.Get(item);
                    int next = Math.Max(0, cur - loss);
                    if (next != cur)
                    {
                        ArmourDurability.Set(item, next);
                        hitAny = true;
                        Interlocked.Increment(ref _wearHits);
                        if (victimIsPlayer && cur >= 45 && next < 45) shatteredNow = true;
                    }
                    if (next < minAfter) minAfter = next;
                }
            }
            else
            {
                var db = world.SystemOf<PopulationSystem>()?.Data.Db;
                int equippedCount = 0;
                for (int i = 0; i < inv.Items.Count; i++)
                    if (ArmourDurability.IsEquippedArmour(inv.Items[i], db)) equippedCount++;
                if (equippedCount > 0)
                {
                    int targetIdx = (int)(((ulong)hit.Tick + (ulong)(uint)vs) % (ulong)equippedCount);
                    int seen = 0;
                    for (int i = 0; i < inv.Items.Count; i++)
                    {
                        var item = inv.Items[i];
                        if (!ArmourDurability.IsEquippedArmour(item, db)) continue;
                        if (seen++ != targetIdx) continue;
                        bool pa = IsPowerArmour(world, item.Record);
                        int loss = pa ? 1 : (hit.Source == CombatHitSource.Projectile ? 2 : 1);
                        if (victimIsPlayer && SurvivalFeature.PlayerInHarshBiome) loss += 1;
                        int cur = ArmourDurability.Get(item);
                        int next = Math.Max(0, cur - loss);
                        if (next != cur)
                        {
                            ArmourDurability.Set(item, next);
                            hitAny = true;
                            Interlocked.Increment(ref _wearHits);
                            if (victimIsPlayer && cur >= 45 && next < 45) shatteredNow = true;
                        }
                        if (next < minAfter) minAfter = next;
                        break;
                    }
                }
            }
            if (hitAny && !_firstWear)
            {
                _firstWear = true;
                Kmm.Log("grimdark", $"first per-item armour wear ok: dmg={dmg:0.0} min_cond={minAfter}% player={victimIsPlayer}");
            }
            if (shatteredNow)
            {
                string nm = world.Characters.NameOf(hit.Victim);
                if (!string.IsNullOrEmpty(nm))
                    KmmEvents.Publish(world, "armour_shattered", -1, -1, (100 - minAfter) / 100.0, nm);
            }
            if (victimIsPlayer && hitAny)
                lock (_gate) RefreshPlayerWearLocked(world);
            return;
        }

        ulong key = KeyOf(world, hit.Victim);
        if (key == 0) return;
        float add = hit.Source == CombatHitSource.Projectile ? _c.WearPerHit * 1.25f : _c.WearPerHit;
        if (SurvivalFeature.PlayerInHarshBiome && victimIsPlayer)
            add *= 1.25f;
        bool oldShattered = false;
        float nextVal = 0f;
        lock (_gate)
        {
            float cur = State.Wear.GetValueOrDefault(key);
            float next = Math.Min(_c.WearMax, cur + add);
            nextVal = next;
            if (next != cur)
            {
                State.Wear[key] = next;
                Interlocked.Increment(ref _wearHits);
                if (victimIsPlayer && cur < 0.22f && next >= 0.22f) oldShattered = true;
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
        if (oldShattered)
        {
            string nm = world.Characters.NameOf(hit.Victim);
            if (!string.IsNullOrEmpty(nm))
                KmmEvents.Publish(world, "armour_shattered", -1, -1, nextVal, nm);
        }
        if (victimIsPlayer)
        {
            lock (_gate) RefreshPlayerWearLocked(world);
        }
    }

    // ---------- daily maintenance & logging ----------
    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        if (commands.Count > 0) HandleFieldPatches(world, commands);
        FlushBattleSummary(world);
        bool metersPref = KmmSettings.Instance.ShowMedicalMeters;
        if (metersPref != _lastMetersPref)
        {
            _lastMetersPref = metersPref;
            lock (_gate) RefreshPlayerWearLocked(world);
        }
        int hour = (int)Math.Floor(world.GameHours);
        if (KmmSettings.Instance.ItemArmourDurability && hour != _lastWearSweepHour)
        {
            _lastWearSweepHour = hour;
            var sweepPop = world.SystemOf<PopulationSystem>();
            if (sweepPop != null)
            {
                var st = world.Characters;
                int scanned = 0;
                for (int i = 0; i < st.HighWater && scanned < 128; i++)
                {
                    if (st.Cold(i) is not { IsPlayer: false, Medical.Dead: false, Inventory: not null } sc) continue;
                    if (sc.Fighter?.IsAnimal == true) continue;
                    ulong sb = sc.LastingId.Value != 0 ? sc.LastingId.Value : (ulong)i * 1000003UL;
                    if (_wearSeeded.Contains(sb)) continue;
                    SeedNpcArmourWear(world, sweepPop, sc, i, sc.Faction, false);
                    scanned++;
                }
            }
        }
        int day = (int)Math.Floor(world.GameHours / 24.0);
        lock (_gate) { if (day == State.LastDay) return; State.LastDay = day; }
        var pop = world.SystemOf<PopulationSystem>();
        if (KmmSettings.Instance.ItemArmourDurability)
        {
            var t = world.Characters;
            var db = pop?.Data.Db;
            int mended = 0;
            for (int i = 0; i < t.HighWater; i++)
            {
                if (t.Cold(i) is not { IsPlayer: true, Medical.Dead: false, Inventory: { } inv }) continue;
                int restore = 5;
                if (pop != null)
                {
                    var pos = t.Previous[i].Position;
                    if (pop.Data.TownAt(pos) >= 0) restore = 15;
                    else
                    {
                        foreach (var pt in world.Buildings.Towns)
                        {
                            if (pt.Twin || !pop.Data.IsPlayerFaction(world, pt.Owner)) continue;
                            float dx = pt.Position.X - pos.X, dz = pt.Position.Z - pos.Z;
                            if (dx * dx + dz * dz <= pt.Radius * pt.Radius) { restore = 25; break; }
                        }
                    }
                }
                for (int j = 0; j < inv.Items.Count; j++)
                {
                    var item = inv.Items[j];
                    if (!ArmourDurability.IsEquippedArmour(item, db)) continue;
                    int cur = ArmourDurability.Get(item);
                    if (cur < 100) { ArmourDurability.Set(item, Math.Min(100, cur + restore)); mended++; }
                }
            }
            lock (_gate) RefreshPlayerWearLocked(world);
            Kmm.Log("grimdark", $"day {day}: proj_boosted={Interlocked.Exchange(ref _hitsBoosted, 0)} pa_deflects={Interlocked.Exchange(ref _paDeflects, 0)} pa_nostagger={Interlocked.Exchange(ref _paNoStagger, 0)} wear_hits={Interlocked.Exchange(ref _wearHits, 0)} items_mended={mended}");
            return;
        }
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

    static readonly Vector4 ColWearSub = new(1.0f, 0.46f, 0.18f, 1f);

    static void SyncArmourMeter(CharacterCold cold, float wear)
    {
        var meter = GrimdarkCombatFeature.ArmourMeter;
        if (meter == null) return;
        if (!KmmSettings.Instance.ShowMedicalMeters || wear <= 0.01f)
        {
            meter.Clear(cold);
            return;
        }
        float integrity = Math.Clamp(1f - wear, 0f, 1f);
        int pct = (int)MathF.Round(integrity * 100f);
        bool battered = wear >= 0.22f;
        meter.Set(cold, new MeterReading(integrity, $"{pct}%")
        {
            Yellow = !battered ? 1f : 0f,
            Red = battered ? 1f : 0f,
            Arrows = battered ? "<<" : "",
            Tooltip = battered
                ? "Armour heavily battered — rest in a town or outpost to repair."
                : "Battlefield armour wear — recovers while resting.",
        });
    }

    void RefreshPlayerWearLocked(World world)
    {
        float maxW = 0f;
        var wearMap = new Dictionary<CharacterId, float>();
        var tagMap = new Dictionary<CharacterId, KmmNameTags.CharacterTag>();
        var t = world.Characters;
        var db = world.SystemOf<PopulationSystem>()?.Data.Db;
        bool perItem = KmmSettings.Instance.ItemArmourDurability;
        for (int i = 0; i < t.HighWater; i++)
        {
            if (t.Cold(i) is not { IsPlayer: true, Medical.Dead: false } c) continue;
            float w = 0f;
            if (perItem && c.Inventory is { } inv)
            {
                int minCond = 100;
                for (int j = 0; j < inv.Items.Count; j++)
                {
                    var item = inv.Items[j];
                    if (!ArmourDurability.IsEquippedArmour(item, db)) continue;
                    int cond = ArmourDurability.Get(item);
                    if (cond < minCond) minCond = cond;
                }
                if (minCond < 99) w = (100 - minCond) / 100f;
                var cid0 = t.IdOf(i);
                if (w >= 0.31f) GrimdarkCombatFeature.BattleWornEffect?.Apply(world, cid0, 26.0);
                else if (w < 0.15f) GrimdarkCombatFeature.BattleWornEffect?.Remove(world, cid0);
            }
            else
            {
                ulong k = c.LastingId.Value != 0 ? c.LastingId.Value : (ulong)c.SpawnedTick * 1000003UL + (ulong)i;
                w = State.Wear.TryGetValue(k, out float v) && v > 0.01f ? v : 0f;
            }
            SyncArmourMeter(c, w);
            if (w <= 0f) continue;
            var cid = t.IdOf(i);
            wearMap[cid] = w;
            if (w > maxW) maxW = w;
            bool battered = perItem ? w >= 0.31f : w >= 0.22f;
            if (battered)
            {
                int integrity = (int)Math.Clamp(MathF.Round((1f - w) * 100f), 0f, 100f);
                tagMap[cid] = new KmmNameTags.CharacterTag(
                    ForceVisible: false,
                    NameColour: null,
                    Subtitle: $"ARMOUR BATTERED ({integrity}%)",
                    SubtitleColour: ColWearSub);
            }
        }
        GrimdarkCombatFeature.LivePlayerMaxWear = maxW;
        GrimdarkCombatFeature.PublishPlayerWear(wearMap);
        KmmNameTags.PublishWear(tagMap);
    }

    void HandleFieldPatches(World world, IReadOnlyList<SimCommand> commands)
    {
        var t = world.Characters;
        var pop = world.SystemOf<PopulationSystem>();
        var db = pop?.Data.Db;
        DialogueSystem? dlg = null;
        for (int i = 0; i < commands.Count; i++)
        {
            if (commands[i] is RepairSquadArmourCommand rcmd)
            {
                HandleSquadRepair(world, rcmd, pop, db, dlg ??= world.SystemOf<DialogueSystem>());
                continue;
            }
            if (commands[i] is not FieldPatchArmourCommand cmd) continue;
            if (!t.TryResolveNext(cmd.Character, out int slot) || t.Cold(slot) is not { IsPlayer: true, Medical: { Dead: false, Incapacitated: false }, IsImprisoned: false } cold)
                continue;
            dlg ??= world.SystemOf<DialogueSystem>();
            if (cold.InCombat)
            {
                dlg?.Say(world, cmd.Character, "Can't patch armour in the middle of a fight!", new SpeechOptions { OnlyWhenFree = false, Logged = false });
                continue;
            }
            ulong key = KeyOf(world, cmd.Character);
            if (key == 0) continue;
            bool inShelter = false;
            if (pop != null)
            {
                var pos = t.Previous[slot].Position;
                if (pop.Data.TownAt(pos) >= 0) inShelter = true;
                else
                {
                    foreach (var pt in world.Buildings.Towns)
                    {
                        if (pt.Twin || !pop.Data.IsPlayerFaction(world, pt.Owner)) continue;
                        float dx = pt.Position.X - pos.X, dz = pt.Position.Z - pos.Z;
                        if (dx * dx + dz * dz <= pt.Radius * pt.Radius) { inShelter = true; break; }
                    }
                }
            }
            if (KmmSettings.Instance.ItemArmourDurability && cold.Inventory is { } inv)
            {
                if (!inShelter && _patchUntil.TryGetValue(key, out double pUntil) && world.GameHours < pUntil)
                {
                    dlg?.Say(world, cmd.Character, "Already patched what I could — visit a town smith or your outpost for full repairs.", new SpeechOptions { OnlyWhenFree = false, Logged = false });
                    continue;
                }
                int cap = inShelter ? 100 : 75;
                int patched = 0;
                for (int j = 0; j < inv.Items.Count; j++)
                {
                    var item = inv.Items[j];
                    if (!ArmourDurability.IsEquippedArmour(item, db)) continue;
                    int curCond = ArmourDurability.Get(item);
                    if (curCond >= cap) continue;
                    int target = Math.Min(cap, curCond + (inShelter ? 100 : 25));
                    ArmourDurability.Set(item, target);
                    patched++;
                }
                if (patched == 0)
                {
                    dlg?.Say(world, cmd.Character, inShelter ? "Armour is already in top shape." : "Field patches won't hold past 75% — find a smith.", new SpeechOptions { OnlyWhenFree = false, Logged = false });
                    continue;
                }
                if (!inShelter)
                {
                    if (_patchUntil.Count > 128) _patchUntil.Clear();
                    _patchUntil[key] = world.GameHours + 4.0;
                }
                lock (_gate) RefreshPlayerWearLocked(world);
                dlg?.Say(world, cmd.Character, inShelter ? "Armour fully mended and strapped tight." : "Straps tightened and plates hammered back into shape (up to 75%).",
                    new SpeechOptions { OnlyWhenFree = false, Logged = false });
                Kmm.Log("grimdark", $"acted field_patch_items {t.NameOf(cmd.Character)} shelter={inShelter} count={patched}");
                continue;
            }
            float cur;
            lock (_gate) cur = State.Wear.GetValueOrDefault(key);
            if (cur < 0.05f) continue;
            if (!inShelter && _patchUntil.TryGetValue(key, out double until) && world.GameHours < until)
            {
                dlg?.Say(world, cmd.Character, "Already patched what I could — need a town or outpost for proper repairs.", new SpeechOptions { OnlyWhenFree = false, Logged = false });
                continue;
            }
            float repair = inShelter ? 0.35f : 0.15f;
            float next = Math.Max(0f, cur - repair);
            lock (_gate)
            {
                if (next <= 0.001f)
                {
                    State.Wear.Remove(key);
                    GrimdarkCombatFeature.BattleWornEffect?.Remove(world, cmd.Character);
                }
                else
                {
                    State.Wear[key] = next;
                    if (next < 0.10f) GrimdarkCombatFeature.BattleWornEffect?.Remove(world, cmd.Character);
                }
                if (!inShelter)
                {
                    if (_patchUntil.Count > 128) _patchUntil.Clear();
                    _patchUntil[key] = world.GameHours + 4.0;
                }
                Volatile.Write(ref _wearCount, State.Wear.Count);
                RefreshPlayerWearLocked(world);
            }
            dlg?.Say(world, cmd.Character, inShelter ? "Armour properly mended and strapped tight." : "Straps tightened and plates hammered back into shape.",
                new SpeechOptions { OnlyWhenFree = false, Logged = false });
            Kmm.Log("grimdark", $"acted field_patch_armour {t.NameOf(cmd.Character)} shelter={inShelter} {cur:0.00}->{next:0.00}");
        }
    }

    void HandleSquadRepair(World world, RepairSquadArmourCommand cmd, PopulationSystem? pop, global::Meitou.Data.GameDatabase? db, DialogueSystem? dlg)
    {
        if (!KmmSettings.Instance.ItemArmourDurability || pop == null || db == null) return;
        var t = world.Characters;
        if (!t.TryResolveNext(cmd.Player, out int ps)) return;
        var pPos = t.Previous[ps].Position;
        int site = pop.Data.TownAt(pPos);
        bool hasNpc = t.TryResolveNext(cmd.Npc, out int ns);
        Vector3 nPos = hasNpc ? t.Previous[ns].Position : Vector3.Zero;
        int npcFac = hasNpc && t.Cold(ns) is { } nc ? nc.Faction : -1;
        if (site < 0 && hasNpc)
            site = pop.Data.TownAt(nPos);

        bool inOwnOutpost = false;
        bool inOwnPublicMajor = false;
        string ownOutpostTier = "";
        foreach (var pt in world.Buildings.Towns)
        {
            if (pt.Twin || !pop.Data.IsPlayerFaction(world, pt.Owner)) continue;
            float r2 = pt.Radius * pt.Radius;
            float dx = pt.Position.X - pPos.X, dz = pt.Position.Z - pPos.Z;
            bool inside = dx * dx + dz * dz <= r2;
            if (!inside && hasNpc)
            {
                float ndx = pt.Position.X - nPos.X, ndz = pt.Position.Z - nPos.Z;
                inside = ndx * ndx + ndz * ndz <= r2;
            }
            if (!inside) continue;
            inOwnOutpost = true;
            int bCount = 0;
            foreach (var b in world.Buildings.All)
                if (b.Town == pt.Number && b.Complete) bCount++;
            ownOutpostTier = bCount >= 15 ? "STRONGHOLD" : bCount >= 6 ? "HAMLET" : "CAMP";
            if (pt.Public && bCount >= 6) inOwnPublicMajor = true;
            break;
        }

        var pieces = new List<ItemInstance>();
        int missing = 0;
        for (int i = 0; i < t.HighWater; i++)
        {
            if (t.Cold(i) is not { IsPlayer: true, Medical.Dead: false, Inventory: { } inv }) continue;
            var pos = t.Previous[i].Position;
            if ((pos - pPos).LengthSquared() > 1600f * 1600f) continue;
            for (int j = 0; j < inv.Items.Count; j++)
            {
                var item = inv.Items[j];
                if (!ArmourDurability.IsEquippedArmour(item, db)) continue;
                int cond = ArmourDurability.Get(item);
                if (cond < 100) { pieces.Add(item); missing += 100 - cond; }
            }
        }
        if (pieces.Count == 0 || missing <= 0)
        {
            dlg?.Say(world, cmd.Npc, "Your squad's armour is already in pristine condition.", new SpeechOptions { OnlyWhenFree = false, Logged = false });
            return;
        }
        long cost = Math.Max(300, missing * 16L);
        int shopFac = site >= 0 ? pop.Data.FactionOfSite(site) : npcFac;
        if (shopFac < 0 && npcFac >= 0) shopFac = npcFac;
        string modTag = "neutral";
        string modDesc = "";
        if (inOwnPublicMajor)
        {
            cost = 0;
            modTag = $"outpost_{ownOutpostTier.ToLowerInvariant()}_free";
            modDesc = $", {ownOutpostTier} forge — free";
        }
        else if (inOwnOutpost)
        {
            cost = Math.Max(100, (long)Math.Round(cost * 0.5));
            modTag = $"outpost_{ownOutpostTier.ToLowerInvariant()}_-50%";
            modDesc = $", outpost {ownOutpostTier.ToLowerInvariant()} -50%";
        }
        else if (shopFac >= 0 && world.SystemOf<ReputationSystem>() is { } rep)
        {
            if (rep.IsTrustedHunter(shopFac))
            {
                cost = (long)Math.Round(cost * 0.75);
                modTag = "trusted_hunter_-25%";
                modDesc = ", Trusted Hunter -25%";
            }
            else if (rep.IsNotoriousOutlaw(shopFac))
            {
                cost = (long)Math.Round(cost * 1.25);
                modTag = "notorious_outlaw_+25%";
                modDesc = ", Notorious Outlaw +25%";
            }
        }
        if (cost > 0 && world.Player.Money < cost)
        {
            dlg?.Say(world, cmd.Npc, $"Full repair for {pieces.Count} pieces runs {cost:N0} cats{modDesc}. Come back when you've got the coin.", new SpeechOptions { OnlyWhenFree = false, Logged = true });
            return;
        }
        if (cost > 0) world.Player.Money -= cost;
        for (int i = 0; i < pieces.Count; i++) ArmourDurability.Set(pieces[i], 100);
        lock (_gate) RefreshPlayerWearLocked(world);
        string priceTxt = cost == 0 ? "free" : $"{cost:N0} cats";
        dlg?.Say(world, cmd.Npc, $"Every buckle, plate, and rivet brought back to pristine spec ({pieces.Count} pieces, {priceTxt}{modDesc}).", new SpeechOptions { OnlyWhenFree = false, Logged = true });
        Kmm.Log("grimdark", $"acted squad_armour_repair pieces={pieces.Count} missing={missing} cost={cost} standing={modTag} fac={shopFac}");
    }

    public void KnockoutChanged(World world, in KnockoutChange change)
    {
        if (!change.Unconscious || !KmmSettings.Instance.BattleDebriefs) return;
        var t = world.Characters;
        if (!t.TryResolveNext(change.Character, out int s) || t.Cold(s) is not { } c) return;
        lock (_battleGate)
        {
            if (!_battleActive) return;
            if (c.IsPlayer) _battleKosSuffered++;
            else if (_battleEnemyFac < 0 || c.Faction == _battleEnemyFac || _battleFacHits.ContainsKey(c.Faction)) _battleKosInflicted++;
        }
    }

    void FlushBattleSummary(World world)
    {
        GrimdarkCombatFeature.BattleReportRow? emit = null;
        int enemyFac = -1;
        lock (_battleGate)
        {
            if (!_battleActive || world.GameHours - _lastBattleHour < 0.35) return;
            _battleActive = false;
            float total = _battleDmgDealt + _battleDmgTaken;
            if (total < 120f) return;
            int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
            int bestHits = -1;
            foreach (var kv in _battleFacHits)
            {
                if (kv.Value > bestHits || (kv.Value == bestHits && kv.Key < enemyFac))
                {
                    bestHits = kv.Value;
                    enemyFac = kv.Key;
                }
            }
            if (enemyFac < 0) enemyFac = _battleEnemyFac;
            var pop = world.SystemOf<PopulationSystem>();
            string opp = "Hostiles";
            if (pop != null && enemyFac >= 0 && enemyFac < pop.Data.Factions.Count)
            {
                string? rawOpp = pop.Data.FactionRecord(enemyFac).Name;
                if (!string.IsNullOrWhiteSpace(rawOpp)) opp = rawOpp.Trim();
            }
            string region = _battleRegion;
            string loc;
            if (_battleLoc.Length > 0 && region.Length > 0 && !_battleLoc.Equals(region, StringComparison.OrdinalIgnoreCase))
                loc = $"{_battleLoc}, {region}";
            else if (_battleLoc.Length > 0)
                loc = _battleLoc;
            else if (region.Length > 0)
                loc = region;
            else
                loc = "the wastes";
            emit = new GrimdarkCombatFeature.BattleReportRow(day, loc, opp, (int)MathF.Round(_battleDmgDealt), (int)MathF.Round(_battleDmgTaken), _battleHitsLanded, _battleHitsTaken, _battleWearEvents, _battleKosInflicted, _battleKosSuffered, region);
            _recentBattles.Insert(0, emit);
            if (_recentBattles.Count > 5) _recentBattles.RemoveAt(_recentBattles.Count - 1);
            GrimdarkCombatFeature.PublishBattleReports(_recentBattles.ToArray());
        }
        if (emit != null && KmmSettings.Instance.BattleDebriefs)
        {
            string koTxt = (emit.KosInflicted > 0 || emit.KosSuffered > 0) ? $", KOs {emit.KosInflicted}/{emit.KosSuffered}" : "";
            string summary = $"Skirmish vs {emit.Opponent} ({emit.Location}): {emit.DmgDealt} dmg dealt / {emit.DmgTaken} taken ({emit.HitsLanded}/{emit.HitsTaken} hits, {emit.ArmourWearEvents} wear{koTxt})";
            KmmEvents.Publish(world, "battle_summary", enemyFac, -1, emit.DmgDealt - emit.DmgTaken, summary);
            Kmm.Log("grimdark", $"battle_summary: {summary}");
        }
    }

    public void Ready(World world, bool fromSave)
    {
        int shek = world.SystemOf<PopulationSystem>()?.Data.FactionIndex("1082-gamedata.base") ?? -1;
        Volatile.Write(ref _shekFaction, shek);
        _lastMetersPref = KmmSettings.Instance.ShowMedicalMeters;
        _patchUntil.Clear();
        _wearSeeded.Clear();
        GrimdarkCombatFeature.RecentPaDeflects.Clear();
        GrimdarkCombatFeature.LivePlayerMaxWear = 0f;
        GrimdarkCombatFeature.PublishPlayerWear(new());
        KmmNameTags.PublishWear(new());
        _scrapArmour.Clear();
        lock (_battleGate)
        {
            _battleActive = false;
            _battleEnemyFac = -1;
            _battleFacHits.Clear();
            _battleLoc = "";
            _battleRegion = "";
            _recentBattles.Clear();
            GrimdarkCombatFeature.PublishBattleReports(Array.Empty<GrimdarkCombatFeature.BattleReportRow>());
        }
        lock (_gate)
        {
            Volatile.Write(ref _wearCount, State.Wear.Count);
            RefreshPlayerWearLocked(world);
        }
    }

    public void Hash(ref StateHasher h)
    {
        lock (_gate)
        {
            h.Add(State.LastDay);
            h.Add(State.Wear.Count);
            foreach (var kv in State.Wear.OrderBy(x => x.Key))
            {
                h.Add(kv.Key);
                h.Add(kv.Value);
            }
        }
    }
}
