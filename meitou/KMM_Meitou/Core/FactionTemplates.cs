using Meitou.Simulation.Factions;
using Meitou.Data.Fcs;
using Meitou.Data.Gameplay;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// One source of squad templates for scouts, patrols and caravans. The data links people to a faction in four places, not one:
/// the FACTION's own lists (residents, squads, squad default, special squads), the TOWN records of the towns it owns (residents,
/// roaming squads, default resident), and the template's own `faction` field. Templates are classified once, from SquadTemplate:
///   patrol  = no building, not a trader, not unique, and the data itself sends it out: `roaming military`, a BIOME_GROUP's `homeless spawns`
///             or a TOWN's `roaming squads` (the gangs' patrols carry no military flag);
///   caravan = no building, trader with vendors, not unique (the data's wandering merchants).
/// Verified on the merged data (kmod, vanilla+rebirth+Newwworld+Dialogue): the Holy Nation's `squads` are civilians and shop
/// buildings, its soldiers ("Holy Guardians") sit in its `residents`.
/// </summary>
internal sealed class FactionTemplates
{
    static readonly System.Runtime.CompilerServices.ConditionalWeakTable<PopulationData, FactionTemplates> Per = new();

    /// <summary>Template ids of a faction by kind: "military" (patrols, guards, warbands) or "caravan" (wandering traders). Shared by features.</summary>
    internal static IReadOnlyList<string> For(PopulationSystem pop, int faction, string kind)
    {
        var data = pop.Data;
        var t = Per.GetValue(data, _ => new FactionTemplates());
        var (patrol, caravan) = t.Of(data, faction);
        // a template whose own world state does not hold now plans no one, and the engine refuses its spawn (SquadFactory.cs:158)
        return (kind == "caravan" ? caravan : patrol).Where(id => Holds(pop, id)).ToList();
    }

    /// <summary>For the log: the faction's patrols and the world states that close them now.</summary>
    internal static string WhyNone(PopulationSystem pop, int faction)
    {
        var data = pop.Data;
        var t = Per.GetValue(data, _ => new FactionTemplates());
        var ids = t.Of(data, faction).Patrol;
        return ids.Count == 0 ? "none in the data" : string.Join("; ", ids.Take(3).Select(id => t._byId[id].Name + " closed by " + string.Join(", ",
            t._byId[id].WorldState.Where(w => !IWorldStates.Passes(pop.States, data.Db, w.Id, w.V0)).Select(w => data.Db.Find(w.Id)?.Name + "=" + w.V0))));
    }

    /// <summary>The template when it is a band of three or more of a named faction (no traders, no uniques); null otherwise.</summary>
    internal static SquadTemplate? Raiders(PopulationData data, string id) =>
        data.Db.Find(id) is { Type: FcsRecordType.SquadTemplate } rec && SquadTemplate.From(rec) is { IsTrader: false, IsUnique: false, Faction: { Length: > 0 } } t
            && Men(t) >= MinMen ? t : null;

    /// <summary>Whether the template is a fighting band: three men or more, no traders, no uniques.</summary>
    internal static bool Band(PopulationData data, string? id)
    {
        var t = Per.GetValue(data, _ => new FactionTemplates());
        t.Build(data);
        return id != null && t._byId.TryGetValue(id, out var s) && s is { IsTrader: false, IsUnique: false } && Men(s) >= MinMen;
    }

    /// <summary>Whether the template's own world state holds now (the live answers are the system's: PopulationData.States says no to everything).</summary>
    internal static bool Holds(PopulationSystem pop, string id)
    {
        var data = pop.Data;
        var t = Per.GetValue(data, _ => new FactionTemplates());
        t.Build(data);
        return t._byId.TryGetValue(id, out var s) && s.WorldState.All(w => IWorldStates.Passes(pop.States, data.Db, w.Id, w.V0));
    }

    readonly Dictionary<string, SquadTemplate> _byId = new();
    readonly Dictionary<string, List<SquadTemplate>> _byFaction = new();
    readonly HashSet<string> _roams = new(StringComparer.Ordinal);
    readonly Dictionary<string, (List<string> Patrol, List<string> Caravan)> _cache = new();
    bool _built;

    void Build(PopulationData data)
    {
        if (_built) return;
        _built = true;
        foreach (var g in BiomeGroupData.LoadAll(data.Db)) foreach (var l in g.HomelessSpawns) if (l.V0 > 0) _roams.Add(l.Id);
        foreach (var site in data.Sites) if (site.Town is { } town) foreach (var l in town.RoamingSquads) _roams.Add(l.Id);
        foreach (var rec in data.Db.OfType(FcsRecordType.SquadTemplate))
        {
            var t = SquadTemplate.From(rec);
            _byId[t.Id] = t;
            if (!string.IsNullOrEmpty(t.Faction)) (_byFaction.TryGetValue(t.Faction, out var l) ? l : _byFaction[t.Faction] = new()).Add(t);
        }
    }

    const int MinMen = 3;

    internal static int Men(SquadTemplate t) => (t.Leader != null ? 1 : 0) + t.Squad.Sum(l => Math.Max(l.V0, 1)) + t.Squad2.Sum(l => Math.Max(l.V0, 1)) + t.NumRandomChars;

    void Prefer(List<string> ids)
    {
        if (ids.Any(id => Men(_byId[id]) >= MinMen)) ids.RemoveAll(id => Men(_byId[id]) < MinMen);
    }

    static bool Plain(SquadTemplate t) =>
        t.Building == null && t.Buildings.Count == 0 && !t.IsUnique;   // a layout without a building places nothing (the slave hunters carry one)

    (List<string> Patrol, List<string> Caravan) Of(PopulationData data, int faction)
    {
        Build(data);
        string fid = data.FactionId(faction) ?? "";
        if (_cache.TryGetValue(fid, out var got)) return got;
        var ids = new HashSet<string>(StringComparer.Ordinal);
        var fr = data.FactionRecord(faction);
        foreach (var l in fr.Residents.Concat(fr.Squads).Concat(fr.SquadDefault).Concat(fr.SpecialSquads)) ids.Add(l.Id);
        foreach (var s in data.Sites)
        {
            if (data.FactionOfSite(s.Index) != faction) continue;
            var town = s.Town;
            if (town == null) continue;
            foreach (var l in town.Residents.Concat(town.RoamingSquads).Concat(town.DefaultResident)) ids.Add(l.Id);
        }
        if (_byFaction.TryGetValue(fid, out var own)) foreach (var t in own) ids.Add(t.Id);
        var patrol = new List<string>();
        var caravan = new List<string>();
        foreach (var id in ids.OrderBy(x => x, StringComparer.Ordinal))
        {
            if (!_byId.TryGetValue(id, out var t) || !Plain(t)) continue;
            if (t.IsTrader) { if (t.Vendors.Count > 0) caravan.Add(id); }
            else if (t.RoamingMilitary || _roams.Contains(id)) patrol.Add(id);
        }
        // a lone man is no patrol: templates of three and more when the faction has any
        Prefer(patrol); Prefer(caravan);
        return _cache[fid] = (patrol, caravan);
    }
}
