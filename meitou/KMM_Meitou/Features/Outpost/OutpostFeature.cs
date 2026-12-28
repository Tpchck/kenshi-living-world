using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Construction;
using Meitou.Simulation.Locks;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// v6.0: Player outposts as first-class Living World nodes (docs/modules/meitou/outpost.md).
/// Reads: world.Buildings.Towns (PlayerTown), world.Buildings.Sites, ITownLifecycleObserver.
/// Acts: publishes outpost_founded / outpost_public / outpost_tier / outpost_lost to KmmEvents and exposes live outpost presence.
/// </summary>
sealed class OutpostFeature : IKmmFeature
{
    public string Id => "outpost";
    internal sealed record OutpostSnapshot(string Name, string Tier, int Buildings, bool IsPublic, int DefendedCount = 0, float X = 0f, float Z = 0f, int TierNum = 0);
    static volatile OutpostSnapshot[] _roster = Array.Empty<OutpostSnapshot>();
    internal static volatile bool HasAnyPublicOutpost;
    internal static OutpostSnapshot[] ReadRoster() => _roster;
    internal static void PublishRoster(List<OutpostSnapshot> list)
    {
        var arr = list.ToArray();
        _roster = arr;
        HasAnyPublicOutpost = arr.Any(x => x.IsPublic);
    }

    public sealed class TrackedOutpost
    {
        public int Number { get; set; }
        public string Name { get; set; } = "";
        public bool WasPublic { get; set; }
        public int FoundedDay { get; set; }
        public int Tier { get; set; }
        public int DefendedCount { get; set; }
    }

    public sealed class State
    {
        public Dictionary<int, TrackedOutpost> Known { get; set; } = new();
    }

    public void Register(ModContext c) => c.AddSystem("kmm.outpost", ctx => new OutpostSystem(ctx.Data), SystemAnchor.End);

    sealed class OutpostSystem(PopulationData data) : KmmStateSystem<State>, ITickSystem, ITownLifecycleObserver, ITownBuildingObserver, ITownSwitchObserver, IRaidObserver, IWorldReady, IModSaveData, IStateHashed
    {
        double _lastCheck = double.MinValue;
        int _lastRuinDay = int.MinValue;
        bool _firstLoaded, _firstRuin, _firstSwitch, _firstRaid;

        public void RaidEnded(World world, in RaidEnd raid)
        {
            if (raid.Town.PlayerTown < 0 && !data.IsPlayerFaction(world, data.FactionOfSite(raid.Town.Site))) return;
            if (!_firstRaid) { _firstRaid = true; Kmm.Log("outpost", $"first IRaidObserver player outpost raid ok outcome={raid.Outcome}"); }
            bool repelled = raid.Outcome is not (RaidOutcome.WonWithOpenDefences or RaidOutcome.Won);
            string townName = "Your Outpost";
            if (raid.Town.PlayerTown >= 0 && State.Known.TryGetValue(raid.Town.PlayerTown, out var rec))
            {
                townName = rec.Name;
                if (repelled) rec.DefendedCount++;
            }
            string attacker = raid.Faction >= 0 && raid.Faction < data.Factions.Count ? data.FactionRecord(raid.Faction).Name : "Raiders";
            KmmEvents.Publish(world, repelled ? "outpost_raid_repelled" : "outpost_raid_lost", raid.Faction, raid.Town.PlayerTown, 0, $"{townName} vs {attacker}");
            _lastCheck = double.MinValue;
        }

        public void Ready(World world, bool fromSave)
        {
            _lastCheck = double.MinValue;
            _lastRuinDay = int.MinValue;
            _firstLoaded = _firstRuin = _firstSwitch = _firstRaid = false;
            var roster = new List<OutpostSnapshot>();
            foreach (var t in world.Buildings.Towns)
            {
                if (t.Twin || !data.IsPlayerFaction(world, t.Owner)) continue;
                int bCount = CountBuildings(world, t.Number);
                int tier = bCount >= 15 ? 2 : bCount >= 6 ? 1 : 0;
                string tierLabel = tier >= 2 ? "STRONGHOLD" : tier == 1 ? "HAMLET" : "CAMP";
                int def = State.Known.TryGetValue(t.Number, out var rec) ? rec.DefendedCount : 0;
                roster.Add(new OutpostSnapshot(string.IsNullOrEmpty(t.Name) ? "Your Outpost" : t.Name, tierLabel, bCount, t.Public, def, t.Position.X, t.Position.Z, tier));
            }
            PublishRoster(roster);
        }

        public void TownLoaded(World world, in TownSiteNotice notice)
        {
            if (!_firstLoaded) { _firstLoaded = true; Kmm.Log("outpost", $"first ITownLifecycleObserver.TownLoaded site={notice.Site}"); }
        }

        public void TownUnloading(World world, in TownSiteNotice notice) { }

        public void TownSwitched(World world, in TownSwitch change)
        {
            if (change.Site < 0 || change.Site >= data.Sites.Count) return;
            int owner = data.FactionOfSite(change.Site);
            string toName = !string.IsNullOrEmpty(change.To) ? (data.Db.Find(change.To)?.Name ?? change.To) : (data.Sites[change.Site].Record?.Name ?? "");
            if (!_firstSwitch) { _firstSwitch = true; Kmm.Log("outpost", $"first ITownSwitchObserver.TownSwitched site={change.Site} to={toName} homeless={change.Homeless.Count}"); }
            KmmEvents.Publish(world, "town_override", owner, change.Site, change.Homeless.Count, toName);
        }

        public void BuildingDamaged(World world, in TownBuildingDamage damage) { }

        public void BuildingRuinChanged(World world, in TownBuildingRuin ruin)
        {
            if (!ruin.Destroyed) return;
            if (!_firstRuin) { _firstRuin = true; Kmm.Log("outpost", $"first ITownBuildingObserver.BuildingRuinChanged ruined={ruin.Building}"); }
            int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
            if (day != _lastRuinDay)
            {
                _lastRuinDay = day;
                KmmEvents.Publish(world, "building_ruined", -1, -1, 0, ruin.Building);
            }
        }

        static int CountBuildings(World world, int townNumber)
        {
            int n = 0;
            foreach (var b in world.Buildings.All)
                if (b.Town == townNumber && b.Complete) n++;
            return n;
        }

        public void SlowWorld(World world)
        {
            double now = world.GameHours;
            if (now - _lastCheck < 1.0) return;
            _lastCheck = now;

            int day = Math.Max(1, (int)Math.Floor(now / 24.0) + 1);
            var live = new HashSet<int>();
            var roster = new List<OutpostSnapshot>();
            foreach (var t in world.Buildings.Towns)
            {
                if (t.Twin || !data.IsPlayerFaction(world, t.Owner)) continue;
                live.Add(t.Number);
                int bCount = CountBuildings(world, t.Number);
                int tier = bCount >= 15 ? 2 : bCount >= 6 ? 1 : 0;
                string tierLabel = tier >= 2 ? "STRONGHOLD" : tier == 1 ? "HAMLET" : "CAMP";
                int defCnt = State.Known.TryGetValue(t.Number, out var kRec) ? kRec.DefendedCount : 0;
                roster.Add(new OutpostSnapshot(string.IsNullOrEmpty(t.Name) ? "Your Outpost" : t.Name, tierLabel, bCount, t.Public, defCnt, t.Position.X, t.Position.Z, tier));
                if (!State.Known.TryGetValue(t.Number, out var rec))
                {
                    rec = new TrackedOutpost { Number = t.Number, Name = t.Name, WasPublic = t.Public, FoundedDay = day, Tier = tier };
                    State.Known[t.Number] = rec;
                    KmmEvents.Publish(world, "outpost_founded", t.Owner, t.Number, t.Public ? 1 : 0, t.Name);
                    Kmm.Log("outpost", $"acted Outpost founded #{t.Number} '{t.Name}' public={t.Public} buildings={bCount}");
                }
                else
                {
                    if (!string.IsNullOrEmpty(t.Name) && rec.Name != t.Name) rec.Name = t.Name;
                    if (!rec.WasPublic && t.Public)
                    {
                        rec.WasPublic = true;
                        KmmEvents.Publish(world, "outpost_public", t.Owner, t.Number, bCount, rec.Name);
                        Kmm.Log("outpost", $"acted Outpost opened to public #{t.Number} '{rec.Name}'");
                    }
                    else
                    {
                        rec.WasPublic = t.Public;
                    }
                    if (tier > rec.Tier)
                    {
                        rec.Tier = tier;
                        string label = tier >= 2 ? "Stronghold" : "Hamlet";
                        KmmEvents.Publish(world, "outpost_tier", t.Owner, t.Number, tier, $"{rec.Name} ({label})");
                        Kmm.Log("outpost", $"acted Outpost grew #{t.Number} '{rec.Name}' -> {label} ({bCount} buildings)");
                    }
                }
            }

            List<int>? gone = null;
            foreach (var kv in State.Known)
                if (!live.Contains(kv.Key)) (gone ??= new()).Add(kv.Key);
            if (gone != null)
            {
                foreach (int num in gone)
                {
                    var rec = State.Known[num];
                    State.Known.Remove(num);
                    KmmEvents.Publish(world, "outpost_lost", -1, num, 0, rec.Name);
                    Kmm.Log("outpost", $"acted Outpost lost #{num} '{rec.Name}'");
                }
            }
            PublishRoster(roster);
        }

        public void Hash(ref StateHasher h)
        {
            h.Add(State.Known.Count);
            foreach (var kv in State.Known.OrderBy(k => k.Key))
            {
                h.Add(kv.Key);
                h.Add(Kmm.Hash(kv.Value.Name));
                h.Add(kv.Value.WasPublic ? 1 : 0);
                h.Add(kv.Value.FoundedDay);
                h.Add(kv.Value.Tier);
                h.Add(kv.Value.DefendedCount);
            }
        }
    }
}
