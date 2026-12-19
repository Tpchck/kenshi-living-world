using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Ai;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Factions;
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
    public void Register(ModContext c) => c.AddSystem("kmm.survival", ctx => new SurvivalSystem(ctx.Data), SystemAnchor.End);

    sealed class Cfg
    {
        public int check_ticks = 90, min_size = 2;
        public double cooldown_hours = 6, retreat_hours = 12;
        public bool shelter = true;
        public string retreat_package = "RETREAT_AND_REFRESH";
        public bool harsh_hunger = true;
        public float combat_hunger_mult = 1.25f, wounded_hunger_mult = 1.12f, town_hunger_mult = 0.85f;
    }

    /// <summary>Saved: the squads that broke and the game hour until which they are not judged again.</summary>
    public sealed class State { public Dictionary<int, double> Until { get; set; } = new(); }

    sealed class SurvivalSystem(PopulationData data) : KmmStateSystem<State>, ITickSystem, IModSaveData, INeedRateFilter
    {
        readonly Cfg _cfg = Kmm.Config<Cfg>("survival");
        readonly List<Squad> _squads = new();
        long _fled, _sheltered;
        int _day = int.MinValue;
        bool _firstFlee, _firstContract;
        int _firstHunger;

        // INeedRateFilter (parallel, pure read): combat & bleeding burn rations faster; resting inside a town slows drain
        public float Rate(World world, in NeedRateAsk ask)
        {
            if (!_cfg.harsh_hunger || ask.Kind != NeedKind.Hunger || ask.Rate <= 0f) return ask.Rate;
            var t = world.Characters;
            if (!t.TryResolveNext(ask.Character, out int s) || t.Cold(s) is not { } c) return ask.Rate;
            float mult = 1f;
            if (c.InCombat) mult = _cfg.combat_hunger_mult;
            else if (c.Medical is { Bleeding: > 0.05f }) mult = _cfg.wounded_hunger_mult;
            else if (c.IsPlayer ? data.TownAt(t.Previous[s].Position) >= 0 : (c.SquadId >= 0 && world.Squads.Find(c.SquadId) is { Town: >= 0 })) mult = _cfg.town_hunger_mult;
            if (mult == 1f) return ask.Rate;
            float next = ask.Rate * mult;
            if (!float.IsFinite(next) || next < 0f) return ask.Rate;
            if (Interlocked.Exchange(ref _firstHunger, 1) == 0)
                Kmm.Log("survival", $"first INeedRateFilter ok: mult={mult:0.00} rate={ask.Rate:0.00}->{next:0.00}");
            return next;
        }

        public void SlowWorld(World world)
        {
            if (world.Tick % Math.Max(_cfg.check_ticks, 1) == 0) Judge(world);
            int day = (int)Math.Floor(world.GameHours / 24.0);
            if (day != _day)
            {
                if (_day != int.MinValue) Kmm.Log("survival", $"day {_day}: fled={_fled} sheltered={_sheltered}");
                _day = day; _fled = _sheltered = 0;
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
