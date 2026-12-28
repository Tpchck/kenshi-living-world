using Meitou.Data.Fcs;
using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;
using Meitou.Simulation;
using System.Numerics;
using System.Text.Json;

namespace Kmm.Meitou.Features.Siege;

/// <summary>
/// Veterans in the bars (stream traces, data/veterans.json: TOWN record to its state "KMM veterans in X"): the town's bar holds a squad of its
/// maimed soldiers on that state. The state is true while the garrison still lacks the men a siege cost it. The engine makes a town's bar
/// squads only once, when it first builds the town, so a town already built gets the same squad from here, at home in it; it goes when
/// the garrison is whole again, out of the player's sight.
/// </summary>
static class Veterans
{
    const string Mark = "kmm.veterans";
    static readonly Dictionary<string, ModWorldState> Gates = new(StringComparer.Ordinal);
    static readonly Dictionary<string, string> Sids = new(StringComparer.Ordinal);
    static readonly HashSet<string> Refused = new(StringComparer.Ordinal);

    internal static void Reset() => Refused.Clear();

    internal static void Register(ModContext c)
    {
        if (Kmm.DataFile("veterans.json") is not { } path) { Kmm.Log("siege", "no veterans.json: no veterans in bars"); return; }
        using var doc = JsonDocument.Parse(File.ReadAllText(path));
        foreach (var e in doc.RootElement.GetProperty("towns").EnumerateObject())
            if (e.Value.GetString() is { } sid && c.Data.Find(sid) is { Type: FcsRecordType.WorldEventState })
            {
                try { Gates[e.Name] = c.AddWorldState(sid); Sids[e.Name] = sid; }
                catch (Exception x) { Kmm.Log("siege", $"claim {sid} failed: {x.Message}"); }
            }
        Kmm.Log("siege", $"veteran states claimed {Gates.Count}");
    }

    /// <summary>
    /// <paramref name="due"/> (saved) holds the towns whose squad is still to be made. The population answers a world state from a copy it takes after this
    /// step, and the squad's template is gated by that state: so the squad is asked for from the next hour on, not in the step that sets the state.
    /// </summary>
    internal static void Step(World world, PopulationSystem pop, Func<string, double> lost, HashSet<string> due)
    {
        if (Gates.Count == 0) return;
        var data = pop.Data;
        var byTown = new Dictionary<string, List<int>>(StringComparer.Ordinal);   // one state a TOWN record, however many places use it
        for (int i = 0; i < data.Sites.Count; i++)
            if (data.Sites[i].Record?.Id is { } id && Gates.ContainsKey(id))
            {
                if (!byTown.TryGetValue(id, out var l)) byTown[id] = l = new();
                l.Add(i);
            }
        var ended = new HashSet<string>(StringComparer.Ordinal);
        foreach (var (id, sites) in byTown)
        {
            var h = Gates[id];
            bool was = h.Value(world) ?? false, on = sites.Any(i => lost(SiegeSystem.SiteKey(data.Sites[i])) >= 1);
            foreach (int i in sites)
            {
                string key = SiegeSystem.SiteKey(data.Sites[i]);
                if (!on) { ended.Add(key); due.Remove(key); }
                else if (!was) { if (lost(key) >= 1) due.Add(key); }
                else if (due.Contains(key) && Bring(world, pop, i, data.Sites[i], key, Sids[id])) due.Remove(key);
            }
            if (was == on) continue;
            h.Set(world, on);
            Kmm.Log("siege", $"acted veterans {(on ? "sit in" : "leave")} the bar of {data.Sites[sites[0]].Record!.Name}");
        }
        foreach (var p in world.Platoons.All.Where(p => p.ModTags.TryGetValue(Mark, out var t) && ended.Contains(t) && p.State == PlatoonState.Unloaded).ToList())
            if (pop.DespawnPlatoon(world, p.Id)) Kmm.Log("siege", $"acted DespawnPlatoon veterans {p.Id}: the garrison is whole again");
    }

    /// <summary>False when the squad could not be made now: asked again next hour.</summary>
    static bool Bring(World world, PopulationSystem pop, int index, TownSite site, string key, string gate)
    {
        if (pop.PoolsOf(index) is not { Started: true }) return true;   // never built: the engine makes the squad itself
        if (world.Platoons.All.Any(p => !p.Dead && p.ModTags.TryGetValue(Mark, out var t) && t == key)) return true;
        var template = site.Town?.BarSquads.Select(b => b.Id).FirstOrDefault(b => pop.Data.Db.Find(b) is { Type: FcsRecordType.SquadTemplate } r
            && SquadTemplate.From(r).WorldState.Any(w => w.Id == gate));
        int owner = pop.Data.FactionOfSite(index);
        int pid = template == null || owner < 0 ? -1
            : pop.SpawnPlatoon(world, owner, template, index, new Vector2(site.Position.X, site.Position.Z), 0, site.Town!.Radius);
        if (pid < 0) { if (Refused.Add(key)) Kmm.Log("siege", $"veterans of {site.Record?.Name} not made: template={template ?? "none"} owner={owner}"); return false; }
        var spawned = world.Platoons.Find(pid);
        if (spawned == null) return false;
        spawned.ModTags[Mark] = key;
        Kmm.Log("siege", $"acted SpawnPlatoon veterans {pid} of {site.Record?.Name} size={spawned.Size}");
        return true;
    }
}
