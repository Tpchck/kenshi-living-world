using System.Collections.Concurrent;
using System.Numerics;
using Meitou.Data.Gameplay;
using Meitou.Data.Gameplay.Ai;
using Meitou.Data.Gameplay.Bodies;
using Meitou.Data.World;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Ai;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Combat;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Locks;
using Meitou.Simulation.Population;
using Meitou.Simulation.Weather;

namespace Kmm.Meitou;

/// <summary>
/// P2: squads break by their faction's courage and fall back (docs/modules/meitou/survival.md).
/// Reads: squads and members of the world, FactionData.RunAwayRatioOfSquadSize (the engine loads it and never reads it).
/// Acts: AiMind.FleeRequest (the engine's FleeSystem runs the flight), StartContract (retreat package).
/// </summary>
sealed class SurvivalFeature : IKmmFeature
{
    public string Id => "survival";
    internal readonly record struct WeatherHazardSnap(WeatherAffecting Kind, float Strength, float Protection, bool ScorchingSun);
    internal readonly record struct ClimateReadinessSnap(int DustPct, int AcidPct, int BurnPct, int GasPct, WeatherAffecting ActiveKind, int ActiveProtPct, bool Exposed, bool HasFood, bool HasMeds, bool ScorchingSun);

    internal static StatusEffect? ExposureEffect;
    internal static StatusEffect? WellRestedEffect;
    internal static StatusEffect? BloodShockEffect;
    internal static StatusEffect? ExhaustedEffect;
    internal static ModMeter? ExposureMeter;
    internal static ModMeter? FatigueMeter;
    internal static volatile bool PlayerInHarshBiome;
    internal static volatile string LiveExposedWarning = "";
    static readonly Dictionary<CharacterId, float> EmptyFatigue = new();
    static volatile Dictionary<CharacterId, float> _liveFatigue = EmptyFatigue;
    static readonly Dictionary<CharacterId, WeatherHazardSnap> EmptyHazard = new();
    static volatile Dictionary<CharacterId, WeatherHazardSnap> _liveHazard = EmptyHazard;
    static readonly Dictionary<CharacterId, ClimateReadinessSnap> EmptyClimate = new();
    static volatile Dictionary<CharacterId, ClimateReadinessSnap> _liveClimate = EmptyClimate;
    internal static float FatigueOf(CharacterId id) => _liveFatigue.TryGetValue(id, out float v) ? v : 0f;
    internal static void PublishFatigue(Dictionary<CharacterId, float> map) => _liveFatigue = map.Count > 0 ? map : EmptyFatigue;
    internal static bool TryGetWeatherHazard(CharacterId id, out WeatherHazardSnap snap) => _liveHazard.TryGetValue(id, out snap);
    internal static bool TryGetClimate(CharacterId id, out ClimateReadinessSnap snap) => _liveClimate.TryGetValue(id, out snap);
    internal static void PublishWeather(Dictionary<CharacterId, WeatherHazardSnap> haz, Dictionary<CharacterId, ClimateReadinessSnap> clim, string warning)
    {
        _liveHazard = haz.Count > 0 ? haz : EmptyHazard;
        _liveClimate = clim.Count > 0 ? clim : EmptyClimate;
        LiveExposedWarning = warning;
    }

    public void Register(ModContext c)
    {
        ExposureEffect = c.AddStatusEffect(new StatusEffect("kmm.wasteland_exposure", "Wasteland Exposure")
        {
            Description = "Harsh ash, acid, and radiation in this edge biome accelerate hunger drain and armour corrosion.",
            Tone = StatusEffectTone.Bad,
            Tags = ["derived"],
        });
        WellRestedEffect = c.AddStatusEffect(new StatusEffect("kmm.well_rested", "Well-Rested")
        {
            Description = "Fresh from a proper bed — slower hunger drain on the road.",
            Tone = StatusEffectTone.Good,
            Tags = ["rest"],
        });
        BloodShockEffect = c.AddStatusEffect(new StatusEffect("kmm.blood_shock", "Shock & Blood Loss")
        {
            Description = "Catastrophic blood loss has left you reeling. Bandage wounds and rest to recover.",
            Tone = StatusEffectTone.Bad,
            Tags = ["illness"],
        });
        ExhaustedEffect = c.AddStatusEffect(new StatusEffect("kmm.exhausted", "Wasteland Exhaustion")
        {
            Description = "Long encumbered marches without proper rest have worn you down (-12% combat speed, +20% hunger drain). Rest in a bed or town.",
            Tone = StatusEffectTone.Bad,
            Tags = ["fatigue"],
        });
        ExposureMeter = c.AddMedicalMeter("Exposure");
        FatigueMeter = c.AddMedicalMeter("Fatigue");
        c.AddSystem("kmm.survival", ctx => new SurvivalSystem(ctx.Data), SystemAnchor.End);
    }

    sealed class Cfg
    {
        public int check_ticks = 90, min_size = 2;
        public double cooldown_hours = 6, retreat_hours = 12;
        public bool shelter = true;
        public string retreat_package = "RETREAT_AND_REFRESH";
        public bool harsh_hunger = true;
        public float combat_hunger_mult = 1.25f, wounded_hunger_mult = 1.12f, town_hunger_mult = 0.85f;
        public float harsh_biome_hunger_mult = 1.20f, supply_cut_hunger_mult = 1.35f;
    }

    /// <summary>Saved: broken squads, supply-cut starving factions, and per-character expedition fatigue (0..100).</summary>
    public sealed class State
    {
        public Dictionary<int, double> Until { get; set; } = new();
        public Dictionary<int, double> SupplyCutUntil { get; set; } = new();
        public Dictionary<ulong, float> Fatigue { get; set; } = new();
    }

    sealed class SurvivalSystem(PopulationData data) : KmmStateSystem<State>, ITickSystem, IModSaveData, IWorldReady, IStateHashed, INeedRateFilter, ICombatSpeedFilter, IHeldStateObserver, IHealthChangeObserver, ILimbObserver, IBedRestFilter, IChooserOwner, IGoalDesireFilter
    {
        static readonly string[] HarshBiomes = { "Ashlands", "Deadlands", "Venge", "Sonorous Dark", "The Crater" };
        static readonly string[] AridBiomes = { "Desert", "Dunes", "Border", "Skimsands", "Heng", "Venge", "Canyon", "Bonefields", "Shem", "Sinkuun", "Bast", "Ashlands", "Stobe", "Bight" };
        readonly Cfg _cfg = Kmm.Config<Cfg>("survival");
        readonly List<Squad> _squads = new();
        readonly ConcurrentDictionary<int, byte> _supplyCutCache = new();
        readonly ConcurrentDictionary<ulong, double> _wellRestedUntil = new();
        volatile HashSet<int>? _hiveFactions;
        long _fled, _sheltered, _evCursor;
        int _day = int.MinValue, _lastBiomeHour = int.MinValue;
        bool _firstFlee, _firstContract, _firstHeld, _firstHealth, _firstMoraleShock, _firstDustChip, _firstWellRested;
        int _firstHunger, _firstDesire, _firstBedRest, _firstFatigueSpeed, _firstWeatherSpeed, _firstWeatherHunger;
        volatile bool _playerInHarshBiome;
        bool _lastMetersPref = true;

        // ICombatSpeedFilter (parallel, pure read): severe expedition fatigue & exposed storms slow attacks and blocks
        public float Rate(World world, in CombatSpeedAsk ask)
        {
            if (ask.Rate <= 0f || ask.Kind is not (CombatSpeedKind.Attack or CombatSpeedKind.Block)) return ask.Rate;
            float mult = 1f;
            if (KmmSettings.Instance.ExpeditionFatigue && SurvivalFeature.FatigueOf(ask.Character) >= 75f)
            {
                mult *= 0.88f;
                if (Interlocked.Exchange(ref _firstFatigueSpeed, 1) == 0)
                    Kmm.Log("survival", "first wasteland exhaustion speed penalty ok (-12%)");
            }
            if (KmmSettings.Instance.HarshWeatherHazards && SurvivalFeature.TryGetWeatherHazard(ask.Character, out var wh))
            {
                float wMult = wh.Kind switch
                {
                    WeatherAffecting.DustStorm when wh.Protection < 0.75f => 0.92f,
                    WeatherAffecting.Rain when wh.Protection < 0.65f => 0.94f,
                    WeatherAffecting.Acid or WeatherAffecting.Burning or WeatherAffecting.Gas when wh.Protection < 0.85f => 0.94f,
                    _ => 1f,
                };
                if (wMult < 1f)
                {
                    mult *= wMult;
                    if (Interlocked.Exchange(ref _firstWeatherSpeed, 1) == 0)
                        Kmm.Log("survival", $"first weather combat speed penalty ok: {wh.Kind} prot={wh.Protection:0.00} mult={wMult:0.00}");
                }
            }
            if (mult == 1f) return ask.Rate;
            float next = ask.Rate * mult;
            return float.IsFinite(next) && next > 0f ? next : ask.Rate;
        }

        // IBedRestFilter (parallel, pure read): keep wounded player animals resting in harsh biomes until healed
        public bool Keeps(World world, in BedRestAsk ask)
        {
            if (!_playerInHarshBiome || ask.Keeps) return ask.Keeps;
            var t = world.Characters;
            if (!t.TryResolveNext(ask.Sleeper, out int s) || t.Cold(s) is not { IsPlayer: true, Medical: { } med }) return ask.Keeps;
            if (med.Blood < 85f)
            {
                if (Interlocked.Exchange(ref _firstBedRest, 1) == 0)
                    Kmm.Log("survival", "first IBedRestFilter ok: keeping wounded animal resting in harsh biome");
                return true;
            }
            return ask.Keeps;
        }

        // ILimbObserver (serial): losing a limb in combat sends morale shockwaves through non-fearless NPC squads
        public void LimbChanged(World world, in LimbChange change)
        {
            if (!change.Lost) return;
            var t = world.Characters;
            if (!t.TryResolveNext(change.Character, out int s) || t.Cold(s) is not { IsPlayer: false, SquadId: >= 0, Faction: >= 0 } cold) return;
            if (cold.Faction >= data.Factions.Count) return;
            if (data.FactionRecord(cold.Faction).RunAwayRatioOfSquadSize <= 0f) return;
            if (world.Squads.Find(cold.SquadId) is not { Dead: false, Wild: false, TownOwn: false } sq) return;
            int panicked = 0;
            foreach (var m in sq.Members)
            {
                if (!t.TryResolveNext(m, out int ms) || t.Cold(ms) is not { Ai: { } ai } mc || mc.Medical is { Incapacitated: true } || mc.Fleeing) continue;
                if (mc.InCombat) { ai.FleeRequest = FleeAsk.Enemies; panicked++; }
            }
            if (panicked > 0 && !_firstMoraleShock)
            {
                _firstMoraleShock = true;
                Kmm.Log("survival", $"first morale shock on limb loss ok: squad={sq.Id} runners={panicked}");
            }
        }

        public void HealthChanged(World world, in HealthChange change)
        {
            if (change.Value != HealthValue.Blood) return;
            var t = world.Characters;
            if (!t.TryResolveNext(change.Character, out int s) || t.Cold(s) is not { IsPlayer: true }) return;
            if (!_firstHealth) { _firstHealth = true; Kmm.Log("survival", $"first IHealthChangeObserver ok: blood {change.Before:0.0}->{change.After:0.0}"); }
            if (change.After < 25f && change.Before >= 25f)
            {
                SurvivalFeature.BloodShockEffect?.Apply(world, change.Character, 6.0f);
                KmmEvents.Publish(world, "near_death", -1, -1, change.After, t.NameOf(change.Character));
            }
            else if (change.After >= 50f && change.Before < 50f)
            {
                SurvivalFeature.BloodShockEffect?.Remove(world, change.Character);
            }
        }

        public void Register(ChooserRegistry chooser) => chooser.DesireFilter(this);

        // IGoalDesireFilter (parallel, pure read): wounded/bleeding fighters & squad medics strongly prioritize first-aid, splinting, and leg repair
        public float Desire(World world, in GoalDesireAsk ask)
        {
            if (ask.Kind != GoalDesireKind.Goal || ask.Desire <= 0f) return ask.Desire;
            if (ask.Type is not (TaskType.JobMedic or TaskType.JobRepairRobot or TaskType.SplintJob or TaskType.HealMyLegs))
                return ask.Desire;
            var t = world.Characters;
            if (!t.TryResolveNext(ask.Character, out int s) || t.Cold(s) is not { } c || c.Fighter?.IsAnimal == true)
                return ask.Desire;
            float mult = 1f;
            if (c.Medical is { Bleeding: > 0.15f }) mult = 1.35f;
            else if (c.IsPlayer) mult = 1.20f; // Close-Ranks cohesion: player medics stay focused on patching squadmates
            if (mult == 1f) return ask.Desire;
            float next = ask.Desire * mult;
            if (!float.IsFinite(next)) return ask.Desire;
            if (Interlocked.Exchange(ref _firstDesire, 1) == 0)
                Kmm.Log("survival", $"first IGoalDesireFilter ok: type={ask.Type} {ask.Desire:0.00}->{next:0.00}");
            return next;
        }

        public void HeldStateChanged(World world, in HeldStateChange change)
        {
            var t = world.Characters;
            if (!t.TryResolveNext(change.Character, out int s) || t.Cold(s) is not { } c) return;
            if (!_firstHeld) { _firstHeld = true; Kmm.Log("survival", $"first IHeldStateObserver ok: {change.Before}->{change.After} cause={change.Cause}"); }

            if (c.IsPlayer)
            {
                if (change.Before == HeldState.Bed && change.After == HeldState.None && c.Medical is { Dead: false, Incapacitated: false })
                {
                    ulong key = c.LastingId.Value != 0 ? c.LastingId.Value : (ulong)c.SpawnedTick * 1000003UL + (ulong)s;
                    _wellRestedUntil[key] = world.GameHours + 12.0;
                    SurvivalFeature.WellRestedEffect?.Apply(world, change.Character, 12.0f);
                    if (!_firstWellRested)
                    {
                        _firstWellRested = true;
                        Kmm.Log("survival", $"first Well-Rested granted ok: {t.NameOf(change.Character)} (12h, -10% hunger drain)");
                    }
                }
                else if (change.After == HeldState.Imprisoned && change.Before != HeldState.Imprisoned)
                {
                    KmmEvents.Publish(world, "player_imprisoned", -1, -1, 0, t.NameOf(change.Character));
                }
                else if (change.Before == HeldState.Imprisoned && change.After == HeldState.None && change.Cause is HeldCause.GotOut or HeldCause.Released or HeldCause.Lifted)
                {
                    KmmEvents.Publish(world, "player_escaped", -1, -1, 0, t.NameOf(change.Character));
                }
            }
            else if (change.Before == HeldState.Imprisoned && change.After == HeldState.None && change.Cause is HeldCause.Released or HeldCause.Bought && !change.By.IsNone)
            {
                if (t.TryResolveNext(change.By, out int bs) && t.Cold(bs)?.IsPlayer == true)
                    KmmEvents.Publish(world, "prisoner_freed", c.Faction, -1, change.Cause == HeldCause.Bought ? 1 : 0, t.NameOf(change.Character));
            }
        }

        public void Ready(World world, bool fromSave)
        {
            _evCursor = 0;
            _day = int.MinValue;
            _fled = _sheltered = 0;
            double day = world.GameHours / 24.0;
            _supplyCutCache.Clear();
            _wellRestedUntil.Clear();
            _playerInHarshBiome = false;
            SurvivalFeature.PlayerInHarshBiome = false;
            _lastBiomeHour = int.MinValue;
            _lastMetersPref = KmmSettings.Instance.ShowMedicalMeters;
            SurvivalFeature.PublishWeather(new(), new(), "");
            SyncExposureMeters(world, false);
            SyncFatigue(world, step: false);
            StepWeatherHazards(world);
            var hives = new HashSet<int>();
            int western = data.FactionIndex("513-gamedata.base");
            if (western >= 0) hives.Add(western);
            int southern = data.FactionIndex("56777-Dialogue.mod");
            if (southern >= 0) hives.Add(southern);
            _hiveFactions = hives;
            foreach (var kv in State.SupplyCutUntil) if (kv.Value > day) _supplyCutCache[kv.Key] = 1;
        }

        bool InPlayerOutpost(World world, Vector3 pos)
        {
            foreach (var pt in world.Buildings.Towns)
            {
                if (pt.Twin || !data.IsPlayerFaction(world, pt.Owner)) continue;
                float dx = pt.Position.X - pos.X, dz = pt.Position.Z - pos.Z;
                if (dx * dx + dz * dz <= pt.Radius * pt.Radius) return true;
            }
            return false;
        }

        // INeedRateFilter (parallel, pure read): combat, bleeding, harsh edge biomes & cut supply lines burn rations faster; towns & player outposts slow drain
        public float Rate(World world, in NeedRateAsk ask)
        {
            if (!_cfg.harsh_hunger || ask.Kind != NeedKind.Hunger || ask.Rate <= 0f) return ask.Rate;
            var t = world.Characters;
            if (!t.TryResolveNext(ask.Character, out int s) || t.Cold(s) is not { } c) return ask.Rate;
            float mult = 1f;
            if (c.InCombat) mult = _cfg.combat_hunger_mult;
            else if (c.Medical is { Bleeding: > 0.05f }) mult = _cfg.wounded_hunger_mult;
            else if (c.IsPlayer ? (data.TownAt(t.Previous[s].Position) >= 0 || InPlayerOutpost(world, t.Previous[s].Position)) : (c.SquadId >= 0 && world.Squads.Find(c.SquadId) is { Town: >= 0 })) mult = _cfg.town_hunger_mult;
            else if (c.IsPlayer && _playerInHarshBiome) mult = _cfg.harsh_biome_hunger_mult;

            if (c.IsPlayer && !_wellRestedUntil.IsEmpty)
            {
                ulong key = c.LastingId.Value != 0 ? c.LastingId.Value : (ulong)c.SpawnedTick * 1000003UL + (ulong)s;
                if (_wellRestedUntil.TryGetValue(key, out double until) && until > world.GameHours)
                    mult *= 0.90f;
            }
            if (c.IsPlayer && KmmSettings.Instance.ExpeditionFatigue && SurvivalFeature.FatigueOf(ask.Character) >= 75f)
                mult *= 1.20f;
            if (KmmSettings.Instance.HarshWeatherHazards && SurvivalFeature.TryGetWeatherHazard(ask.Character, out var wh))
            {
                float wm = wh.Kind is WeatherAffecting.DustStorm or WeatherAffecting.Acid or WeatherAffecting.Burning or WeatherAffecting.Gas ? 1.25f
                    : (wh.Kind == WeatherAffecting.Rain || wh.ScorchingSun) ? 1.15f : 1f;
                if (wm > 1f)
                {
                    mult *= wm;
                    if (Interlocked.Exchange(ref _firstWeatherHunger, 1) == 0)
                        Kmm.Log("survival", $"first weather hunger multiplier ok: {wh.Kind} sun={wh.ScorchingSun} mult={wm:0.00}");
                }
            }

            if (!c.IsPlayer && c.Faction >= 0 && _supplyCutCache.ContainsKey(c.Faction))
            {
                // Hivers are adapted to wasteland scarcity and suffer milder supply-line starvation than Imperial/Holy armies
                bool hive = _hiveFactions is { } hives && hives.Contains(c.Faction);
                mult *= hive ? 1.15f : _cfg.supply_cut_hunger_mult;
            }

            if (mult == 1f) return ask.Rate;
            float next = ask.Rate * mult;
            if (!float.IsFinite(next) || next < 0f) return ask.Rate;
            if (Interlocked.Exchange(ref _firstHunger, 1) == 0)
                Kmm.Log("survival", $"first INeedRateFilter ok: mult={mult:0.00} rate={ask.Rate:0.00}->{next:0.00}");
            return next;
        }

        static void SyncExposureMeters(World world, bool harsh)
        {
            var meter = SurvivalFeature.ExposureMeter;
            if (meter == null) return;
            bool show = harsh && KmmSettings.Instance.ShowMedicalMeters;
            var t = world.Characters;
            for (int i = 0; i < t.HighWater; i++)
            {
                if (t.Cold(i) is not { IsPlayer: true, Medical.Dead: false } c) continue;
                if (show)
                {
                    meter.Set(c, new MeterReading(0f, "HARSH")
                    {
                        Red = 1f,
                        Arrows = "<<",
                        Tooltip = "Harsh wasteland biome: +20% hunger drain, +25% armour wear. Seek shelter in a town or outpost.",
                    });
                }
                else
                {
                    meter.Clear(c);
                }
            }
        }

        public void SlowWorld(World world)
        {
            bool metersPref = KmmSettings.Instance.ShowMedicalMeters;
            if (metersPref != _lastMetersPref)
            {
                _lastMetersPref = metersPref;
                SyncExposureMeters(world, _playerInHarshBiome);
            }
            double day = world.GameHours / 24.0;
            foreach (var e in KmmEvents.Read(world, ref _evCursor))
            {
                if (e.Kind == "supply_cut" && e.A >= 0)
                {
                    State.SupplyCutUntil[(int)e.A] = day + 4.0;
                    _supplyCutCache[(int)e.A] = 1;
                    Kmm.Log("survival", $"acted supply_cut attrition on faction {e.A} until day {day + 4.0:0.0}");
                }
            }
            int hour = (int)Math.Floor(world.GameHours);
            if (hour != _lastBiomeHour)
            {
                _lastBiomeHour = hour;
                bool harsh = false;
                var t = world.Characters;
                foreach (var sq in world.Squads.All)
                {
                    if (sq.Dead || !data.IsPlayerFaction(world, sq.Faction) || sq.Leader.IsNone) continue;
                    if (t.TryResolveNext(sq.Leader, out int slot))
                    {
                        var p = t.Previous[slot].Position;
                        if (data.TownAt(p) < 0 && !InPlayerOutpost(world, p) && data.BiomeGroupAt(new Vector2(p.X, p.Z)) is { } bid && data.Db.Find(bid)?.Name is { } bname)
                            foreach (var hb in HarshBiomes)
                                if (bname.Contains(hb, StringComparison.OrdinalIgnoreCase)) { harsh = true; break; }
                    }
                    if (harsh) break;
                }
                _playerInHarshBiome = harsh;
                SurvivalFeature.PlayerInHarshBiome = harsh;
                SyncExposureMeters(world, harsh);
                if (SurvivalFeature.ExposureEffect is { } expEff)
                {
                    for (int i = 0; i < t.HighWater; i++)
                    {
                        if (t.Cold(i) is not { IsPlayer: true, Medical.Dead: false }) continue;
                        var cid = t.IdOf(i);
                        if (harsh) expEff.Apply(world, cid, 2.0f);
                        else expEff.Remove(world, cid);
                    }
                }
                SyncFatigue(world, step: true);
                foreach (var k in State.SupplyCutUntil.Where(kv => kv.Value <= day).Select(kv => kv.Key).ToList())
                {
                    State.SupplyCutUntil.Remove(k);
                    _supplyCutCache.TryRemove(k, out _);
                }
            }
            if (world.Tick % 60 == 0) StepWeatherHazards(world);
            if (world.Tick % Math.Max(_cfg.check_ticks, 1) == 0) Judge(world);
            int d = (int)Math.Floor(day);
            if (d != _day)
            {
                if (_day != int.MinValue) Kmm.Log("survival", $"day {_day}: fled={_fled} sheltered={_sheltered} harsh_biome={_playerInHarshBiome} starving_factions={_supplyCutCache.Count}");
                _day = d; _fled = _sheltered = 0;
            }
        }

        void Judge(World world)
        {
            var t = world.Characters;
            double now = world.GameHours;
            _squads.Clear();
            _squads.AddRange(world.Squads.All);
            _squads.Sort((a, b) => a.Id.CompareTo(b.Id));
            foreach (var sq in _squads)
            {
                if (sq.Dead || sq.Wild || sq.TownOwn || sq.Faction < 0) continue;
                if (State.Until.TryGetValue(sq.Id, out double until) && now < until) continue;
                float ratio = data.FactionRecord(sq.Faction).RunAwayRatioOfSquadSize;
                if (ratio <= 0) continue;   // no ratio: this faction holds to the end
                // Holy Nation fanatic discipline: Paladins & Inquisitors hold the line much longer before breaking
                if (data.FactionId(sq.Faction) == "1083-gamedata.base") ratio *= 0.55f;
                int size = Math.Max(Math.Max(sq.Ai?.Size ?? 0, sq.SpawnSize), sq.Members.Count), standing = 0;
                bool fighting = false, player = false;
                foreach (var m in sq.Members)
                {
                    if (!t.TryResolveNext(m, out int s) || t.Cold(s) is not { } c) continue;
                    if (c.IsPlayer) { player = true; break; }
                    if (c.Medical is { Incapacitated: true }) continue;
                    standing++;
                    if (c.InCombat) fighting = true;
                }
                if (player || !fighting || size < _cfg.min_size || standing == 0 || standing >= size) continue;
                if ((double)standing / size >= ratio) continue;

                int ran = 0;
                foreach (var m in sq.Members)
                {
                    if (!t.TryResolveNext(m, out int s) || t.Cold(s) is not { Ai: { } ai } c || c.Medical is { Incapacitated: true } || c.Fleeing) continue;
                    ai.FleeRequest = FleeAsk.Enemies;
                    ran++;
                }
                if (ran == 0) continue;
                State.Until[sq.Id] = now + _cfg.cooldown_hours;
                _fled++;
                if (!_firstFlee) { _firstFlee = true; Kmm.Log("survival", "first AiMind.FleeRequest ok"); }
                Kmm.Log("survival", $"acted FleeRequest squad {sq.Id} faction {sq.Faction} standing {standing}/{size} ratio {ratio:0.00} runners {ran}");
                Shelter(world, sq);
            }
            if (State.Until.Count > 256) foreach (var k in State.Until.Where(p => p.Value < now).Select(p => p.Key).ToList()) State.Until.Remove(k);
        }

        public void Hash(ref StateHasher h)
        {
            h.Add(State.Until.Count);
            foreach (var kv in State.Until.OrderBy(k => k.Key)) { h.Add(kv.Key); h.Add(kv.Value); }
            h.Add(State.SupplyCutUntil.Count);
            foreach (var kv in State.SupplyCutUntil.OrderBy(k => k.Key)) { h.Add(kv.Key); h.Add(kv.Value); }
            h.Add(State.Fatigue.Count);
            foreach (var kv in State.Fatigue.OrderBy(k => k.Key)) { h.Add(kv.Key); h.Add(kv.Value); }
        }

        void SyncFatigue(World world, bool step)
        {
            var meter = SurvivalFeature.FatigueMeter;
            bool enabled = KmmSettings.Instance.ExpeditionFatigue;
            bool showMeter = KmmSettings.Instance.ShowMedicalMeters;
            var t = world.Characters;
            var live = new Dictionary<CharacterId, float>();
            double now = world.GameHours;
            for (int i = 0; i < t.HighWater; i++)
            {
                if (t.Cold(i) is not { IsPlayer: true, Medical.Dead: false } c) continue;
                var cid = t.IdOf(i);
                if (!enabled)
                {
                    meter?.Clear(c);
                    SurvivalFeature.ExhaustedEffect?.Remove(world, cid);
                    continue;
                }
                ulong key = c.LastingId.Value != 0 ? c.LastingId.Value : (ulong)c.SpawnedTick * 1000003UL + (ulong)i;
                float fat = State.Fatigue.GetValueOrDefault(key);
                if (!float.IsFinite(fat)) fat = 0f;
                if (step)
                {
                    var pos = t.Previous[i].Position;
                    bool inBed = c.InSomething == HeldState.Bed;
                    bool inShelter = data.TownAt(pos) >= 0 || InPlayerOutpost(world, pos);
                    bool wellRested = _wellRestedUntil.TryGetValue(key, out double wr) && wr > now;
                    float delta;
                    if (inBed) delta = -30f;
                    else if (inShelter) delta = -18f;
                    else if (wellRested) delta = -4f;
                    else
                    {
                        float load = c.Inventory?.ContentWeight(skipDeath: true) ?? 0f;
                        float str = c.Stats is { } st ? st[global::Meitou.Data.Gameplay.Bodies.StatsEnumerated.Strength] : 10f;
                        float cap = Math.Max(20f, str * 1.5f + 20f);
                        bool heavy = load / cap > 0.55f;
                        delta = 0f;
                        if (heavy) delta += 6f;
                        if (_playerInHarshBiome) delta += 5f;
                        if (KmmSettings.Instance.HarshWeatherHazards && SurvivalFeature.TryGetWeatherHazard(cid, out var wh))
                        {
                            if (wh.Kind != WeatherAffecting.None) delta += 7f;
                            else if (wh.ScorchingSun) delta += 3f;
                        }
                        if (c.InCombat) delta += 4f;
                        if (delta == 0f) delta = -6f; // light pacing recovers slowly
                    }
                    fat = Math.Clamp(fat + delta, 0f, 100f);
                    if (fat <= 0.5f) State.Fatigue.Remove(key);
                    else State.Fatigue[key] = fat;
                }
                if (fat >= 25f) live[cid] = fat;
                if (fat >= 75f) SurvivalFeature.ExhaustedEffect?.Apply(world, cid, 2.0f);
                else SurvivalFeature.ExhaustedEffect?.Remove(world, cid);
                if (meter != null)
                {
                    if (showMeter && fat >= 25f)
                    {
                        bool exh = fat >= 75f;
                        float energy = Math.Clamp(1f - fat / 100f, 0f, 1f);
                        meter.Set(c, new MeterReading(energy, $"{fat:0}%")
                        {
                            Yellow = !exh ? 1f : 0f,
                            Red = exh ? 1f : 0f,
                            Arrows = exh ? "<<" : "",
                            Tooltip = exh
                                ? "Wasteland Exhaustion: -12% combat speed, +20% hunger drain. Rest in a bed or town."
                                : "Expedition fatigue from encumbered marches or harsh biomes. Recover in a bed or shelter.",
                        });
                    }
                    else meter.Clear(c);
                }
            }
            if (State.Fatigue.Count > 128)
            {
                var drop = State.Fatigue.OrderBy(kv => kv.Value).Take(32).Select(kv => kv.Key).ToList();
                foreach (var k in drop) State.Fatigue.Remove(k);
            }
            SurvivalFeature.PublishFatigue(live);
        }

        static string WeatherKindLabel(WeatherAffecting kind) => kind switch
        {
            WeatherAffecting.DustStorm => "DUST STORM",
            WeatherAffecting.Acid => "ACID RAIN",
            WeatherAffecting.Burning => "BURNING SKY",
            WeatherAffecting.Gas => "POISON GAS",
            WeatherAffecting.Rain => "HEAVY RAIN",
            _ => "STORM",
        };

        bool IsAridBiome(Vector3 pos)
        {
            if (data.BiomeGroupAt(new Vector2(pos.X, pos.Z)) is not { } bid || data.Db.Find(bid)?.Name is not { } bn)
                return false;
            foreach (var ab in AridBiomes)
                if (bn.Contains(ab, StringComparison.OrdinalIgnoreCase)) return true;
            return false;
        }

        void StepWeatherHazards(World world)
        {
            if (!KmmSettings.Instance.HarshWeatherHazards)
            {
                SurvivalFeature.PublishWeather(new(), new(), "");
                return;
            }
            var t = world.Characters;
            int hh = (int)Math.Floor(world.GameHours) % 24;
            bool midday = hh >= 10 && hh <= 16;
            bool showMeter = KmmSettings.Instance.ShowMedicalMeters;
            var haz = new Dictionary<CharacterId, SurvivalFeature.WeatherHazardSnap>();
            var clim = new Dictionary<CharacterId, SurvivalFeature.ClimateReadinessSnap>();
            string warning = "";
            var meter = SurvivalFeature.ExposureMeter;

            for (int i = 0; i < t.HighWater; i++)
            {
                if (t.Cold(i) is not { Medical: { Dead: false } med } c) continue;
                if (SquadRegistry.IsAnimal(c) || c.Race?.IsRobot == true) continue;
                var cid = t.IdOf(i);
                bool inside = world.Sight.Inside(i);
                var kind = c.Weather;
                float str = float.IsFinite(c.WeatherStrength) ? Math.Clamp(c.WeatherStrength, 0f, 1f) : 0f;

                float pDust = WeatherSystem.Protection(c, WeatherAffecting.DustStorm);
                float pAcid = WeatherSystem.Protection(c, WeatherAffecting.Acid);
                float pBurn = WeatherSystem.Protection(c, WeatherAffecting.Burning);
                float pGas = WeatherSystem.Protection(c, WeatherAffecting.Gas);
                float pRain = MathF.Max(WeatherSystem.Protection(c, WeatherAffecting.Rain), pAcid);

                bool activeStorm = !inside && kind != WeatherAffecting.None && str > 0.15f && c.Race?.ImmuneTo(kind) != true;
                float activeProt = kind == WeatherAffecting.Rain ? pRain : (activeStorm ? WeatherSystem.Protection(c, kind) : 0f);
                if (!float.IsFinite(activeProt)) activeProt = 0f;
                bool exposed = activeStorm && (kind == WeatherAffecting.Rain ? activeProt < 0.65f : activeProt < 0.85f);

                if (activeStorm && kind == WeatherAffecting.DustStorm && activeProt < 0.85f)
                {
                    float exposure = str * (1f - Math.Clamp(activeProt, 0f, 1f));
                    float chip = exposure * (c.IsPlayer ? 0.42f : 0.28f);
                    float fleshFloor = c.IsPlayer ? 18f : 35f;
                    float stunCap = c.IsPlayer ? 55f : 30f;
                    bool chipped = false;
                    foreach (var p in med.Parts)
                    {
                        if (p.Template.Type is not (BodyPartType.Head or BodyPartType.Torso)) continue;
                        if (p.Template.LimbSlot >= 0 && p.Limb != LimbState.Original) continue;
                        if (p.Flesh > fleshFloor && p.Stun < stunCap)
                        {
                            p.Flesh -= chip * 0.25f;
                            p.Stun += chip * 0.75f;
                            chipped = true;
                        }
                    }
                    if (chipped && !_firstDustChip)
                    {
                        _firstDustChip = true;
                        Kmm.Log("survival", $"first harsh duststorm attrition ok: {t.NameOf(cid)} player={c.IsPlayer} prot={activeProt:0.00} chip={chip:0.00}");
                    }
                }

                bool sun = false;
                if (c.IsPlayer && !inside && !activeStorm && midday && pDust < 0.40f && pBurn < 0.40f)
                {
                    var pos = t.Previous[i].Position;
                    if (data.TownAt(pos) < 0 && !InPlayerOutpost(world, pos) && IsAridBiome(pos))
                        sun = true;
                }

                if (exposed || sun)
                    haz[cid] = new SurvivalFeature.WeatherHazardSnap(exposed ? kind : WeatherAffecting.None, str, activeProt, sun);

                if (c.IsPlayer)
                {
                    bool hasFood = false, hasMeds = false;
                    if (c.Inventory is { } inv)
                    {
                        foreach (var it in inv.Items)
                        {
                            if (!hasFood && (it.ItemFunction is 3 or 15) && it.Charges > 0.1f) hasFood = true;
                            if (!hasMeds && (it.ItemFunction == 1 || it.Name.Contains("First Aid", StringComparison.OrdinalIgnoreCase) || it.Name.Contains("Bandage", StringComparison.OrdinalIgnoreCase)) && it.Charges > 0.1f) hasMeds = true;
                            if (hasFood && hasMeds) break;
                        }
                    }
                    int dustPct = (int)Math.Clamp(MathF.Round(pDust * 100f), 0f, 100f);
                    int acidPct = (int)Math.Clamp(MathF.Round(pAcid * 100f), 0f, 100f);
                    int burnPct = (int)Math.Clamp(MathF.Round(pBurn * 100f), 0f, 100f);
                    int gasPct = (int)Math.Clamp(MathF.Round(pGas * 100f), 0f, 100f);
                    int actPct = (int)Math.Clamp(MathF.Round(activeProt * 100f), 0f, 100f);
                    clim[cid] = new SurvivalFeature.ClimateReadinessSnap(dustPct, acidPct, burnPct, gasPct, activeStorm ? kind : WeatherAffecting.None, actPct, exposed, hasFood, hasMeds, sun);

                    if (exposed && string.IsNullOrEmpty(warning))
                        warning = $"{WeatherKindLabel(kind)} ({actPct}% prot) — equip regional gear or take shelter!";
                    else if (sun && string.IsNullOrEmpty(warning))
                        warning = "SCORCHING SUN — low dust/heat gear (+15% hunger, +fatigue).";

                    if (meter != null)
                    {
                        if (showMeter && exposed)
                        {
                            meter.Set(c, new MeterReading(Math.Clamp(activeProt, 0f, 1f), $"{actPct}%")
                            {
                                Red = 1f,
                                Arrows = "<<",
                                Tooltip = $"{WeatherKindLabel(kind)} exposure: {actPct}% protection. Equip goggles/wraps/dustcoat/mask or find shelter.",
                            });
                        }
                        else if (showMeter && _playerInHarshBiome)
                        {
                            meter.Set(c, new MeterReading(0f, "HARSH")
                            {
                                Red = 1f,
                                Arrows = "<<",
                                Tooltip = "Harsh wasteland biome: +20% hunger drain, +25% armour wear. Seek shelter in a town or outpost.",
                            });
                        }
                        else
                        {
                            meter.Clear(c);
                        }
                    }
                }
            }

            SurvivalFeature.PublishWeather(haz, clim, warning);
        }

        void Shelter(World world, Squad sq)
        {
            if (!_cfg.shelter) return;
            // a campaign squad keeps its campaign's own retreat phase; a squad on a contract keeps its contract
            if (sq.PlatoonId >= 0 && world.Platoons.Find(sq.PlatoonId)?.Campaign is not null) return;
            if (sq.Ai?.Contract is not null) return;
            try
            {
                world.Defer(new StartContract(sq.Id, _cfg.retreat_package, (float)_cfg.retreat_hours) { Tick = world.Tick + 1 });
                _sheltered++;
                if (!_firstContract) { _firstContract = true; Kmm.Log("survival", "first StartContract(retreat) deferred ok"); }
                Kmm.Log("survival", $"acted StartContract squad {sq.Id} {_cfg.retreat_package} {_cfg.retreat_hours:0}h");
            }
            catch (Exception e) { Kmm.Log("survival", "first StartContract(retreat) failed: " + e.Message); _cfg.shelter = false; }
        }
    }
}
