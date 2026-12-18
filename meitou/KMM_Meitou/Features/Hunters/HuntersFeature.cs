using Meitou.Data.Gameplay;
using System.Numerics;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Ai;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// hunters (P2, docs/modules/meitou/hunters.md): slavers, cannibals, bounty hunters, bandits and beast packs on the roads go for the weak
/// by one rule for every squad, the player's included. Census once per game hour; action by hold + send (stand-ins) and
/// StartContract (loaded squads); spawns on the road only within a regional cap.
/// </summary>
public sealed class HuntersFeature : IKmmFeature
{
    public string Id => "hunters";
    public void Register(ModContext c) => c.AddSystem("kmm.hunters", _ => new HuntersSystem(), SystemAnchor.End);
}

sealed class HuntersConfig
{
    public int census_hours = 1;
    public float road_reach = 250;
    public float hunt_reach = 4000;
    public double hunt_hours = 10;
    public float contract_hours = 6;
    public string contract_package = "2957-gamedata.base";
    public int max_assign_per_hour = 3;
    public double prey_min_score = 0.45;
    public double spawn_min_score = 0.6;
    public float[] spawn_ring = { 1200, 2200 };
    public double spawn_chance_per_danger = 0.15;
    public double cap_per_danger = 2.0;
    public double civilized_factor = 0.4;
    public int global_cap = 24;
    public Weights weights = new();
    public float load_ref_kg = 60;
    public double money_ref = 20000;
    public List<HunterClass> classes = new();
    public Dictionary<string, RegionCfg> regions = new();

    public sealed class Weights { public double wounded = 1.5, alone = 1.0, load = 1.0, money = 0.5; }
    public sealed class RegionCfg { public string name = ""; public double danger = 1; public bool civilized = false; }
    public sealed class HunterClass
    {
        public string name = ""; public string faction = ""; public string template = "";
        public long money = 0; public bool existing = false; public bool beast = false;
        /// <summary>The region's own raiders, drawn from its spawn table; faction and template are not read.</summary>
        public bool native = false;
    }
}

sealed class HuntersState
{
    public int RollCounter;
    public int LastDay = int.MinValue;
}

sealed class HuntersSystem : KmmStateSystem<HuntersState>, ITickSystem, IModSaveData
{
    // platoon tags (Platoon.ModTags): every feature of the mod holds platoons under the one mod id, so a tag says whose platoon it is.
    // "hunter": spawned here; "hunter:lent": an existing squad taken for one hunt, the tag goes with the hold
    const string Tag = "hunter", Lent = "hunter:lent";
    string? TagOf(Platoon p) => p.ModTags.TryGetValue(ModId, out var t) ? t : null;
    bool Ours(Platoon p) => TagOf(p) is Tag or Lent;
    bool Release(World world, Platoon p)
    {
        bool ok = PopulationSystem.HoldPlatoon(world, p.Id, ModId, false);
        if (TagOf(p) == Lent) p.ModTags.Remove(ModId);
        return ok;
    }

    readonly HuntersConfig _cfg = Kmm.Config<HuntersConfig>("hunters");
    readonly HashSet<string> _first = new();
    PopulationSystem? _pop;
    int _lastHour = int.MinValue;

    /// <summary>Platoon id -> an assignment of this run (not saved: after a load the named holds are released and the census assigns again).</summary>
    readonly Dictionary<int, Assignment> _assigned = new();
    bool _loadChecked;

    sealed class Assignment { public double Until; public int PreyKey; public bool Contract; }
    sealed record Prey(int Key, int Faction, Vector2 Pos, double Score, int Region, bool Loaded, int SquadId, CharacterId Leader, int PlatoonId, bool Player);

    // daily counters
    readonly Dictionary<string, List<(int F, string Tpl, int W)>> _groups = new();
    int _noNative, _census, _prey, _assignedExisting, _assignedSpawned, _spawned, _deniedCap, _deniedChance, _contracts, _released, _failed, _player;

    string ModId => Kmm.Context.Id;

    void FirstOk(string call, bool ok, string why = "")
    {
        if (!_first.Add(call)) return;
        Kmm.Log("hunters", ok ? $"first {call} ok" : $"first {call} failed: {why}");
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int day = (int)Math.Floor(world.GameHours / 24.0);
        if (State.LastDay == int.MinValue) State.LastDay = day;
        if (day != State.LastDay)
        {
            Kmm.Log("hunters", $"day {State.LastDay}: census={_census} prey={_prey} prey_player={_player} assigned_existing={_assignedExisting} " +
                $"assigned_spawned={_assignedSpawned} spawned={_spawned} denied_cap={_deniedCap} denied_chance={_deniedChance} no_native={_noNative} " +
                $"contracts={_contracts} released={_released} failed={_failed} live={_assigned.Count}");
            _noNative = _census = _prey = _assignedExisting = _assignedSpawned = _spawned = _deniedCap = _deniedChance = _contracts = _released = _failed = _player = 0;
            State.LastDay = day;
        }

        int hour = (int)Math.Floor(world.GameHours);
        if (_lastHour != int.MinValue && hour - _lastHour < _cfg.census_hours) return;
        _lastHour = hour;

        try { Step(world); }
        catch (Exception e) { _failed++; Kmm.Log("hunters", "step failed: " + e.GetType().Name + " " + e.Message); }
    }

    void Step(World world)
    {
        _pop ??= world.Systems.OfType<PopulationSystem>().FirstOrDefault();
        if (_pop == null) return;
        var data = _pop.Data;

        if (!_loadChecked)
        {
            _loadChecked = true;
            // a named hold left by a load is not an assignment of this run: release it
            foreach (var p in world.Platoons.All.OrderBy(x => x.Id).ToList())
                if (p.HoldOwner == ModId && Ours(p) && Release(world, p)) _released++;
        }

        ReleaseDone(world);

        var classFaction = new Dictionary<int, HuntersConfig.HunterClass>();
        foreach (var c in _cfg.classes) { int f = data.FactionIndex(c.faction); if (f >= 0) classFaction[f] = c; }

        var prey = Census(world, data, classFaction);
        _census++;
        _prey += prey.Count;
        _player += prey.Count(p => p.Player);
        if (prey.Count == 0) return;

        int budget = _cfg.max_assign_per_hour;
        var idle = world.Platoons.All
            .Where(p => (TagOf(p) == Tag || classFaction.TryGetValue(p.Faction, out var c) && c.existing) && IsFree(p))
            .OrderBy(p => p.Id).ToList();
        var taken = new HashSet<int>(_assigned.Values.Select(a => a.PreyKey));

        foreach (var target in prey.OrderByDescending(p => p.Score).ThenBy(p => p.Key))
        {
            if (budget <= 0) break;
            if (taken.Contains(target.Key)) continue;

            // 1. an existing hunter squad in reach
            Platoon? best = null; float bestD = _cfg.hunt_reach;
            foreach (var h in idle)
            {
                if (data.Relations.IsAlly(h.Faction, target.Faction)) continue;
                float d = Vector2.Distance(h.Position, target.Pos);
                if (d < bestD) { bestD = d; best = h; }
            }
            if (best != null)
            {
                if (Assign(world, best, target, spawned: false)) { idle.Remove(best); taken.Add(target.Key); budget--; _assignedExisting++; }
                continue;
            }

            // 2. a spawn on the road, only where the region's cap allows and only for the weakest
            if (target.Score < _cfg.spawn_min_score) continue;
            if (TrySpawn(world, data, classFaction, target)) { taken.Add(target.Key); budget--; _assignedSpawned++; }
        }
    }

    bool IsFree(Platoon p) =>
        p is { Pinned: false, Campaign: null, Dead: false, Imprisoned: false } && !_assigned.ContainsKey(p.Id)
        && p.HoldOwner == null && !p.Held && (TagOf(p) is null or Tag);

    List<Prey> Census(World world, PopulationData data, Dictionary<int, HuntersConfig.HunterClass> classFaction)
    {
        var list = new List<Prey>();
        var roads = data.Roads;
        if (roads == null) return list;
        int wild = data.WildlifeFaction;
        var chars = world.Characters;
        var hot = chars.Previous;

        // loaded squads (also the player's): health, load and money are read from the characters
        foreach (var s in world.Squads.All.OrderBy(x => x.Id))
        {
            if (s.Dead || s.TownOwn || s.Wild || s.Faction == wild || s.Members.Count == 0) continue;
            if (s.PlatoonId >= 0 && world.Platoons.Find(s.PlatoonId) is { } pl && Ours(pl)) continue;
            int alive = 0; double minBlood = 100, weight = 0; var pos = Vector2.Zero; bool havePos = false;
            foreach (var id in s.Members)
            {
                if (!chars.IsAlive(id)) continue;
                ref readonly var h = ref hot[id.Slot];
                alive++;
                minBlood = Math.Min(minBlood, h.Health);
                weight += chars.Cold(id.Slot)?.Inventory?.ContentWeight() ?? 0;
                if (!havePos || id == s.Leader) { pos = new Vector2(h.Position.X, h.Position.Z); havePos = true; }
            }
            if (alive == 0 || !havePos) continue;
            bool player = data.IsPlayerFaction(world, s.Faction);
            Consider(list, data, roads, s.Id * 2 + 1, s.Faction, pos, alive, minBlood, weight / alive, s.Money, loaded: true, s.Id, s.Leader, s.PlatoonId, player);
        }

        // stand-ins: size and purse only
        foreach (var p in world.Platoons.All.OrderBy(x => x.Id))
        {
            if (p.State == PlatoonState.Loaded || p.Pinned || p.Dead || p.Captive || p.Wild || p.Campaign != null) continue;
            if (p.Faction == wild || Ours(p)) continue;
            Consider(list, data, roads, p.Id * 2, p.Faction, p.Position, Math.Max(p.Size, 1), 100, 0, p.Money, loaded: false, -1, CharacterId.None, p.Id, false);
        }
        return list;
    }

    void Consider(List<Prey> list, PopulationData data, global::Meitou.Simulation.Towns.RoadNetwork roads, int key, int faction, Vector2 pos,
        int size, double minBlood, double avgKg, long money, bool loaded, int squadId, CharacterId leader, int platoonId, bool player)
    {
        if (data.TownAt(new Vector3(pos.X, 0, pos.Y)) >= 0) return;          // inside the walls the town keeps order (P5)
        if (roads.NearestRoad(pos, _cfg.road_reach) is null) return;           // prey of the roads
        var w = _cfg.weights;
        double wounded = Math.Clamp(1 - minBlood / 100.0, 0, 1);
        double alone = 1.0 / size;
        double load = Math.Clamp(avgKg / _cfg.load_ref_kg, 0, 1);
        double rich = Math.Clamp(money / _cfg.money_ref, 0, 1);
        double score = (w.wounded * wounded + w.alone * alone + w.load * load + w.money * rich) / (w.wounded + w.alone + w.load + w.money);
        if (score < _cfg.prey_min_score) return;
        list.Add(new Prey(key, faction, pos, score, 0, loaded, squadId, leader, platoonId, player));
    }

    bool Assign(World world, Platoon h, Prey target, bool spawned)
    {
        bool held = PopulationSystem.HoldPlatoon(world, h.Id, ModId, true);
        FirstOk("HoldPlatoon", held, "refused (campaign, town's own or another mod's hold)");
        if (!held) { _failed++; return false; }
        if (TagOf(h) == null) h.ModTags[ModId] = Lent;
        bool contract = false;
        if (h.State == PlatoonState.Loaded && h.SquadId >= 0 && target.Loaded && !target.Leader.IsNone)
        {
            world.Commands.Enqueue(new StartContract(h.SquadId, _cfg.contract_package, _cfg.contract_hours, target.Leader) { AnyRange = true, Tick = world.Tick + 1 });
            contract = true; _contracts++;
            FirstOk("StartContract", true);
        }
        else
        {
            bool sent = PopulationSystem.SendPlatoon(world, h.Id, ModId, target.Pos);
            FirstOk("SendPlatoon", sent, "refused");
            if (!sent) { Release(world, h); _failed++; return false; }
        }
        _assigned[h.Id] = new Assignment { Until = world.GameHours + _cfg.hunt_hours, PreyKey = target.Key, Contract = contract };
        Kmm.Log("hunters", $"acted {(contract ? "StartContract" : "SendPlatoon")} hunter platoon {h.Id} ({h.TemplateId}, {(spawned ? "spawned" : "existing")}) " +
            $"prey {(target.Loaded ? "squad " + target.SquadId : "platoon " + target.PlatoonId)} faction {target.Faction} score {target.Score:0.00} player={target.Player}");
        return true;
    }

    bool TrySpawn(World world, PopulationData data, Dictionary<int, HuntersConfig.HunterClass> classFaction, Prey target)
    {
        string? group = data.BiomeGroupAt(target.Pos);
        double danger = 1; bool civ = false;
        if (group != null && _cfg.regions.TryGetValue(group, out var r)) { danger = r.danger; civ = r.civilized; }
        if (civ) danger *= _cfg.civilized_factor;

        int live = 0, inRegion = 0;
        foreach (var p in world.Platoons.All)
        {
            if (!p.ModTags.TryGetValue(ModId, out var t) || t != Tag) continue;
            live++;
            if (data.BiomeGroupAt(p.Position) == group) inRegion++;
        }
        int cap = Math.Max(1, (int)Math.Floor(danger * _cfg.cap_per_danger));
        if (live >= _cfg.global_cap || inRegion >= cap) { _deniedCap++; return false; }

        double roll = Kmm.Roll(world, (ulong)target.Key, (ulong)State.RollCounter++);
        if (roll >= danger * _cfg.spawn_chance_per_danger) { _deniedChance++; return false; }

        var pool = _cfg.classes.Where(c => c.beast ? !civ : !c.beast).Where(c => c.native || data.FactionIndex(c.faction) >= 0).ToList();
        if (pool.Count == 0) return false;
        var cls = pool[(int)(Kmm.Roll(world, (ulong)target.Key, (ulong)State.RollCounter++) * pool.Count) % pool.Count];
        int faction; string template;
        if (cls.native)
        {
            if (Native(world, world.SystemOf<PopulationSystem>()!, group, target) is not { } local) { _noNative++; return false; }
            (faction, template) = local;
        }
        else (faction, template) = (data.FactionIndex(cls.faction), cls.template);
        if (data.Relations.IsAlly(faction, target.Faction)) return false;

        // home: the nearest town site
        int site = 0; float best = float.MaxValue;
        for (int i = 0; i < data.Sites.Count; i++)
        {
            var sp = data.Sites[i].Position;
            float d = Vector2.DistanceSquared(new Vector2(sp.X, sp.Z), target.Pos);
            if (d < best) { best = d; site = i; }
        }
        var road = data.Roads?.NearestRoad(target.Pos, _cfg.road_reach);
        var around = road?.Point ?? target.Pos;
        int id = _pop!.SpawnPlatoon(world, faction, template, site, around, _cfg.spawn_ring[0], _cfg.spawn_ring[1], cls.money, 0);
        FirstOk("SpawnPlatoon", id >= 0, "no walkable point, unknown template or faction");
        if (id < 0) { _failed++; return false; }
        _spawned++;
        var pl = world.Platoons.Find(id);
        if (pl == null) return false;
        pl.ModTags[ModId] = Tag;
        Kmm.Log("hunters", $"acted SpawnPlatoon {cls.name} platoon {id} ({template} of {data.FactionId(faction)}) region {(group ?? "none")} cap {inRegion + 1}/{cap}");
        if (!Assign(world, pl, target, spawned: true)) { /* stays as a roaming squad of its faction */ return false; }
        return true;
    }

    // The region's own raiders: a draw by weight from the squads its wilds are filled with (BIOME_GROUP `homeless spawns`), those of three men and
    // more whose world state holds and whose faction is hostile to the prey. Cannibals hunt on the cannibals' land, each gang on its own.
    (int, string)? Native(World world, PopulationSystem pop, string? group, Prey target)
    {
        var data = pop.Data;
        if (group == null) return null;
        if (!_groups.TryGetValue(group, out var list))
        {
            list = new();
            if (data.Db.Find(group) is { } rec)
                foreach (var l in BiomeGroupData.From(rec).HomelessSpawns)
                    if (l.V0 > 0 && FactionTemplates.Raiders(data, l.Id) is { } t && data.FactionIndex(t.Faction!) is >= 0 and var f) list.Add((f, l.Id, l.V0));
            _groups[group] = list;
        }
        var live = list.Where(x => x.F != target.Faction && !data.IsPlayerFaction(world, x.F) && data.Relations.IsHostile(x.F, target.Faction) && FactionTemplates.Holds(pop, x.Tpl)).ToList();
        if (live.Count == 0) return null;
        double roll = Kmm.Roll(world, (ulong)target.Key, (ulong)State.RollCounter++) * live.Sum(x => x.W);
        foreach (var x in live) if ((roll -= x.W) < 0) return (x.F, x.Tpl);
        return (live[^1].F, live[^1].Tpl);
    }

    void ReleaseDone(World world)
    {
        foreach (var kv in _assigned.ToList())
        {
            var p = world.Platoons.Find(kv.Key);
            bool preyGone = !PreyAlive(world, kv.Value.PreyKey);
            if (p == null) { _assigned.Remove(kv.Key); continue; }
            if (world.GameHours < kv.Value.Until && !preyGone) continue;
            if (Release(world, p)) _released++;
            _assigned.Remove(kv.Key);
        }
    }

    bool PreyAlive(World world, int key)
    {
        int id = key / 2;
        if ((key & 1) == 1) return world.Squads.Find(id) is { Dead: false };
        return world.Platoons.Find(id) != null;
    }
}
