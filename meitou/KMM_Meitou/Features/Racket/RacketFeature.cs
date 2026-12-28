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
    internal sealed record RacketIntelRow(string Town, string Gang, bool OnTheWay, float TownX, float TownZ);
    static volatile RacketIntelRow[] _intel = Array.Empty<RacketIntelRow>();
    internal static RacketIntelRow[] ReadIntel() => _intel;
    internal static void PublishIntel(RacketIntelRow[] intel) => _intel = intel;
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
    public Dictionary<string, string> TownTaxedBy = new();   // town key -> gang display name
    public int Roll;
}

sealed class RacketSystem : KmmStateSystem<RState>, ITickSystem, IModSaveData, IWorldReady, IStateHashed
{
    const string Id = "racket";
    readonly RacketConfig _cfg = Kmm.Config<RacketConfig>(Id);
    readonly HashSet<string> _first = new();
    Dictionary<string, int>? _gangs;                 // gang faction id -> index
    readonly Dictionary<string, List<string>> _raids = new();
    int _lastHour = int.MinValue, _lastDay = int.MinValue;
    int _rounds, _noBand, _arrived, _late, _paid, _goods, _refused, _raidsAsked;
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

    public void Ready(World world, bool fromSave)
    {
        _lastHour = int.MinValue;
        _lastDay = int.MinValue;
        _rounds = _noBand = _arrived = _late = _paid = _goods = _refused = _raidsAsked = 0;
        _cats = 0;
        _first.Clear();
        var pop = world.SystemOf<PopulationSystem>();
        if (pop != null) PublishIntel(world, pop);
        else RacketFeature.PublishIntel(Array.Empty<RacketFeature.RacketIntelRow>());
    }

    void PublishIntel(World world, PopulationSystem pop)
    {
        var data = pop.Data;
        var list = new List<RacketFeature.RacketIntelRow>(10);
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var p in world.Platoons.All)
        {
            if (list.Count >= 10) break;
            if (!p.ModTags.TryGetValue(Mark, out var tag)) continue;
            int cut = tag.LastIndexOf('|');
            if (cut <= 0) continue;
            string key = tag[..cut];
            for (int i = 0; i < data.Sites.Count; i++)
            {
                var site = data.Sites[i];
                if (SiteKey(site) != key) continue;
                string town = site.Record?.Name ?? key;
                if (!seen.Add(town)) break;
                string gang = p.Faction >= 0 && p.Faction < data.Factions.Count ? data.FactionRecord(p.Faction).Name : "Bandits";
                list.Add(new RacketFeature.RacketIntelRow(town, gang, true, site.Position.X, site.Position.Z));
                break;
            }
        }
        double day = world.GameHours / 24.0;
        if (list.Count < 10 && State.TownTaxed.Count > 0)
        {
            State.TownTaxedBy ??= new();
            foreach (var (key, last) in State.TownTaxed)
            {
                if (list.Count >= 10) break;
                if (day - last > 3.0) continue;
                for (int i = 0; i < data.Sites.Count; i++)
                {
                    var site = data.Sites[i];
                    if (SiteKey(site) != key) continue;
                    string town = site.Record?.Name ?? key;
                    if (!seen.Add(town)) break;
                    string gang = State.TownTaxedBy.TryGetValue(key, out var gName) && !string.IsNullOrEmpty(gName) ? gName : "Local gang";
                    list.Add(new RacketFeature.RacketIntelRow(town, gang, false, site.Position.X, site.Position.Z));
                    break;
                }
            }
        }
        RacketFeature.PublishIntel(list.Count > 0 ? list.ToArray() : Array.Empty<RacketFeature.RacketIntelRow>());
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
                Kmm.Log(Id, $"day {_lastDay}: rounds={_rounds} no_band={_noBand} arrived={_arrived} late={_late} paid={_paid} cats={_cats} goods={_goods} refused={_refused} raids_asked={_raidsAsked} " +
                    $"on_the_way={world.Platoons.All.Count(p => p.ModTags.ContainsKey(Mark))}");
            _rounds = _noBand = _arrived = _late = _paid = _goods = _refused = _raidsAsked = 0; _cats = 0;
            _lastDay = day;
        }
        if (world.SystemOf<PopulationSystem>() is not { } pop) return;
        try { Arrivals(world, pop); Rounds(world, pop); PublishIntel(world, pop); }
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
            if (cut <= 0 || !double.TryParse(p.ModTags[Mark][(cut + 1)..], System.Globalization.CultureInfo.InvariantCulture, out double due))
            {
                PopulationSystem.HoldPlatoon(world, p.Id, ModId, false);
                p.ModTags.Remove(Mark);
                continue;
            }
            string key = p.ModTags[Mark][..cut];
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
        string siteKey = SiteKey(data.Sites[site]);
        State.TownTaxed[siteKey] = world.GameHours / 24.0;
        State.TownTaxedBy ??= new();
        State.TownTaxedBy[siteKey] = string.IsNullOrWhiteSpace(data.FactionRecord(gi).Name) ? "Local gang" : data.FactionRecord(gi).Name;
        double chance = data.Relations.IsHostile(gi, owner) ? _cfg.pay_chance_hostile : _cfg.pay_chance;
        bool pays = Kmm.Roll(world, 43, (ulong)State.Roll++) < chance;

        // the purses the town has in the world: its traders' and its people's. A town nobody has loaded has none yet:
        // it pays in goods, which its shops then lack (economy), no cats are made out of air
        var purses = TownPurses.Of(world, site, owner);
        long take = Math.Min(purses.Total, (long)Math.Min(_cfg.take_max, purses.Total * _cfg.take_share));
        if (pays && take < _cfg.take_min)
        {
            _goods++;
            KmmEvents.Publish(world, "tribute", gi, site, 0, "goods");
            KmmEvents.Publish(world, "racket_extorted", gi, site, 0, town);
            Kmm.Log(Id, $"acted protection_goods gang {gang} town {town} purses {purses.Count} cats {purses.Total}");
            return;
        }
        if (pays)
        {
            long moved = purses.MoveTo(world, band, take);
            _paid++; _cats += moved;
            KmmEvents.Publish(world, "tribute", gi, site, moved, "cats");
            KmmEvents.Publish(world, "racket_extorted", gi, site, moved, town);
            Kmm.Log(Id, $"acted protection_paid gang {gang} town {town} cats {moved} from {purses.Count} purses");
            return;
        }
        _refused++;
        KmmEvents.Publish(world, "racket_refused", gi, site, 0, town);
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

    public void Hash(ref StateHasher h)
    {
        h.Add(State.Roll);
        h.Add(State.NextCollect.Count);
        foreach (var kv in State.NextCollect.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
        h.Add(State.TownTaxed.Count);
        foreach (var kv in State.TownTaxed.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
        var taxedBy = State.TownTaxedBy;
        h.Add(taxedBy?.Count ?? 0);
        if (taxedBy != null)
            foreach (var kv in taxedBy.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(Kmm.Hash(kv.Value ?? "")); }
    }
}
