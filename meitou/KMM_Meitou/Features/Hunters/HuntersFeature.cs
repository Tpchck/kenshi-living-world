using System.Numerics;
using Kmm.Meitou.Features.Reputation;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Ai;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// hunters (P2, docs/modules/meitou/hunters.md): outside the walls the weak are prey. Once per game hour the bands already in the world look
/// for a hostile squad in reach that is wounded, alone, loaded or rich, by one rule for every squad, the player's included. A band far
/// away is sent to it (HoldPlatoon, SendPlatoon; the engine's off-screen fight settles the meeting), a band in the world gets the
/// engine's own contract on it. Nothing is spawned: who hunts in a region is who lives there (the director's landless, the engine's wild squads).
/// </summary>
public sealed class HuntersFeature : IKmmFeature
{
    public string Id => "hunters";
    internal sealed record HuntLine(float FromX, float FromZ, float ToX, float ToZ, bool OnPlayer);
    internal sealed record HuntDossierRow(string HunterFaction, string PreyLabel, bool OnPlayer);
    static volatile HuntLine[] _lines = Array.Empty<HuntLine>();
    static volatile HuntDossierRow[] _dossier = Array.Empty<HuntDossierRow>();
    internal static HuntLine[] ReadLines() => _lines;
    internal static void PublishLines(HuntLine[] lines) => _lines = lines;
    internal static HuntDossierRow[] ReadDossier() => _dossier;
    internal static void PublishDossier(HuntDossierRow[] rows) => _dossier = rows;
    public void Register(ModContext c) => c.AddSystem("kmm.hunters", _ => new HuntersSystem(), SystemAnchor.End);
}

sealed class HuntersConfig
{
    public float hunt_reach = 12000;
    public double hunt_hours = 10, prey_min_score = 0.45;
    public float contract_hours = 6;
    public string contract_package = "2957-gamedata.base";   // "Assault target squad"
    public int max_hunts_per_hour = 4;
    public Weights weights = new();
    public float load_ref_kg = 60;
    public double money_ref = 20000;
    public sealed class Weights { public double wounded = 1.5, alone = 1.0, load = 1.0, money = 0.5; }
}

sealed class HuntersState { }

sealed class HuntersSystem : KmmStateSystem<HuntersState>, ITickSystem, IModSaveData, IWorldReady, IStateHashed
{
    const string Id = "hunters";
    readonly HuntersConfig _cfg = Kmm.Config<HuntersConfig>(Id);
    readonly HashSet<string> _first = new();
    /// <summary>Hunting platoon to its prey; not saved (ids do not cross a load): the mark on the platoon releases it after one.</summary>
    readonly Dictionary<int, Hunt> _hunts = new();
    int _lastHour = int.MinValue, _lastDay = int.MinValue;
    int _prey, _preyPlayer, _sent, _contracts, _noHunter, _noHunterHostile, _noHunterSize, _noHunterRange, _done, _failed;

    sealed class Hunt { public double Until; public int Platoon = -1, Squad = -1; }
    sealed record Prey(int Faction, Vector2 Pos, double Score, int Men, int Squad, CharacterId Leader, int Platoon, bool Player);

    static string ModId => Kmm.Context.Id;
    static string Mark => ModId + ".hunt";

    void First(string call, bool ok)
    {
        if (_first.Add(call + ok)) Kmm.Log(Id, $"first {call} {(ok ? "ok" : "refused")}");
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int hour = (int)Math.Floor(world.GameHours);
        if (hour == _lastHour) return;
        bool fresh = _lastHour == int.MinValue;
        _lastHour = hour;
        int day = hour / 24;
        if (day != _lastDay)
        {
            if (_lastDay != int.MinValue)
                Kmm.Log(Id, $"day {_lastDay}: prey={_prey} prey_player={_preyPlayer} sent={_sent} contracts={_contracts} no_hunter={_noHunter} (hostile={_noHunterHostile} size={_noHunterSize} range={_noHunterRange}) done={_done} failed={_failed} live={_hunts.Count}");
            _prey = _preyPlayer = _sent = _contracts = _noHunter = _noHunterHostile = _noHunterSize = _noHunterRange = _done = _failed = 0;
            _lastDay = day;
        }
        if (world.SystemOf<PopulationSystem>() is not { } pop) return;
        try
        {
            if (fresh) foreach (var p in world.Platoons.All.Where(p => p.ModTags.ContainsKey(Mark)).ToList()) Release(world, p);
            Follow(world);
            Pair(world, pop);
            PublishMapLines(world, pop.Data);
        }
        catch (Exception e) { _failed++; Kmm.Log(Id, "step failed: " + e); }
    }

    void Release(World world, Platoon p)
    {
        SetSneak(world, p.SquadId, false);
        if (p.HoldOwner == ModId) PopulationSystem.HoldPlatoon(world, p.Id, ModId, false);
        p.ModTags.Remove(Mark);
    }

    void SetSneak(World world, int squadId, bool on)
    {
        if (squadId < 0 || world.Squads.Find(squadId) is not { Dead: false } sq) return;
        bool any = false;
        foreach (var id in sq.Members)
            if (world.Characters.TryResolveNext(id, out int s) && world.Characters.Cold(s) is { } c && c.ContestedSneak != on)
            {
                c.ContestedSneak = on;
                any = true;
            }
        if (on && any) First("ContestedSneak", true);
    }

    static readonly Vector4 ColHunterName = new(1.0f, 0.54f, 0.18f, 1f);
    static readonly Vector4 ColHunterSub = new(1.0f, 0.44f, 0.14f, 1f);

    public void Ready(World world, bool fromSave)
    {
        _hunts.Clear();
        _lastHour = int.MinValue;
        _lastDay = int.MinValue;
        _prey = _preyPlayer = _sent = _contracts = _noHunter = _noHunterHostile = _noHunterSize = _noHunterRange = _done = _failed = 0;
        _first.Clear();
        HuntersFeature.PublishLines(Array.Empty<HuntersFeature.HuntLine>());
        HuntersFeature.PublishDossier(Array.Empty<HuntersFeature.HuntDossierRow>());
        KmmNameTags.PublishHunters(new());
    }

    void PublishMapLines(World world, PopulationData data)
    {
        if (_hunts.Count == 0)
        {
            if (HuntersFeature.ReadLines().Length != 0) HuntersFeature.PublishLines(Array.Empty<HuntersFeature.HuntLine>());
            if (HuntersFeature.ReadDossier().Length != 0) HuntersFeature.PublishDossier(Array.Empty<HuntersFeature.HuntDossierRow>());
            KmmNameTags.PublishHunters(new());
            return;
        }
        var list = new List<HuntersFeature.HuntLine>(Math.Min(6, _hunts.Count));
        var dossier = new List<HuntersFeature.HuntDossierRow>(Math.Min(8, _hunts.Count));
        var tags = new Dictionary<CharacterId, KmmNameTags.CharacterTag>();
        var chars = world.Characters;
        foreach (var (id, hunt) in _hunts)
        {
            var h = world.Platoons.Find(id);
            if (h is not { Dead: false }) continue;
            float tx = float.NaN, tz = float.NaN;
            bool onPlayer = false;
            string preyLabel = "Rival band";
            if (hunt.Squad >= 0 && world.Squads.Find(hunt.Squad) is { Dead: false } sq && !sq.Leader.IsNone && chars.TryResolveNext(sq.Leader, out int lSlot))
            {
                var p = chars.Previous[lSlot].Position;
                tx = p.X; tz = p.Z;
                onPlayer = sq.Faction >= 0 && data.IsPlayerFaction(world, sq.Faction);
                preyLabel = onPlayer ? "YOUR SQUAD" : (sq.Faction >= 0 && sq.Faction < data.Factions.Count ? data.FactionRecord(sq.Faction).Name : "Squad");
            }
            else if (hunt.Platoon >= 0 && world.Platoons.Find(hunt.Platoon) is { Dead: false } tp)
            {
                tx = tp.Position.X; tz = tp.Position.Y;
                onPlayer = tp.Faction >= 0 && data.IsPlayerFaction(world, tp.Faction);
                preyLabel = onPlayer ? "YOUR SQUAD" : (tp.Faction >= 0 && tp.Faction < data.Factions.Count ? data.FactionRecord(tp.Faction).Name : "Platoon");
            }
            if (dossier.Count < 8)
            {
                string hunterName = h.Faction >= 0 && h.Faction < data.Factions.Count ? data.FactionRecord(h.Faction).Name : "Raiders";
                dossier.Add(new HuntersFeature.HuntDossierRow(hunterName, preyLabel, onPlayer));
            }
            if (onPlayer && h.State == PlatoonState.Loaded && h.SquadId >= 0 && world.Squads.Find(h.SquadId) is { Dead: false } hsq
                && !hsq.Leader.IsNone && chars.IsAlive(hsq.Leader))
            {
                tags[hsq.Leader] = new KmmNameTags.CharacterTag(
                    ForceVisible: true,
                    NameColour: ColHunterName,
                    Subtitle: "STALKING HUNTER",
                    SubtitleColour: ColHunterSub);
            }
            if (list.Count < 6 && float.IsFinite(h.Position.X) && float.IsFinite(h.Position.Y) && float.IsFinite(tx) && float.IsFinite(tz))
                list.Add(new HuntersFeature.HuntLine(h.Position.X, h.Position.Y, tx, tz, onPlayer));
        }
        HuntersFeature.PublishLines(list.Count > 0 ? list.ToArray() : Array.Empty<HuntersFeature.HuntLine>());
        HuntersFeature.PublishDossier(dossier.Count > 0 ? dossier.ToArray() : Array.Empty<HuntersFeature.HuntDossierRow>());
        KmmNameTags.PublishHunters(tags);
    }

    // The hunts under way: after the prey as it moves, until it is gone or the time is up.
    void Follow(World world)
    {
        foreach (var (id, hunt) in _hunts.ToList())
        {
            var h = world.Platoons.Find(id);
            var prey = hunt.Platoon >= 0 ? world.Platoons.Find(hunt.Platoon) : null;
            bool gone = hunt.Squad >= 0 ? world.Squads.Find(hunt.Squad) is not { Dead: false } : prey is not { Dead: false };
            if (h is { Dead: false } && !gone && world.GameHours < hunt.Until)
            {
                SetSneak(world, h.SquadId, true);
                if (h.HoldOwner == ModId && prey != null) PopulationSystem.SendPlatoon(world, id, ModId, prey.Position);
                continue;
            }
            _hunts.Remove(id); _done++;
            if (h != null) Release(world, h);
        }
    }

    void Pair(World world, PopulationSystem pop)
    {
        var data = pop.Data;
        var prey = Census(world, data);
        _prey += prey.Count; _preyPlayer += prey.Count(p => p.Player);
        if (prey.Count == 0) return;
        var bands = world.Platoons.All.Where(p => p is { Pinned: false, Campaign: null, Dead: false, Imprisoned: false, Captive: false, Held: false }
            && p.Faction >= 0 && !data.IsPlayerFaction(world, p.Faction) && !_hunts.ContainsKey(p.Id) && FactionTemplates.Band(data, p.TemplateId)
            && (p.SquadId < 0 || world.Squads.Find(p.SquadId)?.Ai?.Contract is null)).OrderBy(p => p.Id).ToList();
        var hunted = _hunts.Values.Select(h => (h.Squad, h.Platoon)).ToHashSet();
        int budget = _cfg.max_hunts_per_hour;
        foreach (var t in prey.OrderByDescending(p => p.Score).ThenBy(p => p.Squad).ThenBy(p => p.Platoon))
        {
            if (budget <= 0) break;
            if (hunted.Contains((t.Squad, t.Platoon))) continue;
            bool anyHostile = false, anySize = false;
            Platoon? h = null;
            float bestD2 = float.MaxValue;
            float reach2 = _cfg.hunt_reach * _cfg.hunt_reach;
            foreach (var b in bands)
            {
                if (b.Id == t.Platoon) continue;
                if (!data.Relations.IsHostile(b.Faction, t.Faction)) continue;
                anyHostile = true;
                if (b.Size <= t.Men) continue;
                anySize = true;
                float d2 = Vector2.DistanceSquared(b.Position, t.Pos);
                if (d2 <= reach2 && d2 < bestD2) { bestD2 = d2; h = b; }
            }
            if (h == null)
            {
                _noHunter++;
                if (!anyHostile) _noHunterHostile++;
                else if (!anySize) _noHunterSize++;
                else _noHunterRange++;
                continue;
            }
            if (!Start(world, data, h, t)) { _failed++; continue; }
            bands.Remove(h); budget--;
        }
    }

    /// <summary>Every squad outside the walls, weighed by what shows: wounds, numbers, load and purse; far away only numbers and purse are known.</summary>
    List<Prey> Census(World world, PopulationData data)
    {
        var list = new List<Prey>();
        var w = _cfg.weights;
        var chars = world.Characters;
        bool Outside(Vector2 at) => data.TownAt(new Vector3(at.X, 0, at.Y)) < 0;   // inside, the town keeps order (P5)

        bool playerOutlaw = ReputationFeature.ReadStandings().Any(x => !x.IsGood);
        foreach (var s in world.Squads.All.OrderBy(x => x.Id))
        {
            if (s.Dead || s.TownOwn || s.Wild || s.Faction < 0 || s.Faction == data.WildlifeFaction || s.Leader.IsNone) continue;
            int men = 0; double blood = 100, kg = 0;
            foreach (var id in s.Members)
            {
                if (!chars.TryResolveNext(id, out int mSlot)) continue;
                men++;
                blood = Math.Min(blood, chars.Previous[mSlot].Health);
                kg += chars.Cold(mSlot)?.Inventory?.ContentWeight() ?? 0;
            }
            if (men == 0 || !chars.TryResolveNext(s.Leader, out int leaderSlot)) continue;
            bool isPlayer = data.IsPlayerFaction(world, s.Faction);
            var at = chars.Previous[leaderSlot].Position; var pos = new Vector2(at.X, at.Z);
            double wSum = w.wounded + w.alone + w.load + w.money;
            if (wSum <= 0) continue;
            double score = (w.wounded * Math.Clamp(1 - blood / 100, 0, 1) + w.alone / men + w.load * Math.Clamp(kg / men / Math.Max(1f, _cfg.load_ref_kg), 0, 1)
                + w.money * Math.Clamp(s.Money / Math.Max(1.0, _cfg.money_ref), 0, 1)) / wSum;
            if (isPlayer && playerOutlaw) score = Math.Min(1.0, score + 0.25);
            if (score >= _cfg.prey_min_score && Outside(pos)) list.Add(new Prey(s.Faction, pos, score, men, s.Id, s.Leader, s.PlatoonId, isPlayer));
        }
        double wOff = w.alone + w.money;
        if (wOff > 0)
        {
            foreach (var p in world.Platoons.All.OrderBy(x => x.Id))
            {
                if (p.State != PlatoonState.Unloaded || p.Pinned || p.Dead || p.Captive || p.Imprisoned || p.Wild || p.Campaign != null || p.Faction < 0 || p.Faction == data.WildlifeFaction) continue;
                double score = (w.alone / Math.Max(p.Size, 1) + w.money * Math.Clamp(p.Money / Math.Max(1.0, _cfg.money_ref), 0, 1)) / wOff;
                if (score >= _cfg.prey_min_score && Outside(p.Position)) list.Add(new Prey(p.Faction, p.Position, score, Math.Max(p.Size, 1), -1, CharacterId.None, p.Id, data.IsPlayerFaction(world, p.Faction)));
            }
        }
        return list;
    }

    bool Start(World world, PopulationData data, Platoon h, Prey t)
    {
        bool contract = h.State == PlatoonState.Loaded && h.SquadId >= 0 && t.Squad >= 0;
        if (contract)
        {
            if (world.Squads.Find(h.SquadId)?.Ai?.Contract is not null) return false;
            SetSneak(world, h.SquadId, true);
            world.Commands.Enqueue(new StartContract(h.SquadId, _cfg.contract_package, _cfg.contract_hours, t.Leader) { AnyRange = true, Tick = world.Tick + 1 });
            First("StartContract", true);
            _contracts++;
        }
        else
        {
            if (h.State != PlatoonState.Unloaded) return false;
            bool ok = PopulationSystem.HoldPlatoon(world, h.Id, ModId, true);
            if (ok) h.ModTags[Mark] = "1";
            ok = ok && (t.Squad >= 0 ? PopulationSystem.SendPlatoon(world, h.Id, ModId, t.Leader) : PopulationSystem.SendPlatoon(world, h.Id, ModId, t.Pos));
            First("SendPlatoon", ok);
            if (!ok) { Release(world, h); return false; }
            _sent++;
        }
        _hunts[h.Id] = new Hunt { Until = world.GameHours + (contract ? _cfg.contract_hours : _cfg.hunt_hours), Squad = t.Squad, Platoon = t.Squad >= 0 ? -1 : t.Platoon };
        string hName = data.Db.Find(h.TemplateId)?.Name ?? "Raiders";
        if (t.Player)
            KmmEvents.Publish(world, "hunter_dispatched", h.Faction, h.Id, h.Size, hName);
        Kmm.Log(Id, $"acted {(contract ? "contract" : "hunt")} platoon {h.Id} ({hName}, {h.Size} men) after {(t.Squad >= 0 ? "squad " + t.Squad : "platoon " + t.Platoon)} " +
            $"of {data.FactionId(t.Faction)} ({t.Men} men) score {t.Score:0.00} player={t.Player} dist {Vector2.Distance(h.Position, t.Pos):0}");
        return true;
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(0); // HuntersState holds no persistent fields (active hunts are tagged on platoons)
    }
}
