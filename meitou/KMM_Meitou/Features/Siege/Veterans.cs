using Meitou.Data.Fcs;
using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;
using Meitou.Simulation;
using System.Text.Json;

namespace Kmm.Meitou.Features.Siege;

/// <summary>
/// Veterans in the bars (stream traces, data/veterans.json: TOWN record to its state "KMM veterans in X"): the town's bar holds a squad of its
/// maimed soldiers on that state. The state is true while the garrison still lacks the men a siege cost it; the engine makes the squad when
/// the town's zone is next built.
/// </summary>
static class Veterans
{
    static readonly Dictionary<string, ModWorldState> Gates = new(StringComparer.Ordinal);

    internal static void Register(ModContext c)
    {
        if (Kmm.DataFile("veterans.json") is not { } path) { Kmm.Log("siege", "no veterans.json: no veterans in bars"); return; }
        using var doc = JsonDocument.Parse(File.ReadAllText(path));
        foreach (var e in doc.RootElement.GetProperty("towns").EnumerateObject())
            if (e.Value.GetString() is { } sid && c.Data.Find(sid) is { Type: FcsRecordType.WorldEventState }) Gates[e.Name] = c.AddWorldState(sid);
        Kmm.Log("siege", $"veteran states claimed {Gates.Count}");
    }

    internal static void Step(World world, PopulationData data, Func<string, double> lost)
    {
        if (Gates.Count == 0) return;
        for (int i = 0; i < data.Sites.Count; i++)
        {
            var site = data.Sites[i];
            if (site.Record?.Id is not { } id || !Gates.TryGetValue(id, out var h)) continue;
            bool on = lost(SiegeSystem.SiteKey(site)) >= 1;
            if ((h.Value(world) ?? false) == on) continue;
            h.Set(world, on);
            Kmm.Log("siege", $"acted veterans {(on ? "sit in" : "leave")} the bar of {site.Record.Name}");
        }
    }
}
