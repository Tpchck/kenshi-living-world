using System.Text.Json.Serialization;
using Meitou.Data.Fcs;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Factions;

namespace Kmm.Meitou.Fates;

/// <summary>data/runtime/turf.json (stream turf): the drug markets, the gangs about each and the reserved states that open their crews.</summary>
public sealed class TurfFile
{
    public sealed class GangAt
    {
        [JsonPropertyName("faction")] public string Faction { get; set; } = "";
        [JsonPropertyName("name")] public string Name { get; set; } = "";
        [JsonPropertyName("holds")] public string Holds { get; set; } = "";
        [JsonPropertyName("fights")] public string Fights { get; set; } = "";
    }
    public sealed class Market
    {
        [JsonPropertyName("key")] public string Key { get; set; } = "";
        [JsonPropertyName("name")] public string Name { get; set; } = "";
        [JsonPropertyName("holder")] public string Holder { get; set; } = "";
        [JsonPropertyName("gangs")] public List<GangAt> Gangs { get; set; } = new();
    }
    [JsonPropertyName("markets")] public List<Market> Markets { get; set; } = new();
}

/// <summary>
/// Who holds a drug market: the gang the data names, until its boss falls. Headless, it still holds and the others fight for the place; once it is
/// gone, starved or split the next gang in line that stands takes over and keeps it, as the swamp's gangs follow the Hounds in Shark. The data's
/// crews, runners and tolls read the two states.
/// </summary>
sealed class Markets
{
    static readonly Dictionary<string, ModWorldState> Claims = new(StringComparer.Ordinal);
    static TurfFile? _file;

    internal static void Register(ModContext c)
    {
        if (Kmm.DataFile("turf.json") is not { } path || (_file = Kmm.ReadJson<TurfFile>(path)) == null) { Kmm.Log("fates", "no turf.json: no markets"); return; }
        foreach (var sid in _file.Markets.SelectMany(m => m.Gangs).SelectMany(g => new[] { g.Holds, g.Fights }))
            if (c.Data.Find(sid) is { Type: FcsRecordType.WorldEventState } && !Claims.ContainsKey(sid))
                try { Claims[sid] = c.AddWorldState(sid); }
                catch (Exception e) { Kmm.Log("fates", $"market claim {sid} failed: {e.Message}"); }
        Kmm.Log("fates", $"markets {_file.Markets.Count}, states claimed {Claims.Count}");
    }

    internal static void Step(World world, FState state, Func<string, bool> known)
    {
        if (_file == null) return;
        foreach (var m in _file.Markets)
        {
            string St(string f) => state.G.TryGetValue(f, out var r) ? r.St : "";
            bool Stands(string f) => known(f) && St(f) is "" or "revived";
            string holder = state.Holders.GetValueOrDefault(m.Key, m.Holder);
            if (!Stands(holder) && St(holder) != "headless" && m.Gangs.FirstOrDefault(g => Stands(g.Faction)) is { } next)
            {
                Kmm.Log("fates", $"acted market {m.Name} passes from {m.Gangs.FirstOrDefault(g => g.Faction == holder)?.Name} ({St(holder)}) to {next.Name}");
                state.Holders[m.Key] = holder = next.Faction;
            }
            bool open = !Stands(holder);
            foreach (var g in m.Gangs)
            {
                Put(world, g.Holds, g.Faction == holder && (Stands(holder) || St(holder) == "headless"));
                Put(world, g.Fights, open && g.Faction != holder && Stands(g.Faction));
            }
        }
    }

    static void Put(World world, string sid, bool on)
    {
        if (Claims.TryGetValue(sid, out var h) && (h.Value(world) ?? false) != on) h.Set(world, on);
    }
}
