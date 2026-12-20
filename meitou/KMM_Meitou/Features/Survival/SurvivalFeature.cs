using System.Collections.Concurrent;
using System.Numerics;
using Meitou.Data.Gameplay;
using Meitou.Data.Gameplay.Ai;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Ai;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Locks;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// P2: squads break by their faction's courage and fall back (docs/modules/meitou/survival.md).
/// Reads: squads and members of the world, FactionData.RunAwayRatioOfSquadSize (the engine loads it and never reads it).
/// Acts: AiMind.FleeRequest (the engine's FleeSystem runs the flight), StartContract (retreat package).
/// </summary>
sealed class SurvivalFeature : IKmmFeature
{
    public string Id => "survival";
    internal static StatusEffect? ExposureEffect;
    internal static StatusEffect? WellRestedEffect;
    internal static StatusEffect? BloodShockEffect;
    internal static volatile bool PlayerInHarshBiome;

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

    /// <summary>Saved: the squads that broke and the game hour until which they are not judged again, plus supply-cut starving factions.</summary>
    public sealed class State
    {
        public Dictionary<int, double> Until { get; set; } = new();
        public Dictionary<int, double> SupplyCutUntil { get; set; } = new();
    }

    sealed class SurvivalSystem(PopulationData data) : KmmStateSystem<State>, ITickSystem, IModSaveData, IWorldReady, IStateHashed, INeedRateFilter, IHeldStateObserver, IHealthChangeObserver, IChooserOwner, IGoalDesireFilter
    {
        static readonly string[] HarshBiomes = { "Ashlands", "Deadlands", "Venge", "Sonorous Dark", "The Crater" };
        readonly Cfg _cfg = Kmm.Config<Cfg>("survival");
        readonly List<Squad> _squads = new();
        readonly ConcurrentDictionary<int, byte> _supplyCutCache = new();
        readonly ConcurrentDictionary<ulong, double> _wellRestedUntil = new();
        long _fled, _sheltered, _evCursor;
        int _day = int.MinValue, _lastBiomeHour = int.MinValue;
        bool _firstFlee, _firstContract, _firstHeld, _firstHealth;
        int _firstHunger, _firstDesire;
        volatile bool _playerInHarshBiome;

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
                if (change.Before == HeldState.Bed && change.After == HeldState.None)
                {
                    ulong key = c.LastingId.Value != 0 ? c.LastingId.Value : (ulong)c.SpawnedTick * 1000003UL + (ulong)s;
                    _wellRestedUntil[key] = world.GameHours + 12.0;
                    SurvivalFeature.WellRestedEffect?.Apply(world, change.Character, 12.0f);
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
            double day = world.GameHours / 24.0;
            _supplyCutCache.Clear();
            _wellRestedUntil.Clear();
            _playerInHarshBiome = false;
            SurvivalFeature.PlayerInHarshBiome = false;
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

            if (!c.IsPlayer && c.Faction >= 0 && _supplyCutCache.ContainsKey(c.Faction))
            {
                // Hivers are adapted to wasteland scarcity and suffer milder supply-line starvation than Imperial/Holy armies
                string fid = data.FactionId(c.Faction);
                bool hive = fid is "513-gamedata.base" or "56777-Dialogue.mod";
                mult *= hive ? 1.15f : _cfg.supply_cut_hunger_mult;
            }

            if (mult == 1f) return ask.Rate;
            float next = ask.Rate * mult;
            if (!float.IsFinite(next) || next < 0f) return ask.Rate;
            if (Interlocked.Exchange(ref _firstHunger, 1) == 0)
                Kmm.Log("survival", $"first INeedRateFilter ok: mult={mult:0.00} rate={ask.Rate:0.00}->{next:0.00}");
            return next;
        }

        public void SlowWorld(World world)
        {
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
                foreach (var k in State.SupplyCutUntil.Where(kv => kv.Value <= day).Select(kv => kv.Key).ToList())
                {
                    State.SupplyCutUntil.Remove(k);
                    _supplyCutCache.TryRemove(k, out _);
                }
            }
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
