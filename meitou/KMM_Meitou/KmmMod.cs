using Meitou.Modding;
using Meitou.Simulation;

namespace Kmm.Meitou;

/// <summary>Entry of the build's runtime on Meitou (docs/decisions/0019): registers one system per ported module.</summary>
public sealed class KmmMod : IMod
{
    public void Initialize(ModContext c)
    {
        Kmm.Init(c);
        c.AddSystem("kmm.clock", _ => new ClockSystem(), SystemAnchor.End);
        Kmm.Log("init: KMM_Meitou " + typeof(KmmMod).Assembly.GetName().Version + ", folder " + c.Folder);
    }
}

/// <summary>Shared services of the ported modules: log, folders.</summary>
public static class Kmm
{
    static ModContext? _c;
    static readonly object Gate = new();
    static string? _logPath;

    public static void Init(ModContext c)
    {
        _c = c;
        var root = Environment.GetEnvironmentVariable("KMM_LOG_DIR");
        if (string.IsNullOrEmpty(root)) root = Path.Combine(c.Folder, "logs");
        Directory.CreateDirectory(root);
        _logPath = Path.Combine(root, "kmm_meitou.log");
    }

    public static void Log(string message)
    {
        _c?.Log(message);
        if (_logPath == null) return;
        lock (Gate) File.AppendAllText(_logPath, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss ") + message + "\n");
    }
}

/// <summary>Proof of life: logs each new game day with the world's tick.</summary>
sealed class ClockSystem : ITickSystem
{
    int _lastDay = int.MinValue;

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int day = (int)Math.Floor(world.GameHours / 24.0);
        if (day == _lastDay) return;
        _lastDay = day;
        Kmm.Log($"clock: day {day} hour {world.GameHours % 24:0.0} tick {world.Tick}");
    }
}
