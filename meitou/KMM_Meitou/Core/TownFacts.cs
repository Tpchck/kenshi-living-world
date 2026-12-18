using Meitou.Data.Fcs;
using Meitou.Data.Gameplay;
using Meitou.Data.World;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>What the data says about a town under attack. Shared by the director (choice of a target) and the sieges (verdict).</summary>
internal static class TownFacts
{
    const int Housing = 9;   // BuildingDesignation of the dwellings: their people do not man the walls

    static readonly System.Runtime.CompilerServices.ConditionalWeakTable<PopulationData, Dictionary<string, int>> Men = new();

    /// <summary>The town's own variant held by the faction (TOWN `override town` with that faction); null when the data has none.</summary>
    internal static string? VariantOf(PopulationData data, TownSite site, string faction)
    {
        foreach (var l in site.Record?.OverrideTown ?? Array.Empty<RecordLink>())
            if (data.Db.Find(l.Id) is { } rec && TownData.From(rec).Faction == faction) return l.Id;
        return null;
    }

    /// <summary>
    /// Men who hold the walls of a town nobody has loaded: the resident table the engine would house (ResidentHomes.Entries, v0 squads of each
    /// template), without traders and dwellings. Admag about 50, Blister Hill about 100 on the merged data.
    /// </summary>
    internal static int Garrison(PopulationData data, int site)
    {
        var s = data.Sites[site];
        int owner = data.FactionOfSite(site);
        if (s.Town == null || owner < 0) return 0;
        var cache = Men.GetValue(data, _ => new(StringComparer.Ordinal));
        string key = (s.Record?.Id ?? "") + "|" + owner;
        if (cache.TryGetValue(key, out int men)) return men;
        foreach (var e in ResidentHomes.Entries(s.Town, data.FactionRecord(owner)))
            if (data.Db.Find(e.Id) is { } rec && ResidentHomes.IsTemplate(rec) && SquadTemplate.From(rec) is { IsTrader: false } t && t.BuildingDesignation != Housing)
                men += FactionTemplates.Men(t) * e.V0;
        return cache[key] = men;
    }
}
