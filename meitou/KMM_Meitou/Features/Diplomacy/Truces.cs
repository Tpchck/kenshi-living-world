using System.Text.Json;
using Meitou.Data.Fcs;
using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Factions;

namespace Kmm.Meitou.Features.Diplomacy;

/// <summary>
/// The data's truces: while a pact is paid, the campaigns of that power against the player wait on the state "KMM pact: X"; while a gang's toll is paid,
/// its tolls wait on "KMM pause: X" (streams base_raids and turf). Set here for the term, false after it.
/// </summary>
static class Truces
{
    static readonly Dictionary<string, (ModWorldState State, int Days)> Pact = new(StringComparer.Ordinal);
    static readonly Dictionary<string, ModWorldState> Pause = new(StringComparer.Ordinal);

    internal static void Register(ModContext c)
    {
        Read(c, "base_raids.json", "pact", (f, e, s) => Pact[f] = (s, e.GetProperty("days").GetInt32()));
        Read(c, "turf.json", "pause", (f, _, s) => Pause[f] = s);
        Kmm.Log("diplomacy", $"truce states claimed: pacts {Pact.Count}, toll pauses {Pause.Count}");
    }

    static void Read(ModContext c, string file, string list, Action<string, JsonElement, ModWorldState> add)
    {
        try
        {
            if (Kmm.DataFile(file) is not { } path) return;
            using var doc = JsonDocument.Parse(File.ReadAllText(path));
            foreach (var e in doc.RootElement.GetProperty(list).EnumerateArray())
                if (e.GetProperty("state").GetString() is { } sid && c.Data.Find(sid) is { Type: FcsRecordType.WorldEventState })
                    add(e.GetProperty("faction").GetString() ?? "", e, c.AddWorldState(sid));
        }
        catch (Exception x) { Kmm.Log("diplomacy", $"{file} not read: {x.Message}"); }
    }

    internal static int Days(string? faction, int other) => faction != null && Pact.TryGetValue(faction, out var p) ? p.Days : other;

    internal static bool HasActivePact(DiploState state, int factionIdx, double day) =>
        state.PactUntil.TryGetValue(factionIdx, out int until) && day < until;

    internal static bool HasTollPause(DiploState state, int factionIdx, double day, int pauseDays) =>
        state.PaidDay.TryGetValue(factionIdx, out int paid) && day < paid + pauseDays;

    internal static void Step(World world, FactionRelations rel, DiploState state, int pauseDays)
    {
        double day = world.GameHours / 24.0;
        for (int f = 0; f < rel.Total; f++)
        {
            if (rel.FactionOf(f)?.Id is not { } id) continue;
            if (Pact.TryGetValue(id, out var p)) Put(world, "pact", id, p.State, HasActivePact(state, f, day));
            if (Pause.TryGetValue(id, out var q)) Put(world, "pause", id, q, HasTollPause(state, f, day, pauseDays));
        }
    }

    static void Put(World world, string what, string faction, ModWorldState h, bool on)
    {
        if ((h.Value(world) ?? false) == on) return;
        h.Set(world, on);
        Kmm.Log("diplomacy", $"acted truce {what} of {faction} {(on ? "begins" : "ends")}");
    }
}
