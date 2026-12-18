using System.Numerics;
using Meitou.Data.Gameplay;
using Meitou.Simulation;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Director;

/// <summary>
/// The world's own traffic (pillar P1): each faction with towns keeps persistent squads on the roads in proportion to its strength:
/// patrols between its own towns, caravans between towns that are not hostile to it. Platoons are SpawnPlatoon spawns, held by this
/// mod and sent leg by leg (HoldPlatoon + SendPlatoon); the next leg is given when the platoon has arrived. Why not Meitou's own
/// roaming: an unheld mod spawn follows its AI package's `unloaded` job (PopulationRoaming.cs:324 StandIn: a package with job none
/// and persistent, or mode GoHome, stands still; PlatoonJobs.cs JobOf: mode 2 patrols a point near home, 4 goes home), so what it
/// does depends on a package the director does not choose; the held leg is the same engine travel (ModTravel, :2027) with a goal the
/// director names. Tags in Platoon.ModTags[KMM_Meitou]: "pat<n>", "car<n>" (scouts of a war: "dir<n>s<k>").
/// </summary>
sealed partial class DirectorSystem
{
    int _patLive, _carLive, _seeded, _lost, _refilled, _arrivals;
    readonly Dictionary<string, Platoon> _live = new();

    static Vector2 PosOf(TownSite s) => new(s.Position.X, s.Position.Z);

    void Traffic(World world, PopulationSystem pop, Census cen, double day)
    {
        if (!_cfg.Traffic) return;
        var data = pop.Data;
        int nf = data.Factions.Count;

        // 1. our platoons by tag (one pass; ids change at a load, tags do not)
        _live.Clear();
        foreach (var p in world.Platoons.All)
            if (p.ModTags.TryGetValue(_c.Id, out var t) && (t.StartsWith("pat") || t.StartsWith("car"))) _live[t] = p;

        // 2. the squads we keep: lost, arrived, next leg
        foreach (var sq in State.Squads.ToList())
        {
            if (!_live.TryGetValue(sq.Tag, out var p))
            {
                if (++sq.Missing < 2) continue;
                State.Squads.Remove(sq);
                _lost++;
                State.Lost.Add(new TrafficLost { Kind = sq.Kind, Faction = sq.Faction, Home = sq.Home,
                    ReadyDay = day + _cfg.RefillDays + (Kmm.Roll(world, 29, (ulong)_lost) * 2 - 1) * _cfg.RefillJitterDays });
                Kmm.Log(Id, $"traffic lost {sq.Tag} {sq.Faction}: back after day {State.Lost[^1].ReadyDay:0.0} while it holds home");
                continue;
            }
            sq.Missing = 0;
            int goalSite = SiteIndex(data, sq.Goal);
            Vector2 goal = goalSite >= 0 ? PosOf(data.Sites[goalSite]) : p.ModGoal ?? p.Position;
            if (sq.WaitUntilDay < 0 && (p.ModArrived || Vector2.Distance(p.Position, goal) <= _cfg.ArriveRadius))
            {
                sq.WaitUntilDay = day + (_cfg.WaitHoursMin + Kmm.Roll(world, 31, (ulong)p.Id) * (_cfg.WaitHoursMax - _cfg.WaitHoursMin)) / 24.0;
                _arrivals++;
            }
            if (sq.WaitUntilDay >= 0 && day >= sq.WaitUntilDay)
            {
                NextLeg(world, pop, cen, sq, p, day);
                sq.WaitUntilDay = -1;
            }
        }

        // 3. how many squads each faction should keep
        var want = new int[nf]; var wantCar = new int[nf];
        var patrols = new bool[nf];
        for (int f = 0; f < nf; f++) patrols[f] = cen.Towns[f] > 0 && !data.IsPlayerFaction(world, f) && FactionTemplates.For(data, f, "military").Count > 0;
        double sum = 0;
        for (int f = 0; f < nf; f++) if (patrols[f]) sum += cen.Strength[f];
        int total = 0;
        for (int f = 0; f < nf && sum > 0; f++)
        {
            if (!patrols[f]) continue;
            int n = Math.Min(_cfg.FactionCap, Math.Max(1, (int)Math.Round(_cfg.WorldCap * cen.Strength[f] / sum)));
            want[f] = n; total += n;
        }
        while (total > _cfg.WorldCap)
        {
            int big = 0; for (int f = 1; f < nf; f++) if (want[f] > want[big]) big = f;
            if (want[big] <= 1) break;
            want[big]--; total--;
        }
        for (int f = 0; f < nf; f++)
            if (want[f] > 0 && FactionTemplates.For(data, f, "caravan").Count > 0 && Settlements(data, cen, f, -1).Count >= 2)
                wantCar[f] = want[f] >= 3 ? Math.Max(1, (int)Math.Round(want[f] * _cfg.CaravanShare)) : 0;

        // 4. seed and refill, a few per hour, factions in turn
        int budget = _cfg.SeedPerHour;
        State.Lost.RemoveAll(l => { int f = data.FactionIndex(l.Faction); int h = SiteIndex(data, l.Home); return f < 0 || h < 0 || cen.SiteOwner[h] != f; });
        int start = nf > 0 ? (int)(((long)Math.Floor(world.GameHours)) % nf) : 0;
        for (int i = 0; i < nf && budget > 0; i++)
        {
            int f = (start + i) % nf;
            if (want[f] == 0) continue;
            string fid = FId(data, f);
            foreach (var kind in new[] { "pat", "car" })
            {
                int w = kind == "pat" ? want[f] - wantCar[f] : wantCar[f];
                while (budget > 0)
                {
                    int have = State.Squads.Count(s => s.Faction == fid && s.Kind == kind) + State.Lost.Count(l => l.Faction == fid && l.Kind == kind);
                    if (have >= w || State.Squads.Count + State.Lost.Count >= _cfg.WorldCap) break;
                    string key = fid + "/" + kind;
                    var lost = State.Lost.FirstOrDefault(l => l.Faction == fid && l.Kind == kind && l.ReadyDay <= day);
                    bool seed = State.Seeded.GetValueOrDefault(key) < w;
                    if (!seed && lost == null) break;
                    var home = lost != null ? SiteIndex(data, lost.Home) : PickHome(world, data, cen, f);
                    if (home < 0) break;
                    budget--;
                    if (!SpawnTraffic(world, pop, cen, f, kind, home, day)) break;
                    if (lost != null) { State.Lost.Remove(lost); _refilled++; }
                    else { State.Seeded[key] = State.Seeded.GetValueOrDefault(key) + 1; _seeded++; }
                }
            }
        }
        _patLive = State.Squads.Count(s => s.Kind == "pat" && _live.ContainsKey(s.Tag));
        _carLive = State.Squads.Count(s => s.Kind == "car" && _live.ContainsKey(s.Tag));
    }

    static int SiteIndex(PopulationData data, string key)
    {
        if (string.IsNullOrEmpty(key)) return -1;
        for (int i = 0; i < data.Sites.Count; i++) if (SiteKey(data.Sites[i]) == key) return i;
        return -1;
    }

    // settlements a squad of faction f may walk to: its own (own=true) or any not hostile to it
    List<int> Settlements(PopulationData data, Census cen, int f, int except, bool own = false)
    {
        var list = new List<int>();
        for (int i = 0; i < cen.SiteOwner.Length; i++)
        {
            if (i == except || !Settlement(data.Sites[i].Town.Type)) continue;
            int o = cen.SiteOwner[i];
            if (own ? o != f : o >= 0 && o != f && data.Relations.IsHostile(f, o)) continue;
            list.Add(i);
        }
        return list;
    }

    readonly HashSet<int> _noGround = new();

    int PickHome(World world, PopulationData data, Census cen, int f)
    {
        var own = Settlements(data, cen, f, -1, own: true);
        own.RemoveAll(_noGround.Contains);
        if (own.Count == 0) return -1;
        return own[(int)(Kmm.Roll(world, 37, (ulong)(State.TrafficSeq + 1)) * own.Count) % own.Count];
    }

    bool SpawnTraffic(World world, PopulationSystem pop, Census cen, int f, string kind, int home, double day)
    {
        var data = pop.Data;
        var tpl = FactionTemplates.For(data, f, kind == "pat" ? "military" : "caravan");
        if (tpl.Count == 0) return false;
        State.TrafficSeq++;
        string tag = kind + State.TrafficSeq;
        string tid = tpl[(int)(Kmm.Roll(world, 41, (ulong)State.TrafficSeq) * tpl.Count) % tpl.Count];
        var at = PosOf(data.Sites[home]);
        float r = data.Sites[home].Town?.Radius ?? 1500f;
        var (goalPos, goalKey) = PickGoal(world, data, cen, f, kind, home, tag);
        long money = kind == "car" ? _cfg.CaravanMoney : 0; int men = kind == "pat" ? _cfg.PatrolMembers : _cfg.CaravanMembers;
        int pid = SpawnTagged(world, pop, f, tid, home, at, r * _cfg.HomeRingMin, r * _cfg.HomeRingMax, money, men, tag, goalPos, out var p, out bool held, out bool sent);
        // no walkable point inside (a town on a rock): the outskirts; none there either: the town sends no one this session
        if (pid < 0) pid = SpawnTagged(world, pop, f, tid, home, at, r, r * 2.5f, money, men, tag, goalPos, out p, out held, out sent);
        if (pid < 0 || p == null) { _noGround.Add(home); return false; }
        State.Squads.Add(new TrafficSquad { Tag = tag, Kind = kind, Faction = FId(data, f), Home = SiteKey(data.Sites[home]), Goal = goalKey });
        Kmm.Log(Id, $"acted traffic {tag} {FId(data, f)} spawn={pid} template={tid} size={p.Size} held={held} sent={sent} home={data.Sites[home].Record?.Name} " +
            $"to={(goalKey.Length > 0 ? data.Sites[SiteIndex(data, goalKey)].Record?.Name : "point")} spawnedDistToHome={Vector2.Distance(p.Position, at):0}");
        return true;
    }

    // Patrol: another own town of the faction, one of the 4 nearest; none: a point 1500-3000 from home. Caravan: a settlement not hostile
    // to the faction, one of the 4 nearest (Meitou's own roamers choose the same way, PopulationRoaming.cs:643-661).
    (Vector2 Pos, string Key) PickGoal(World world, PopulationData data, Census cen, int f, string kind, int from, string tag)
    {
        var fromPos = PosOf(data.Sites[from]);
        var list = kind == "pat" ? Settlements(data, cen, f, from, own: true) : Settlements(data, cen, f, from);
        if (list.Count == 0)
        {
            double a = Kmm.Roll(world, 43, Kmm.Hash(tag)) * Math.PI * 2;
            float d = 1500f + (float)Kmm.Roll(world, 47, Kmm.Hash(tag)) * 1500f;
            return (fromPos + new Vector2((float)Math.Cos(a), (float)Math.Sin(a)) * d, "");
        }
        list.Sort((x, y) => Vector2.DistanceSquared(fromPos, PosOf(data.Sites[x])).CompareTo(Vector2.DistanceSquared(fromPos, PosOf(data.Sites[y]))));
        int n = Math.Min(4, list.Count);
        int pick = list[(int)(Kmm.Roll(world, 53, Kmm.Hash(tag) ^ (ulong)world.Tick) * n) % n];
        return (PosOf(data.Sites[pick]), SiteKey(data.Sites[pick]));
    }

    void NextLeg(World world, PopulationSystem pop, Census cen, TrafficSquad sq, Platoon p, double day)
    {
        var data = pop.Data;
        int f = data.FactionIndex(sq.Faction);
        if (f < 0) return;
        int here = SiteIndex(data, sq.Goal);
        if (here < 0) here = SiteIndex(data, sq.Home);
        if (here < 0) return;
        // a patrol goes home when its faction lost every other town; a caravan to a town now hostile picks again
        var (pos, key) = PickGoal(world, data, cen, f, sq.Kind, here, sq.Tag + day.ToString("0.00"));
        bool sent = false;
        try
        {
            sent = PopulationSystem.SendPlatoon(world, p.Id, _c.Id, pos);
            if (_first.Add("leg")) Kmm.Log(Id, $"first next-leg SendPlatoon {(sent ? "ok" : "refused")} {sq.Tag}");
        }
        catch (Exception e) { if (_first.Add("legf")) Kmm.Log(Id, "first next-leg SendPlatoon failed: " + e.Message); return; }
        if (sent) sq.Goal = key;
    }
}
