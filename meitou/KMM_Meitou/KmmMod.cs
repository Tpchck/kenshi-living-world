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
        c.AddSettings(KmmSettings.Instance);
        c.AddConsoleCommand("kmm", "kmm [status|features|pockets|contracts|pacts|trauma|sanity|standing|durability|battles|territory|caravans|intel|threats|fates|outposts|wear|settings]",
            "Inspect Living World pulse, features, pockets, contracts, pacts, trauma, sanity, standing, armour durability, battle debriefs, territory, caravans, threats, markets, fates, outposts, and settings.", KmmConsole.Run);
        var off = new HashSet<string>(Kmm.Config<Switches>("features").Off, StringComparer.OrdinalIgnoreCase);
        var features = typeof(KmmMod).Assembly.GetTypes()
            .Where(t => typeof(IKmmFeature).IsAssignableFrom(t) && t is { IsAbstract: false, IsInterface: false })
            .Select(t => (IKmmFeature)Activator.CreateInstance(t)!)
            .OrderBy(f => f.Id, StringComparer.Ordinal).ToList();
        var active = features.Where(f => !off.Contains(f.Id)).ToList();
        var on = active.Select(f => f.Id).ToList();
        Kmm.SetEnabledFeatures(on);
        foreach (var f in active)
            f.Register(c);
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
