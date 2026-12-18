using System.Numerics;
using System.Text.Json;
using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// racket (P1, P4; docs/modules/meitou/racket.md): gangs live off small towns. A gang's own band near a small town of others goes there
/// for protection money (the engine's racket only asks the player). Paid: cats move from the town's purses into the band's, and whoever
/// beats the band has them. Refused: relations fall and the gang's own raid campaign is asked for, which the siege feature follows.
/// </summary>
public sealed class RacketFeature : IKmmFeature
{
    public string Id => "racket";
    public void Register(ModContext c) => c.AddSystem("kmm.racket", _ => new RacketSystem(), SystemAnchor.End);
}

sealed class RacketConfig
{
    public double first_day = 2, collect_cooldown_days = 6, town_cooldown_days = 12, collect_hours = 36;
    public float small_town_radius = 2200, reach = 30000, arrive_radius = 700;
    public double take_share = 0.15, take_max = 6000, take_min = 200, pay_chance = 0.6, pay_chance_hostile = 0.2;
    public float refuse_delta = -12;
}

public sealed class RState
{
    public Dictionary<string, double> NextCollect = new();   // gang -> day of its next round
    public Dictionary<string, double> TownTaxed = new();     // town key -> day of the last visit
    public int Roll;
}

sealed class RacketSystem : KmmStateSystem<RState>, ITickSystem, IModSaveData
{
    const string Id = "racket";
    readonly RacketConfig _cfg = Kmm.Config<RacketConfig>(Id);
    readonly HashSet<string> _first = new();
    Dictionary<string, int>? _gangs;                 // gang faction id -> index
    readonly Dictionary<string, List<string>> _raids = new();
    int _lastHour = int.MinValue, _lastDay = int.MinValue;
    int _rounds, _noBand, _arrived, _late, _paid, _broke, _refused, _raidsAsked;
    long _cats;

    static string ModId => Kmm.Context.Id;
    /// <summary>The collector's mark: "town key|hour it gives up"; hold, goal and mark are saved with the platoon.</summary>
    static string Mark => ModId + ".racket";

    void First(string call, bool ok)
    {
        if (_first.Add(call + ok)) Kmm.Log(Id, $"first {call} {(ok ? "ok" : "refused")}");
    }

    Dictionary<string, int> Gangs(PopulationData data)
    {
        if (_gangs != null) return _gangs;
        _gangs = new(StringComparer.Ordinal);
        try
        {
            if (Kmm.DataFile("gang_fates.json") is { } p)
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(p));
                foreach (var g in doc.RootElement.GetProperty("gangs").EnumerateObject())
                    if (g.Value.TryGetProperty("level", out var lv) && lv.GetString() == "gang" && data.FactionIndex(g.Name) is >= 0 and var i) _gangs[g.Name] = i;
            }
            if (Kmm.DataFile("campaigns.json") is { } q)
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(q));
                foreach (var f in doc.RootElement.GetProperty("factions").EnumerateObject())
                    if (f.Value.TryGetProperty("raid", out var arr)) _raids[f.Name] = arr.EnumerateArray().Select(x => x.GetString()!).ToList();
            }
        }
        catch (Exception e) { Kmm.Log(Id, "data read failed: " + e.Message); }
        Kmm.Log(Id, $"data gangs={_gangs.Count} with a raid={_gangs.Keys.Count(_raids.ContainsKey)}");
        return _gangs;
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int hour = (int)Math.Floor(world.GameHours);
        if (hour == _lastHour) return;
        _lastHour = hour;
        int day = hour / 24;
        if (day != _lastDay)
        {
            if (_lastDay != int.MinValue)
                Kmm.Log(Id, $"day {_lastDay}: rounds={_rounds} no_band={_noBand} arrived={_arrived} late={_late} paid={_paid} cats={_cats} broke={_broke} refused={_refused} raids_asked={_raidsAsked} " +
                    $"on_the_way={world.Platoons.All.Count(p => p.ModTags.ContainsKey(Mark))}");
            _rounds = _noBand = _arrived = _late = _paid = _broke = _refused = _raidsAsked = 0; _cats = 0;
            _lastDay = day;
        }
        if (world.SystemOf<PopulationSystem>() is not { } pop) return;
        try { Arrivals(world, pop); Rounds(world, pop); }
        catch (Exception e) { Kmm.Log(Id, "step failed: " + e); }
    }

    static string SiteKey(TownSite s) => !string.IsNullOrEmpty(s.InstanceId) ? s.InstanceId : (s.Record?.Id ?? s.Index.ToString());
    static Vector2 PosOf(TownSite s) => new(s.Position.X, s.Position.Z);

    void Arrivals(World world, PopulationSystem pop)
    {
        var data = pop.Data;
        foreach (var p in world.Platoons.All.Where(p => p.ModTags.ContainsKey(Mark)).OrderBy(p => p.Id).ToList())
        {
            int cut = p.ModTags[Mark].LastIndexOf('|');
            string key = p.ModTags[Mark][..cut];
            double due = double.Parse(p.ModTags[Mark][(cut + 1)..], System.Globalization.CultureInfo.InvariantCulture);
            int s = -1;
            for (int i = 0; i < data.Sites.Count && s < 0; i++) if (SiteKey(data.Sites[i]) == key) s = i;
            bool there = s >= 0 && !p.Dead && Vector2.Distance(p.Position, PosOf(data.Sites[s])) <= _cfg.arrive_radius + (data.Sites[s].Town?.Radius ?? 0);
            if (!there && s >= 0 && !p.Dead && world.GameHours < due) continue;
            if (there) { _arrived++; Settle(world, pop, p, s); } else _late++;
            PopulationSystem.HoldPlatoon(world, p.Id, ModId, false);
            p.ModTags.Remove(Mark);
        }
    }

    // A gang whose turn it is sends its band nearest to a small town it has not asked lately.
    void Rounds(World world, PopulationSystem pop)
    {
        var data = pop.Data;
        double day = world.GameHours / 24.0;
        if (day < _cfg.first_day) return;
        foreach (var (fid, gi) in Gangs(data).OrderBy(g => g.Key, StringComparer.Ordinal))
        {
            if (day < State.NextCollect.GetValueOrDefault(fid)) continue;
            var bands = world.Platoons.All.Where(p => p.Faction == gi && p is { State: PlatoonState.Unloaded, Pinned: false, Campaign: null, Dead: false, Imprisoned: false, Captive: false, Held: false }
                && FactionTemplates.Band(data, p.TemplateId)).OrderBy(p => p.Id).ToList();
            if (bands.Count == 0) { _noBand++; State.NextCollect[fid] = day + 1; continue; }
            Platoon? band = null; int town = -1; float best = _cfg.reach;
            for (int s = 0; s < data.Sites.Count; s++)
            {
                var site = data.Sites[s];
                if (site.Town is not { Type: TownType.Town or TownType.Village or TownType.Outpost } t || t.Radius > _cfg.small_town_radius) continue;
                int owner = CampaignTown.OfSite(s).Owner(world, data);
                if (owner < 0 || owner == gi || _gangs!.ContainsValue(owner) || data.IsPlayerFaction(world, owner) || data.Relations.IsAlly(gi, owner)) continue;
                if (State.TownTaxed.TryGetValue(SiteKey(site), out var last) && day - last < _cfg.town_cooldown_days) continue;
                foreach (var b in bands)
                    if (Vector2.Distance(b.Position, PosOf(site)) is var d && d < best) { best = d; band = b; town = s; }
            }
            State.NextCollect[fid] = day + _cfg.collect_cooldown_days;
            if (band == null) continue;
            bool ok = PopulationSystem.HoldPlatoon(world, band.Id, ModId, true) && PopulationSystem.SendPlatoon(world, band.Id, ModId, PosOf(data.Sites[town]));
            First("SendPlatoon", ok);
            if (!ok) { PopulationSystem.HoldPlatoon(world, band.Id, ModId, false); continue; }
            band.ModTags[Mark] = SiteKey(data.Sites[town]) + "|" + (world.GameHours + _cfg.collect_hours).ToString("0.0", System.Globalization.CultureInfo.InvariantCulture);
            _rounds++;
            Kmm.Log(Id, $"acted round gang {data.Db.Find(fid)?.Name} platoon {band.Id} ({band.Size} men) -> {data.Sites[town].Record?.Name} of {data.Db.Find(data.FactionId(CampaignTown.OfSite(town).Owner(world, data)) ?? "")?.Name} dist {best:0}");
        }
    }

    void Settle(World world, PopulationSystem pop, Platoon band, int site)
    {
        var data = pop.Data;
        int gi = band.Faction, owner = CampaignTown.OfSite(site).Owner(world, data);
        if (owner < 0 || owner == gi) return;
        string gang = data.FactionId(gi) ?? "", town = data.Sites[site].Record?.Name ?? "?";
        State.TownTaxed[SiteKey(data.Sites[site])] = world.GameHours / 24.0;
        double chance = data.Relations.IsHostile(gi, owner) ? _cfg.pay_chance_hostile : _cfg.pay_chance;
        bool pays = Kmm.Roll(world, 43, (ulong)State.Roll++) < chance;

        // the purses the town has in the world: its traders' and its people's. A town nobody has loaded has none yet:
        // it agrees, the band leaves with nothing, no cats are made out of air
        var shops = world.Squads.All.Where(s => s.Shop != null && s.Town == site && s.Money > 0 && world.Players.Of(s.Faction) == null).ToList();
        var folk = world.Platoons.All.Where(p => p.Origin == site && p.Faction == owner && p.State != PlatoonState.Loaded && p.Money > 0 && !p.Dead).ToList();
        long total = shops.Sum(s => (long)s.Money) + folk.Sum(p => (long)p.Money);
        long take = (long)Math.Min(_cfg.take_max, total * _cfg.take_share), moved = 0;
        if (pays && take < _cfg.take_min)
        {
            _broke++;
            Kmm.Log(Id, $"protection_empty gang {gang} town {town} purses {shops.Count + folk.Count} cats {total}");
            return;
        }
        if (pays)
        {
            foreach (var s in shops) { long part = take * s.Money / total; s.Money -= part; moved += part; }
            foreach (var p in folk) { long part = take * p.Money / total; p.Money -= part; moved += part; }
            if (band.State == PlatoonState.Loaded && world.Squads.Find(band.SquadId) is { } squad) squad.Money += moved; else band.Money += moved;
            _paid++; _cats += moved;
            Kmm.Log(Id, $"acted protection_paid gang {gang} town {town} cats {moved} from {shops.Count + folk.Count} purses");
            return;
        }
        _refused++;
        PlayerRelations.Add(world, data.Relations, gi, owner, _cfg.refuse_delta, new RelationCause(RelationCauseType.Deed), "racket refused");
        var raids = _raids.GetValueOrDefault(gang)?.Where(i => pop.CampaignOf(i) != null).ToList() ?? new();
        bool raid = false;
        if (raids.Count > 0)
        {
            string camp = raids[(int)(Kmm.Roll(world, 47, (ulong)State.Roll++) * raids.Count) % raids.Count];
            raid = pop.RequestCampaign(world, gi, camp, CampaignTown.OfSite(site), 0f);
            First("RequestCampaign", raid);
            if (raid) { _raidsAsked++; KmmEvents.Publish(world, "campaign", gi, site, 0, camp); }
        }
        Kmm.Log(Id, $"acted protection_refused gang {gang} town {town} owner {data.FactionId(owner)} raid={raid}");
    }
}
