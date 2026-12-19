using System.Reflection;
using Meitou.Modding;
using Meitou.Simulation;

namespace Kmm.Meitou;

/// <summary>Entry of the build's runtime on Meitou (docs/decisions/0019): finds every IKmmFeature and registers the ones switched on.</summary>
public sealed class KmmMod : IMod
{
    sealed class Switches { public List<string> Off = new(); }

    public void Initialize(ModContext c)
    {
        Kmm.Init(c);
        var off = new HashSet<string>(Kmm.Config<Switches>("features").Off, StringComparer.OrdinalIgnoreCase);
        var features = typeof(KmmMod).Assembly.GetTypes()
            .Where(t => typeof(IKmmFeature).IsAssignableFrom(t) && t is { IsAbstract: false, IsInterface: false })
            .Select(t => (IKmmFeature)Activator.CreateInstance(t)!)
            .OrderBy(f => f.Id, StringComparer.Ordinal).ToList();
        var on = new List<string>();
        foreach (var f in features)
        {
            if (off.Contains(f.Id)) continue;
            f.Register(c);
            on.Add(f.Id);
        }
        Kmm.Log("kmm", $"init {typeof(KmmMod).Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion}: " +
            $"features on [{string.Join(",", on)}], off [{string.Join(",", off)}]");
    }
}

/// <summary>Proof of life: one line per new game day with the world's tick.</summary>
sealed class ClockFeature : IKmmFeature
{
    public string Id => "clock";
    public void Register(ModContext c) => c.AddSystem("kmm.clock", _ => new ClockSystem(), SystemAnchor.End);

    sealed class ClockSystem : ITickSystem
    {
        int _lastDay = int.MinValue;
        public void Inputs(World world, IReadOnlyList<SimCommand> commands)
        {
            int day = (int)Math.Floor(world.GameHours / 24.0);
            if (day == _lastDay) return;
            _lastDay = day;
            Kmm.Log("clock", $"day {day} hour {world.GameHours % 24:0.0} tick {world.Tick}");
        }
    }
}
