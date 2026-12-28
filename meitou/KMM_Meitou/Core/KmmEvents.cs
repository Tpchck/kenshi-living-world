using System.Runtime.CompilerServices;
using Meitou.Simulation;

namespace Kmm.Meitou;

/// <summary>An event one feature tells the others (docs/ideas/meitou-design.md "Events between features"). Ids are engine ids
/// (character, platoon, faction, town) as the publisher read them; Text is a short machine tag, never a sentence.</summary>
public readonly record struct KmmEvent(long Tick, string Kind, long A, long B, double Value, string Text);

/// <summary>
/// Per-world event log between features. Publish appends; a reader keeps its own cursor and reads what came after it in its own
/// tick phase (pull, so the order is the tick order and runs repeat). Not saved: an event is for the features running now; what
/// must survive a load lives in a feature's save state.
/// </summary>
public static class KmmEvents
{
    sealed class Log { public readonly List<KmmEvent> Items = new(); public long Dropped; }
    static readonly ConditionalWeakTable<World, Log> Logs = new();
    const int Keep = 4096;

    public static void Publish(World world, string kind, long a = 0, long b = 0, double value = 0, string text = "")
    {
        var log = Logs.GetValue(world, _ => new Log());
        lock (log)
        {
            log.Items.Add(new KmmEvent(world.Tick, kind, a, b, value, text));
            if (log.Items.Count > Keep) { log.Items.RemoveRange(0, Keep / 2); log.Dropped += Keep / 2; }
        }
    }

    static readonly IReadOnlyList<KmmEvent> Empty = Array.Empty<KmmEvent>();

    /// <summary>Events after <paramref name="cursor"/> (an absolute index, starts at 0); the cursor moves to the end.</summary>
    public static IReadOnlyList<KmmEvent> Read(World world, ref long cursor)
    {
        var log = Logs.GetValue(world, _ => new Log());
        lock (log)
        {
            long first = Math.Max(cursor - log.Dropped, 0);
            int total = log.Items.Count;
            cursor = log.Dropped + total;
            if (first >= total) return Empty;
            return log.Items.GetRange((int)first, total - (int)first);
        }
    }
}
