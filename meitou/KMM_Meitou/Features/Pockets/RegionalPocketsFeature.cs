using System.Numerics;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Items;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Pockets;

/// <summary>
/// Replaces static clone pocket junk with per-character randomized regional items at spawn time.
/// Uses Meitou's native ICharacterSpawnObserver so every individual NPC gets a distinct roll matching
/// their biome, species (robots only receive scrap/tech), hunger state (starving bandits stay poor), and role.
/// </summary>
public sealed class RegionalPocketsFeature : IKmmFeature
{
    public string Id => "regional_pockets";

    internal static volatile int LiveSpawned;
    internal static volatile int LiveFilled;
    internal static volatile int LiveItemsAdded;
    internal static volatile int LiveMissingSids;

    internal static void ResetStats()
    {
        LiveSpawned = 0;
        LiveFilled = 0;
        LiveItemsAdded = 0;
        LiveMissingSids = 0;
    }

    internal sealed class Entry
    {
        public string Sid = "";
        public int Weight;
    }

    internal sealed class PocketConfig
    {
        public bool enabled = true;
        public Dictionary<string, string> biome_regions = new(StringComparer.OrdinalIgnoreCase);
        public Dictionary<string, List<List<object>>> regions = new(StringComparer.OrdinalIgnoreCase);
        public List<List<object>> robot_scrap = new();
        public List<List<object>> starving_scrap = new();
        public Dictionary<string, List<List<object>>> roles = new(StringComparer.OrdinalIgnoreCase);
    }

    public void Register(ModContext c)
    {
        var raw = Kmm.Config<PocketConfig>("regional_pockets");
        if (!raw.enabled) { Kmm.Log(Id, "off by config"); return; }

        var regions = ParsePools(raw.regions);
        var roles = ParsePools(raw.roles);
        var robot = ParsePool(raw.robot_scrap);
        var starving = ParsePool(raw.starving_scrap);
        var biomeMap = raw.biome_regions.Select(kv => (kv.Key, kv.Value)).ToArray();

        Kmm.Log(Id, $"loaded {regions.Count} regions, {roles.Count} roles, robot={robot.Length}, starving={starving.Length}, biomes={biomeMap.Length}");
        c.AddSystem("kmm.regional_pockets", ctx => new RegionalPocketsSystem(ctx.Find<PopulationSystem>(), biomeMap, regions, roles, robot, starving), SystemAnchor.End);
    }

    static Entry[] ParsePool(List<List<object>>? rows)
    {
        if (rows == null || rows.Count == 0) return Array.Empty<Entry>();
        var list = new List<Entry>(rows.Count);
        foreach (var r in rows)
        {
            if (r == null || r.Count < 2) continue;
            string sid = r[0]?.ToString() ?? "";
            int w = 1;
            if (r[1] is System.Text.Json.JsonElement je && je.TryGetInt32(out int wi)) w = wi;
            else if (int.TryParse(r[1]?.ToString(), out int wp)) w = wp;
            if (sid.Length > 0 && w > 0) list.Add(new Entry { Sid = sid, Weight = w });
        }
        return list.ToArray();
    }

    static Dictionary<string, Entry[]> ParsePools(Dictionary<string, List<List<object>>>? map)
    {
        var outMap = new Dictionary<string, Entry[]>(StringComparer.OrdinalIgnoreCase);
        if (map == null) return outMap;
        foreach (var kv in map)
        {
            var pool = ParsePool(kv.Value);
            if (pool.Length > 0) outMap[kv.Key] = pool;
        }
        return outMap;
    }
}

sealed class RegionalPocketsSystem : ITickSystem, ICharacterSpawnObserver, IWorldReady
{
    const string Id = "regional_pockets";
    readonly PopulationSystem? _pop;
    readonly (string Needle, string Region)[] _biomeMap;
    readonly Dictionary<string, RegionalPocketsFeature.Entry[]> _rawRegions;
    readonly Dictionary<string, RegionalPocketsFeature.Entry[]> _rawRoles;
    readonly RegionalPocketsFeature.Entry[] _rawRobot;
    readonly RegionalPocketsFeature.Entry[] _rawStarving;

    Dictionary<string, RegionalPocketsFeature.Entry[]> _regions;
    Dictionary<string, RegionalPocketsFeature.Entry[]> _roles;
    RegionalPocketsFeature.Entry[] _robot;
    RegionalPocketsFeature.Entry[] _starving;
    RegionalPocketsFeature.Entry[] _fallback;

    const int MaxSeenChars = 8192;
    readonly object _scratchGate = new();
    readonly HashSet<string> _existingScratch = new(StringComparer.Ordinal);
    readonly HashSet<string> _regionsHit = new(StringComparer.Ordinal);
    readonly HashSet<ulong> _seenChars = new();
    bool _fromSave;
    bool _initialSweepDone;
    bool _first;
    bool _firstObsSeen;
    int _day = int.MinValue;
    int _spawned, _filled, _itemsAdded;
    int _totalSpawned, _totalFilled, _totalItemsAdded;
    int _obsCalls, _skippedUnique, _skippedAnimal, _skippedNoInv, _skippedCountZero, _createNull, _addFail, _sweptChars;

    public RegionalPocketsSystem(
        PopulationSystem? pop,
        (string Needle, string Region)[] biomeMap,
        Dictionary<string, RegionalPocketsFeature.Entry[]> regions,
        Dictionary<string, RegionalPocketsFeature.Entry[]> roles,
        RegionalPocketsFeature.Entry[] robot,
        RegionalPocketsFeature.Entry[] starving)
    {
        _pop = pop;
        _biomeMap = biomeMap;
        _rawRegions = regions;
        _rawRoles = roles;
        _rawRobot = robot;
        _rawStarving = starving;
        _regions = regions;
        _roles = roles;
        _robot = robot;
        _starving = starving;
        _fallback = regions.TryGetValue("wasteland_default", out var fb) ? fb : Array.Empty<RegionalPocketsFeature.Entry>();
    }

    public void Ready(World world, bool fromSave)
    {
        _fromSave = fromSave;
        _initialSweepDone = fromSave;
        _day = int.MinValue;
        // Preserve pre-Ready spawn dedup entries and counters on new-game init so initial sweep never double-rolls them.
        if (fromSave)
        {
            _spawned = _filled = _itemsAdded = 0;
            _totalSpawned = _totalFilled = _totalItemsAdded = 0;
            _obsCalls = _skippedUnique = _skippedAnimal = _skippedNoInv = _skippedCountZero = _createNull = _addFail = _sweptChars = 0;
            _first = false;
            _firstObsSeen = false;
            lock (_scratchGate)
            {
                _seenChars.Clear();
                _regionsHit.Clear();
            }
            RegionalPocketsFeature.ResetStats();
        }

        var missing = new HashSet<string>(StringComparer.Ordinal);
        var pop = _pop ?? world.SystemOf<PopulationSystem>();
        if (pop != null)
        {
            var db = pop.Data.Db;

            RegionalPocketsFeature.Entry[] FilterPool(RegionalPocketsFeature.Entry[] pool)
            {
                List<RegionalPocketsFeature.Entry>? kept = null;
                for (int i = 0; i < pool.Length; i++)
                {
                    if (db.Find(pool[i].Sid) != null)
                    {
                        if (kept != null) kept.Add(pool[i]);
                    }
                    else
                    {
                        missing.Add(pool[i].Sid);
                        if (kept == null)
                        {
                            kept = new List<RegionalPocketsFeature.Entry>(pool.Length);
                            for (int j = 0; j < i; j++) kept.Add(pool[j]);
                        }
                    }
                }
                return kept != null ? kept.ToArray() : pool;
            }

            Dictionary<string, RegionalPocketsFeature.Entry[]> FilterMap(Dictionary<string, RegionalPocketsFeature.Entry[]> map)
            {
                var next = new Dictionary<string, RegionalPocketsFeature.Entry[]>(map.Count, StringComparer.OrdinalIgnoreCase);
                foreach (var kv in map)
                {
                    var filtered = FilterPool(kv.Value);
                    if (filtered.Length > 0) next[kv.Key] = filtered;
                }
                return next;
            }

            _regions = FilterMap(_rawRegions);
            _roles = FilterMap(_rawRoles);
            _robot = FilterPool(_rawRobot);
            _starving = FilterPool(_rawStarving);
            _fallback = _regions.TryGetValue("wasteland_default", out var fb) ? fb : Array.Empty<RegionalPocketsFeature.Entry>();
            RegionalPocketsFeature.LiveMissingSids = missing.Count;

            if (missing.Count > 0)
            {
                var sample = string.Join(", ", missing.OrderBy(s => s, StringComparer.Ordinal).Take(8));
                Kmm.Log(Id, $"missing {missing.Count} pocket SID(s) in DB (skipped): {sample}");
            }
        }

        Kmm.Log(Id, $"ready fromSave={_fromSave} enabled={KmmSettings.Instance.RegionalPockets} regions={_regions.Count} roles={_roles.Count} missing={missing.Count}{(pop == null ? " pop=null" : "")}");
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        if (!_initialSweepDone && KmmSettings.Instance.RegionalPockets)
        {
            var pop = _pop ?? world.SystemOf<PopulationSystem>();
            var table = world.Characters;
            if (pop != null && table.HighWater > 0)
            {
                int found = 0;
                for (int i = 0; i < table.HighWater; i++)
                {
                    var cold = table.Cold(i);
                    if (cold == null || cold.IsPlayer || cold.Medical.Dead || cold.Inventory == null) continue;
                    if (cold.Fighter?.IsAnimal == true || cold.Appearance?.Animal != null) continue;
                    var cid = table.IdOf(i);
                    if (cid.IsNone) continue;
                    if (world.Uniques.RecordOf(cid) != null) continue;
                    found++;
                    RollPockets(world, pop, cold, cid, i, cold.Faction, isUnique: false, isSwept: true);
                }
                if (found > 0)
                {
                    _initialSweepDone = true;
                    Kmm.Log(Id, $"initial sweep done: swept={_sweptChars} filled={_filled} items_added={_itemsAdded} create_null={_createNull} add_fail={_addFail} count0={_skippedCountZero}");
                }
            }
        }

        int d = (int)Math.Floor(world.GameHours / 24.0);
        if (d != _day)
        {
            if (_day != int.MinValue && (_obsCalls > 0 || _sweptChars > 0))
            {
                int regionsCount;
                lock (_scratchGate)
                {
                    regionsCount = _regionsHit.Count;
                    _regionsHit.Clear();
                }
                Kmm.Log(Id, $"day {_day}: obs={_obsCalls} swept={_sweptChars} spawned={_spawned} filled={_filled} items_added={_itemsAdded} create_null={_createNull} add_fail={_addFail} count0={_skippedCountZero} regions={regionsCount}");
                _obsCalls = _sweptChars = _spawned = _filled = _itemsAdded = _createNull = _addFail = _skippedCountZero = 0;
                _skippedUnique = _skippedAnimal = _skippedNoInv = 0;
            }
            _day = d;
        }
    }

    public void CharacterSpawned(World world, in CharacterSpawned spawn)
    {
        if (!KmmSettings.Instance.RegionalPockets) return;
        _obsCalls++;
        if (!_firstObsSeen)
        {
            _firstObsSeen = true;
            Kmm.Log(Id, $"first ICharacterSpawnObserver seen: fac={spawn.Faction} unique={spawn.IsUnique} squad={spawn.SquadId}");
        }
        var pop = _pop ?? world.SystemOf<PopulationSystem>();
        if (pop == null) return;
        var table = world.Characters;
        if (!table.TryResolveNext(spawn.Character, out int slot)) return;
        var cold = table.Cold(slot);
        if (cold == null || cold.IsPlayer) return;
        RollPockets(world, pop, cold, spawn.Character, slot, spawn.Faction, spawn.IsUnique, isSwept: false);
    }

    void RollPockets(World world, PopulationSystem pop, CharacterCold cold, CharacterId cid, int slot, int faction, bool isUnique, bool isSwept)
    {
        if (cold.IsPlayer) return;
        if (isUnique || world.Uniques.RecordOf(cid) != null)
        {
            _skippedUnique++;
            return;
        }
        if (cold.Fighter?.IsAnimal == true || cold.Appearance?.Animal != null)
        {
            _skippedAnimal++;
            return;
        }
        var inv = cold.Inventory;
        if (inv == null)
        {
            _skippedNoInv++;
            return;
        }

        ulong key = cold.LastingId.Value != 0 ? cold.LastingId.Value : ((ulong)cid.Slot << 32) | (uint)cid.Generation;
        lock (_scratchGate)
        {
            if (_seenChars.Count >= MaxSeenChars) _seenChars.Clear();
            if (!_seenChars.Add(key)) return;
        }

        if (isSwept) _sweptChars++;

        var table = world.Characters;
        var pos = table.Next[slot].Position;
        ulong state = SplitMix64(
            ((ulong)world.Tick * 0x9E3779B97F4A7C15UL)
            ^ ((ulong)(uint)cid.Slot * 0xBF58476D1CE4E5B9UL)
            ^ ((ulong)(uint)cid.Generation * 0x94D049BB133111EBUL)
            ^ (key * 0xD6E8FEB86659FD93UL)
            ^ (ulong)(uint)BitConverter.SingleToInt32Bits(pos.X)
            ^ ((ulong)(uint)BitConverter.SingleToInt32Bits(pos.Z) << 17));

        bool isRobot = cold.Race?.IsRobot == true;
        string facName = faction >= 0 && faction < pop.Data.Factions.Count
            ? pop.Data.FactionRecord(faction).Name ?? ""
            : "";
        string charName = table.NameOf(cid) ?? "";
        bool isStarving = !isRobot && (ContainsIgnoreCase(facName, "Starving") || ContainsIgnoreCase(facName, "Hungry")
            || ContainsIgnoreCase(charName, "Starving") || ContainsIgnoreCase(charName, "Hungry"));

        _spawned++;
        _totalSpawned++;
        RegionalPocketsFeature.LiveSpawned = _totalSpawned;

        int count;
        int roll = NextInt(ref state, 100);
        if (isStarving)
        {
            count = roll < 70 ? 0 : 1;
        }
        else
        {
            count = roll < 35 ? 0 : roll < 72 ? 1 : roll < 93 ? 2 : 3;
        }
        if (count == 0)
        {
            _skippedCountZero++;
            return;
        }

        int added = 0;
        string regionKey = isRobot ? "robot_scrap" : isStarving ? "starving_scrap" : ResolveRegion(pop, pos);
        var regionPool = isRobot ? _robot : isStarving ? _starving : (_regions.TryGetValue(regionKey, out var rp) ? rp : _fallback);
        var rolePool = (!isRobot && !isStarving) ? ResolveRolePool(facName, charName) : null;

        lock (_scratchGate)
        {
            _existingScratch.Clear();
            foreach (var it in inv.Items)
                if (!string.IsNullOrEmpty(it.Record)) _existingScratch.Add(it.Record);

            for (int i = 0; i < count; i++)
            {
                RegionalPocketsFeature.Entry[] pool;
                if (isRobot || isStarving)
                {
                    pool = regionPool;
                }
                else
                {
                    int pr = NextInt(ref state, 100);
                    if (pr < 65) pool = regionPool;
                    else if (pr < 90 && rolePool != null) pool = rolePool;
                    else if (pr < 90) pool = regionPool;
                    else pool = _fallback;
                }

                string? sid = PickWeighted(pool, _existingScratch, ref state);
                if (sid == null) continue;
                var item = pop.Data.Items.Create(sid, 1);
                if (item == null)
                {
                    _createNull++;
                    continue;
                }
                if (!inv.Add(item))
                {
                    _addFail++;
                    continue;
                }
                _existingScratch.Add(sid);
                added++;
            }

            if (added > 0)
                _regionsHit.Add(regionKey);
        }

        if (added > 0)
        {
            _filled++;
            _itemsAdded += added;
            _totalFilled++;
            _totalItemsAdded += added;
            RegionalPocketsFeature.LiveFilled = _totalFilled;
            RegionalPocketsFeature.LiveItemsAdded = _totalItemsAdded;
            if (!_first)
            {
                _first = true;
                Kmm.Log(Id, $"first pocket fill ok ({(isSwept ? "sweep" : "spawn")}): {charName} ({facName}) region={regionKey} added={added}");
            }
        }
    }

    string ResolveRegion(PopulationSystem pop, Vector3 pos)
    {
        if (pop.Data.BiomeGroupAt(new Vector2(pos.X, pos.Z)) is { } bid
            && pop.Data.Db.Find(bid)?.Name is { } bname)
        {
            for (int i = 0; i < _biomeMap.Length; i++)
                if (bname.Contains(_biomeMap[i].Needle, StringComparison.OrdinalIgnoreCase))
                    return _biomeMap[i].Region;
        }
        return "wasteland_default";
    }

    RegionalPocketsFeature.Entry[]? ResolveRolePool(string facName, string charName)
    {
        if (ContainsIgnoreCase(facName, "Slaver") || ContainsIgnoreCase(facName, "Slave") || ContainsIgnoreCase(facName, "Manhunter") || ContainsIgnoreCase(charName, "Slaver"))
            return GetRole("slaver");
        if (ContainsIgnoreCase(facName, "Holy Nation") || ContainsIgnoreCase(facName, "Okran") || ContainsIgnoreCase(charName, "Paladin") || ContainsIgnoreCase(charName, "Priest"))
            return GetRole("holy");
        if (ContainsIgnoreCase(charName, "Noble") || ContainsIgnoreCase(charName, "Lord") || ContainsIgnoreCase(charName, "Lady") || ContainsIgnoreCase(facName, "Imperial"))
            return GetRole("noble_rich");
        if (ContainsIgnoreCase(facName, "Tech Hunter") || ContainsIgnoreCase(facName, "Machinist") || ContainsIgnoreCase(charName, "Tech Hunter"))
            return GetRole("tech_hunter");
        if (ContainsIgnoreCase(facName, "Bandit") || ContainsIgnoreCase(facName, "Raider") || ContainsIgnoreCase(facName, "Ninja") || ContainsIgnoreCase(facName, "Sabre") || ContainsIgnoreCase(facName, "Outlaw") || ContainsIgnoreCase(charName, "Bandit"))
            return GetRole("bandit");
        if (ContainsIgnoreCase(facName, "Drifter") || ContainsIgnoreCase(facName, "Nomad") || ContainsIgnoreCase(facName, "Caravan") || ContainsIgnoreCase(charName, "Drifter"))
            return GetRole("drifter_nomad");
        return null;
    }

    RegionalPocketsFeature.Entry[]? GetRole(string key) => _roles.TryGetValue(key, out var p) ? p : null;

    static bool ContainsIgnoreCase(string s, string needle) =>
        s.Length > 0 && s.Contains(needle, StringComparison.OrdinalIgnoreCase);

    static string? PickWeighted(RegionalPocketsFeature.Entry[] pool, HashSet<string> exclude, ref ulong state)
    {
        int total = 0;
        for (int i = 0; i < pool.Length; i++)
            if (!exclude.Contains(pool[i].Sid)) total += pool[i].Weight;
        if (total <= 0) return null;
        int target = NextInt(ref state, total);
        for (int i = 0; i < pool.Length; i++)
        {
            if (exclude.Contains(pool[i].Sid)) continue;
            target -= pool[i].Weight;
            if (target < 0) return pool[i].Sid;
        }
        return null;
    }

    static ulong SplitMix64(ulong x)
    {
        x += 0x9E3779B97F4A7C15UL;
        x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9UL;
        x = (x ^ (x >> 27)) * 0x94D049BB133111EBUL;
        return x ^ (x >> 31);
    }

    static int NextInt(ref ulong state, int maxExclusive)
    {
        state = SplitMix64(state);
        return (int)(state % (ulong)maxExclusive);
    }
}
