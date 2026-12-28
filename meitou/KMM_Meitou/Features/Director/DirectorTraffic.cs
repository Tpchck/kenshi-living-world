using System.Numerics;
using Meitou.Data.Fcs;
using Meitou.Data.Gameplay;
using Meitou.Simulation;
using Meitou.Simulation.Ai;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Director;

/// <summary>
/// The people on the roads (pillars P1, P2): who lives out there and where he is from. Meitou keeps, moves, heals and fights every squad that
/// travels off screen, but a new game has none: only a save, a campaign or a code mod makes one (PopulationRoaming.cs "Pool"), and the wilds fill
/// only round the player. This keeps that population: patrols and caravans of the factions with towns by their strength, the best squads of
/// the richest, and the landless (bounty hunters, slave hunters, gangs) drawn from the regions' own spawn tables. A squad is spawned at home
/// and left to the engine, which walks it by its AI package: to the near towns and back, round its home, or on to the town it is bound for. A squad
/// that has stood long enough gets its travelling package or its next town, by the engine's own chooser. A lost squad is replaced later while its home stands. Tags: pat, car, eli, wil + number.
/// </summary>
sealed partial class DirectorSystem
{
    const string Patrol = "pat", Caravan = "car", Elite = "eli", Landless = "wil";
    static readonly string[] Kinds = { Patrol, Caravan, Elite, Landless };
    static readonly string[] CaravanCargos = { "food", "weapons", "armour", "contraband" };
    int _seeded, _lost, _refilled, _setOut, _arrived;
    readonly Dictionary<string, Platoon> _live = new();
    readonly HashSet<(int Site, string Kind)> _noGround = new();
    readonly Dictionary<string, (string Package, PlatoonJob Job)?> _roads = new(StringComparer.Ordinal);
    List<(int Faction, string Template, int Weight, List<int> Homes)>? _wilds;
    bool _walkLogged;

    static Vector2 PosOf(TownSite s) => new(s.Position.X, s.Position.Z);

    static string PickCargo(World world, string tag, bool relief)
    {
        if (relief) return "food";
        int idx = Math.Clamp((int)(Kmm.Roll(world, 53, Kmm.Hash(tag) ^ (ulong)(long)world.GameHours) * CaravanCargos.Length), 0, CaravanCargos.Length - 1);
        return CaravanCargos[idx];
    }

    void Traffic(World world, PopulationSystem pop, Census cen, double day)
    {
        if (!_cfg.Traffic) return;
        var data = pop.Data;
        int nf = data.Factions.Count;

        _live.Clear();   // by tag: platoon ids change at a load
        var sqByTag = new Dictionary<string, TrafficSquad>(State.Squads.Count, StringComparer.Ordinal);
        foreach (var s in State.Squads)
            if (!string.IsNullOrEmpty(s.Tag)) sqByTag[s.Tag] = s;
        var caravans = new List<DirectorFeature.CaravanRow>();
        foreach (var p in world.Platoons.All)
        {
            if (!p.Dead && p.ModTags.TryGetValue(_c.Id, out var t) && Kinds.Any(k => t.StartsWith(k, StringComparison.Ordinal)))
            {
                _live[t] = p;
                if (t.StartsWith(Caravan, StringComparison.Ordinal) && p.Faction >= 0 && p.Faction < nf && !data.IsPlayerFaction(world, p.Faction))
                {
                    string fn = data.FactionRecord(p.Faction).Name ?? FId(data, p.Faction);
                    string home = p.Origin >= 0 && p.Origin < data.Sites.Count ? (data.Sites[p.Origin].Record?.Name ?? "unknown") : "unknown";
                    string destTown = "";
                    string cargo = "";
                    if (sqByTag.TryGetValue(t, out var csq))
                    {
                        cargo = csq.Cargo ?? "";
                        if (csq.DestSite >= 0 && csq.DestSite < data.Sites.Count)
                            destTown = data.Sites[csq.DestSite].Record?.Name ?? "";
                    }
                    caravans.Add(new DirectorFeature.CaravanRow(t, p.Id, fn, p.Faction, home, p.Position.X, p.Position.Y, Math.Max(1, p.Size), destTown, cargo));
                }
            }
        }
        DirectorFeature.PublishCaravans(caravans.Count > 0 ? caravans.ToArray() : Array.Empty<DirectorFeature.CaravanRow>());

        foreach (var sq in State.Squads.ToList())
        {
            if (_live.TryGetValue(sq.Tag, out var lp))
            {
                sq.Missing = 0;
                if (sq.Kind == Caravan && sq.DestSite >= 0)
                {
                    if (sq.DestSite >= data.Sites.Count)
                    {
                        sq.DestSite = -1;
                    }
                    else if (Vector2.Distance(lp.Position, PosOf(data.Sites[sq.DestSite])) <= Math.Max(data.Sites[sq.DestSite].Town.Radius, 500f) + 150f)
                    {
                        string cargo = string.IsNullOrEmpty(sq.Cargo) ? "food" : sq.Cargo;
                        int men = Math.Max(1, lp.Size);
                        _arrived++;
                        KmmEvents.Publish(world, "caravan_arrived", lp.Faction, sq.DestSite, men, cargo);
                        Kmm.Log(Id, $"acted caravan_arrived faction={sq.Faction} caravan={sq.Tag} dest={sq.DestSite} ({data.Sites[sq.DestSite].Record?.Name}) cargo={cargo} men={men}");
                        sq.DestSite = -1;
                    }
                }
                continue;
            }
            if (++sq.Missing < 2) continue;
            State.Squads.Remove(sq);
            _lost++;
            double wait = sq.Kind == Elite ? _cfg.EliteRefillDays : _cfg.RefillDays;
            State.Lost.Add(new TrafficLost { Kind = sq.Kind, Faction = sq.Faction, Home = sq.Home,
                ReadyDay = day + wait + (Kmm.Roll(world, 29, (ulong)(State.TrafficSeq + _lost)) * 2 - 1) * _cfg.RefillJitterDays });
            Kmm.Log(Id, $"traffic lost {sq.Tag} {sq.Faction}: replaced after day {State.Lost[^1].ReadyDay:0.0} while its home stands");
            // v3.5 guerrilla logistics: losing a caravan during an active war campaign starves the besiegers
            if (sq.Kind == Caravan)
            {
                int f = data.FactionIndex(sq.Faction);
                if (f >= 0)
                {
                    int dest = sq.DestSite >= 0 && sq.DestSite < data.Sites.Count ? sq.DestSite : -1;
                    string cargo = string.IsNullOrEmpty(sq.Cargo) ? "goods" : sq.Cargo;
                    KmmEvents.Publish(world, "caravan_lost", f, dest, day, cargo);
                    Kmm.Log(Id, $"acted caravan_lost faction={sq.Faction} caravan={sq.Tag} dest={dest} cargo={cargo}");
                    if (State.Plans.Any(pl => pl.Faction == sq.Faction) || (WarOf(pop, f)?.Actives.Count ?? 0) > 0)
                    {
                        KmmEvents.Publish(world, "supply_cut", f, -1, day, sq.Tag);
                        Kmm.Log(Id, $"acted supply_cut faction={sq.Faction} caravan={sq.Tag} during active campaign");
                    }
                }
            }
        }
        // a faction driven from a town sends no one from it; the landless have no town to lose
        State.Lost.RemoveAll(l => { int f = data.FactionIndex(l.Faction); int h = SiteIndex(data, l.Home); return f < 0 || h < 0 || l.Kind != Landless && cen.SiteOwner[h] != f; });

        SetOut(world, data, day);
        var wants = Wants(world, pop, cen);
        int budget = _cfg.SeedPerHour, start = wants.Count > 0 ? (int)((long)Math.Floor(world.GameHours) % wants.Count) : 0;
        for (int i = 0; i < wants.Count && budget > 0; i++)
        {
            var (f, kind, n) = wants[(start + i) % wants.Count];
            string fid = FId(data, f), key = fid + "/" + kind;
            while (budget > 0)
            {
                int have = State.Squads.Count(s => s.Faction == fid && s.Kind == kind) + State.Lost.Count(l => l.Faction == fid && l.Kind == kind);
                var lost = State.Lost.FirstOrDefault(l => l.Faction == fid && l.Kind == kind && l.ReadyDay <= day);
                if (lost == null && (have >= n || State.Seeded.GetValueOrDefault(key) >= n)) break;
                if (!SpawnTraffic(world, pop, cen, f, kind, lost != null ? SiteIndex(data, lost.Home) : -1)) break;
                budget--;
                if (lost != null) { State.Lost.Remove(lost); _refilled++; }
                else { State.Seeded[key] = State.Seeded.GetValueOrDefault(key) + 1; _seeded++; }
            }
        }
    }

    /// <summary>How many squads of each kind every faction should have out: the landed by strength, the rich their best, the landless by the spawn tables.</summary>
    List<(int Faction, string Kind, int Count)> Wants(World world, PopulationSystem pop, Census cen)
    {
        var data = pop.Data;
        int nf = data.Factions.Count;
        var list = new List<(int, string, int)>();
        var patrols = new bool[nf];
        double sum = 0;
        for (int f = 0; f < nf; f++)
            if (patrols[f] = cen.Towns[f] > 0 && !data.Factions[f].NotReal && !string.Equals(FId(data, f), "nofac", StringComparison.OrdinalIgnoreCase) && !data.IsPlayerFaction(world, f) && Templates(pop, f, Patrol).Count > 0) sum += cen.Strength[f];
        if (!_walkLogged)
        {
            _walkLogged = true;
            var none = Enumerable.Range(0, nf).Where(f => cen.Towns[f] > 0 && !patrols[f] && !data.IsPlayerFaction(world, f)).ToList();
            Kmm.Log(Id, $"traffic: {patrols.Count(x => x)} landed factions have a patrol that walks; none for {none.Count}: " +
                string.Join("; ", none.Where(f => FactionTemplates.For(pop, f, "military").Count > 0).Select(f => data.Db.Find(FId(data, f))?.Name)));
        }
        for (int f = 0; f < nf && sum > 0; f++)
        {
            if (!patrols[f]) continue;
            int n = Math.Min(_cfg.FactionCap, Math.Max(1, (int)Math.Round(_cfg.WorldCap * cen.Strength[f] / sum)));
            int cars = n >= 3 && Templates(pop, f, Caravan).Count > 0 ? Math.Max(1, (int)Math.Round(n * _cfg.CaravanShare)) : 0;
            list.Add((f, Patrol, n - cars));
            if (cars > 0) list.Add((f, Caravan, cars));
        }
        var rich = Enumerable.Range(0, nf).Where(f => patrols[f] && (_wealth?.GetValueOrDefault(FId(data, f)) ?? 0) >= _cfg.EliteMinWealth)
            .OrderByDescending(f => _wealth![FId(data, f)]).ThenBy(f => f).ToList();
        for (int i = 0; i < rich.Count; i++) list.Add((rich[i], Elite, i < _cfg.EliteTopTwo ? 2 : 1));
        var wild = Wilds(world, pop, cen).GroupBy(w => w.Faction).Select(g => (F: g.Key, W: (double)g.Sum(x => x.Weight * x.Homes.Count))).OrderBy(x => x.F).ToList();
        double all = wild.Sum(x => x.W);
        if (all > 0)
        {
            foreach (var (f, w) in wild)
            {
                // less than one squad by weight: there or not by a roll of the world, the same all game
                double n = Math.Min(_cfg.LandlessFactionCap, _cfg.LandlessCap * w / all);
                int k = (int)n + ((Kmm.Hash(FId(data, f)) ^ (ulong)world.Seed) % 1000 / 1000.0 < n - (int)n ? 1 : 0);
                if (k > 0) list.Add((f, Landless, k));
            }
        }
        return list;
    }

    /// <summary>The landless factions' squads: every band the regions' spawn tables hold, with the sites of those regions as its homes.</summary>
    List<(int Faction, string Template, int Weight, List<int> Homes)> Wilds(World world, PopulationSystem pop, Census cen)
    {
        var data = pop.Data;
        if (_wilds == null)
        {
            _wilds = new();
            var byGroup = new Dictionary<string, List<int>>(StringComparer.Ordinal);
            for (int i = 0; i < data.Sites.Count; i++)
                if (data.BiomeGroupAt(PosOf(data.Sites[i])) is { } g) (byGroup.TryGetValue(g, out var l) ? l : byGroup[g] = new()).Add(i);
            foreach (var (g, homes) in byGroup.OrderBy(x => x.Key, StringComparer.Ordinal))
            {
                if (data.Db.Find(g) is not { } rec) continue;
                foreach (var l in BiomeGroupData.From(rec).HomelessSpawns)
                    if (l.V0 > 0 && FactionTemplates.Raiders(data, l.Id) is { } t && data.FactionIndex(t.Faction!) is >= 0 and var f && Walks(data, l.Id, t.Faction!))
                        _wilds.Add((f, l.Id, l.V0, homes));
            }
            Kmm.Log(Id, $"landless: {_wilds.Count} bands of {_wilds.Select(w => w.Faction).Distinct().Count()} factions in the tables of {byGroup.Count} regions");
        }
        return _wilds.Where(w => cen.Towns[w.Faction] == 0 && w.Faction != data.WildlifeFaction && !data.IsPlayerFaction(world, w.Faction)
            && FactionTemplates.Holds(pop, w.Template)).ToList();
    }

    const int TownToTown = 16;   // the package signal SIG_WANDERING_TOWN_TO_TOWN

    /// <summary>The package of the squad's own that moves it out of the world: the one it starts with, else its patrol or its wandering; null when it has none.</summary>
    (string Package, PlatoonJob Job)? Road(PopulationData data, string template, string faction)
    {
        string key = faction + "/" + template;
        if (_roads.TryGetValue(key, out var road)) return road;
        if (data.Db.Find(template) is not { } rec) return _roads[key] = null;
        var t = SquadTemplate.From(rec);
        var (first, job) = PlatoonJobs.For(data.Ai, t, faction);
        if (job is PlatoonJob.None or PlatoonJob.PatrolShortRange || job == PlatoonJob.TravelTarget && first?.Signal == TownToTown) return _roads[key] = (first?.Id ?? "", job);
        foreach (var p in data.Ai.Packages(t, faction, false))
            if (PlatoonJobs.JobOf(p.Package.Unloaded) is var j && (j == PlatoonJob.PatrolShortRange || j == PlatoonJob.TravelTarget && p.Package.Signal == TownToTown))
                return _roads[key] = (p.Package.Id, j);
        return _roads[key] = null;
    }

    bool Walks(PopulationData data, string template, string faction) => Road(data, template, faction) != null;

    /// <summary>The squads that stand: at a town they were bound for, or at home with a package that only goes home. After a rest they set out.</summary>
    void SetOut(World world, PopulationData data, double day)
    {
        foreach (var sq in State.Squads)
        {
            if (!_live.TryGetValue(sq.Tag, out var p) || p.Held || p.State != PlatoonState.Unloaded || p.Campaign != null || p.Captive) { sq.Rest = 0; continue; }
            bool bound = p.Job is PlatoonJob.TravelTarget or PlatoonJob.TravelTargetFast;
            int at = p.Target >= 0 ? p.Target : p.Origin;
            if (bound && at >= 0 && at < data.Sites.Count && Vector2.Distance(p.Position, PosOf(data.Sites[at])) > Math.Max(data.Sites[at].Town.Radius, 500f) + 100f || !bound && p.Job != PlatoonJob.GoHome) { sq.Rest = 0; continue; }
            if (++sq.Rest < _cfg.RestHours) continue;
            sq.Rest = 0;
            if (!bound && Road(data, p.TemplateId, sq.Faction) is { } road) { p.Package = road.Package; p.Job = road.Job; _setOut++; }
            if (p.Job != PlatoonJob.TravelTarget) continue;
            // Relief caravan: if a friendly town has an active Economy shortage, route this caravan directly there
            if (sq.Kind == Caravan && State.ShortageUntil.Count > 0)
            {
                int relief = PickReliefTown(data, p.Faction, p.Position, at, day);
                if (relief >= 0)
                {
                    p.Target = relief;
                    sq.DestSite = relief;
                    sq.Cargo = PickCargo(world, sq.Tag, relief: true);
                    _setOut++;
                    Kmm.Log(Id, $"acted relief_caravan {sq.Tag} ({sq.Faction}) -> {data.Sites[relief].Record?.Name} (shortage, cargo={sq.Cargo})");
                    continue;
                }
            }
            // Public player outpost visit: non-hostile caravans may detour to nearby Hamlets or Strongholds
            if (sq.Kind == Caravan && OutpostFeature.HasAnyPublicOutpost)
            {
                int playerFac = data.PlayerFactionOf(world);
                if (playerFac >= 0 && !data.Relations.IsHostile(p.Faction, playerFac))
                {
                    var roster = OutpostFeature.ReadRoster();
                    OutpostFeature.OutpostSnapshot? targetOp = null;
                    float bestD2 = 45000f * 45000f;
                    for (int i = 0; i < roster.Length; i++)
                    {
                        var op = roster[i];
                        if (!op.IsPublic || op.TierNum < 1) continue;
                        if (!float.IsFinite(op.X) || !float.IsFinite(op.Z)) continue;
                        float d2 = Vector2.DistanceSquared(p.Position, new Vector2(op.X, op.Z));
                        if (d2 <= 45000f * 45000f && (targetOp == null || d2 < bestD2))
                        {
                            bestD2 = d2;
                            targetOp = op;
                        }
                    }
                    if (targetOp != null)
                    {
                        double chance = targetOp.TierNum >= 2 ? 0.40 : 0.25;
                        if (Kmm.Roll(world, 59, Kmm.Hash(sq.Tag) ^ (ulong)(long)world.GameHours) < chance)
                        {
                            p.Target = -1;
                            p.Point = new Vector2(targetOp.X, targetOp.Z);
                            sq.DestSite = -1;
                            sq.Cargo = "food";
                            _setOut++;
                            Kmm.Log(Id, $"acted outpost_caravan {sq.Tag} ({sq.Faction}) -> player {targetOp.Tier.ToLowerInvariant()} '{targetOp.Name}' (cargo=food)");
                            continue;
                        }
                    }
                }
            }
            var next = data.TraderTown(p.Faction, p.Position, CampaignTown.OfSite(at), world.Buildings.Towns,
                (ulong)(Kmm.Roll(world, 43, Kmm.Hash(sq.Tag) ^ (ulong)(long)world.GameHours) * uint.MaxValue));
            if (next.Site >= 0)
            {
                p.Point = null;
                p.Target = next.Site;
                if (sq.Kind == Caravan)
                {
                    sq.DestSite = next.Site < data.Sites.Count && next.Site != at ? next.Site : -1;
                    sq.Cargo = PickCargo(world, sq.Tag, relief: false);
                }
                _setOut++;
            }
            else if (sq.Kind == Caravan && next.PlayerTown > 0 && world.Buildings.FindTown(next.PlayerTown) is { } pt)
            {
                p.Target = -1;
                sq.DestSite = -1;
                sq.Cargo = PickCargo(world, sq.Tag, relief: false);
                p.Point = new Vector2(pt.Position.X, pt.Position.Z);
                _setOut++;
                Kmm.Log(Id, $"acted outpost_caravan {sq.Tag} ({sq.Faction}) -> player outpost '{pt.Name}'");
            }
        }
    }

    int PickReliefTown(PopulationData data, int faction, Vector2 pos, int excludeSite, double day)
    {
        int best = -1;
        float bestD2 = 60000f * 60000f;
        var rel = data.Relations;
        foreach (var kv in State.ShortageUntil)
        {
            int s = kv.Key;
            if (kv.Value <= day || s == excludeSite || s < 0 || s >= data.Sites.Count) continue;
            int owner = data.FactionOfSite(s);
            if (owner < 0 || rel.IsHostile(faction, owner)) continue;
            float d2 = Vector2.DistanceSquared(pos, PosOf(data.Sites[s]));
            if (d2 < bestD2) { bestD2 = d2; best = s; }
        }
        return best;
    }

    List<string> Templates(PopulationSystem pop, int f, string kind)
    {
        string fid = FId(pop.Data, f);
        if (kind == Elite && _cfg.EliteUnits.TryGetValue(fid, out var unit) && pop.Data.Db.Find(unit) != null && FactionTemplates.Holds(pop, unit)) return new() { unit };
        return FactionTemplates.For(pop, f, kind == Caravan ? "caravan" : "military").Where(t => Walks(pop.Data, t, fid)).ToList();
    }

    static int SiteIndex(PopulationData data, string key)
    {
        if (string.IsNullOrEmpty(key)) return -1;
        for (int i = 0; i < data.Sites.Count; i++) if (SiteKey(data.Sites[i]) == key) return i;
        return -1;
    }

    T? Draw<T>(World world, ulong salt, List<T> from) => from.Count == 0 ? default : from[(int)(Kmm.Roll(world, salt, (ulong)State.TrafficSeq) * from.Count) % from.Count];

    bool SpawnTraffic(World world, PopulationSystem pop, Census cen, int f, string kind, int home)
    {
        var data = pop.Data;
        State.TrafficSeq++;
        string tag = kind + State.TrafficSeq;
        string? tid;
        if (kind == Landless)
        {
            var own = Wilds(world, pop, cen).Where(w => w.Faction == f).SelectMany(w => Enumerable.Repeat(w, Math.Min(w.Weight, 50))).ToList();
            if (own.Count == 0) return false;
            var band = Draw(world, 41, own);
            tid = band.Template;
            if (home < 0) home = Draw(world, 37, band.Homes.Where(h => !_noGround.Contains((h, kind))).Select(h => (int?)h).ToList()) ?? -1;
        }
        else
        {
            tid = Draw(world, 41, Templates(pop, f, kind));
            var own = Enumerable.Range(0, cen.SiteOwner.Length)
                .Where(i => cen.SiteOwner[i] == f && !_noGround.Contains((i, kind))).ToList();
            if (own.Any(i => Settlement(data.Sites[i].Town.Type))) own.RemoveAll(i => !Settlement(data.Sites[i].Town.Type));   // some have only camps
            // the best men stand by the strongest town, the rest come from any
            if (home < 0 && own.Count > 0)
                home = kind == Elite ? own.OrderByDescending(i => TownFacts.Garrison(data, i)).ThenBy(i => i).First()
                    : Draw(world, 37, own);
        }
        if (tid == null || home < 0) return false;
        var at = PosOf(data.Sites[home]);
        float rawR = data.Sites[home].Town.Radius;
        float r = Math.Max(rawR, 500f);
        long money = kind == Caravan ? _cfg.CaravanMoney : 0;
        // townsmen set out from their streets (tiny sites or towns on a rock: from the outskirts), the landless are met in the wilds
        int pid = -1;
        Platoon? p = null;
        if (kind != Landless && rawR >= 250f)
        {
            // Inner-ring misses fall back to the outer ring, so only count/log real failures if the outer ring also fails.
            try
            {
                pid = pop.SpawnPlatoon(world, f, tid, home, at, r * 0.3f, r * 0.9f, money, 0);
                if (_first.Add("spawn")) Kmm.Log(Id, $"first SpawnPlatoon {(pid >= 0 ? "ok" : "returned -1")} template={tid}");
            }
            catch (Exception e) { if (_first.Add("spawnf")) Kmm.Log(Id, "first SpawnPlatoon failed: " + e.Message); pid = -1; }
            if (pid >= 0)
            {
                p = world.Platoons.Find(pid);
                if (p != null) p.ModTags[_c.Id] = tag;
                else pid = -1;
            }
        }
        if (pid < 0) pid = SpawnTagged(world, pop, f, tid, home, at, r * 1.2f, r * 1.2f + 4000f, money, 0, tag, out p);
        if (pid < 0 || p == null) { _noGround.Add((home, kind)); return false; }
        if (Road(data, tid, FId(data, f)) is { } road && road.Job != p.Job) { p.Package = road.Package; p.Job = road.Job; }
        var sq = new TrafficSquad { Tag = tag, Kind = kind, Faction = FId(data, f), Home = SiteKey(data.Sites[home]) };
        if (kind == Caravan)
        {
            sq.Cargo = PickCargo(world, tag, relief: false);
            if (p.Target >= 0 && p.Target < data.Sites.Count && p.Target != home)
                sq.DestSite = p.Target;
        }
        State.Squads.Add(sq);
        Kmm.Log(Id, $"acted traffic {tag} {FId(data, f)} ({data.Db.Find(FId(data, f))?.Name}) platoon {pid} template={tid} ({data.Db.Find(tid)?.Name}) men={p.Size} job={p.Job} home={data.Sites[home].Record?.Name}");
        return true;
    }

    /// <summary>For the daily line: the squads out by kind, and how far from home they are (they walk, or the mean stays at the gates).</summary>
    string TrafficLine(PopulationData data)
    {
        var by = Kinds.Select(k => $"{k}={State.Squads.Count(s => s.Kind == k && _live.ContainsKey(s.Tag))}");
        var far = State.Squads.Where(s => _live.ContainsKey(s.Tag) && SiteIndex(data, s.Home) >= 0)
            .Select(s => Vector2.Distance(_live[s.Tag].Position, PosOf(data.Sites[SiteIndex(data, s.Home)]))).ToList();
        int arrived = _arrived;
        _arrived = 0;
        return $"traffic {string.Join(" ", by)} seeded={_seeded} lost={_lost} refilled={_refilled} set_out={_setOut} from_home={(far.Count > 0 ? far.Average() : 0):0} away={far.Count(d => d > 5000)} spawn_fail={_spawnFail} car_arrived={arrived}";
    }
}
