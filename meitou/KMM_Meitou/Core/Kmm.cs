using System.Text;
using System.Text.Json;
using Meitou.Modding;
using Meitou.Simulation;

namespace Kmm.Meitou;

/// <summary>
/// One feature of the build on Meitou (docs/ideas/meitou-design.md): a class with a public parameterless constructor, found by
/// KmmMod at load. Register adds its systems (each implements the engine observers and filters it needs) on the ModContext.
/// </summary>
public interface IKmmFeature
{
    /// <summary>Short lowercase id: log prefix, config file name (config/&lt;id&gt;.json), switch name in config/features.json.</summary>
    string Id { get; }
    void Register(ModContext c);
}

/// <summary>Shared services: log, config, data of the build's other mods, deterministic rolls. Holds no world state.</summary>
public static class Kmm
{
    static ModContext? _c;
    static readonly object Gate = new();
    static string? _logPath;
    static StreamWriter? _logWriter;
    static int _logPending;
    static DateTime _logLastFlush = DateTime.UtcNow;
    static bool _exitHooked;
    const long MaxLogBytes = 4L * 1024 * 1024;
    static HashSet<string> _enabledFeatures = new(StringComparer.OrdinalIgnoreCase);
    static string[] _enabledFeatureList = Array.Empty<string>();
    static readonly JsonSerializerOptions Json = new()
    {
        PropertyNameCaseInsensitive = true, ReadCommentHandling = JsonCommentHandling.Skip, AllowTrailingCommas = true,
        IncludeFields = true,
    };

    public static ModContext Context => _c ?? throw new InvalidOperationException("KMM_Meitou not initialised");
    public static string Folder => Context.Folder;
    public static RngPurpose Purpose => Context.RngPurpose;
    public static IReadOnlyList<string> EnabledFeatures => _enabledFeatureList;

    internal static void SetEnabledFeatures(IEnumerable<string> ids)
    {
        var arr = ids.Where(s => !string.IsNullOrWhiteSpace(s)).Distinct(StringComparer.OrdinalIgnoreCase).OrderBy(s => s, StringComparer.Ordinal).ToArray();
        _enabledFeatureList = arr;
        _enabledFeatures = new HashSet<string>(arr, StringComparer.OrdinalIgnoreCase);
    }

    public static bool IsFeatureEnabled(string id) => !string.IsNullOrEmpty(id) && _enabledFeatures.Contains(id);

    internal static void Init(ModContext c)
    {
        _c = c;
        var root = Environment.GetEnvironmentVariable("KMM_LOG_DIR");
        if (string.IsNullOrEmpty(root)) root = Path.Combine(c.Folder, "logs");
        Directory.CreateDirectory(root);
        var path = Path.Combine(root, "kmm_meitou.log");
        lock (Gate)
        {
            _logPath = path;
            DisposeLogLocked();
            try
            {
                var fi = new FileInfo(path);
                if (fi.Exists && fi.Length > MaxLogBytes)
                {
                    var prev = Path.Combine(root, "kmm_meitou.prev.log");
                    File.Move(path, prev, overwrite: true);
                }
                _logWriter = new StreamWriter(path, append: true, Encoding.UTF8) { AutoFlush = false };
                _logPending = 0;
                _logLastFlush = DateTime.UtcNow;
            }
            catch
            {
                _logWriter = null;
            }
            if (!_exitHooked)
            {
                _exitHooked = true;
                AppDomain.CurrentDomain.ProcessExit += (_, _) =>
                {
                    lock (Gate) DisposeLogLocked();
                };
            }
        }
    }

    static void DisposeLogLocked()
    {
        if (_logWriter == null) return;
        try { _logWriter.Flush(); } catch { }
        try { _logWriter.Dispose(); } catch { }
        _logWriter = null;
        _logPending = 0;
    }

    /// <summary>One log line to the game log and to kmm_meitou.log: "&lt;feature&gt; &lt;message&gt;".</summary>
    public static void Log(string feature, string message)
    {
        var line = feature + " " + message;
        _c?.Log(line);
        if (_logPath == null) return;
        bool urgent = message.Contains("fail", StringComparison.OrdinalIgnoreCase)
            || message.Contains("error", StringComparison.OrdinalIgnoreCase)
            || message.Contains("exception", StringComparison.OrdinalIgnoreCase);
        lock (Gate)
        {
            if (_logWriter == null) return;
            try
            {
                _logWriter.Write(DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss "));
                _logWriter.Write(line);
                _logWriter.Write('\n');
                _logPending++;
                var now = DateTime.UtcNow;
                if (urgent || _logPending >= 16 || (now - _logLastFlush).TotalSeconds >= 2.0)
                {
                    _logWriter.Flush();
                    _logPending = 0;
                    _logLastFlush = now;
                }
            }
            catch
            {
                DisposeLogLocked();
            }
        }
    }

    /// <summary>config/&lt;id&gt;.json of this mod as T; a missing file gives a new T (its defaults).</summary>
    public static T Config<T>(string id) where T : new()
    {
        var p = Path.Combine(Folder, "config", id + ".json");
        // a test run's own values (tools/meitou/run.sh TESTCFG); unset in the owner's game
        if (Environment.GetEnvironmentVariable("KMM_TEST_CONFIG") is { Length: > 0 } test && File.Exists(Path.Combine(test, id + ".json")))
        {
            p = Path.Combine(test, id + ".json");
            Log(id, "test config " + p);
        }
        if (!File.Exists(p)) return new T();
        return JsonSerializer.Deserialize<T>(File.ReadAllText(p), Json) ?? new T();
    }

    /// <summary>A data file the build put into this mod's data folder (tools/meitou/build_mod.py DATA); null when absent.</summary>
    public static string? DataFile(string file)
    {
        if (Environment.GetEnvironmentVariable("KMM_TEST_CONFIG") is { Length: > 0 } test && File.Exists(Path.Combine(test, "data", file)))
            return Path.Combine(test, "data", file);
        var p = Path.Combine(Folder, "data", file);
        return File.Exists(p) ? p : null;
    }

    public static T? ReadJson<T>(string path) => JsonSerializer.Deserialize<T>(File.ReadAllText(path), Json);
    public static string ToJson<T>(T value) => JsonSerializer.Serialize(value, Json);
    public static T? FromJson<T>(string text) => JsonSerializer.Deserialize<T>(text, Json);

    /// <summary>A stable hash of a text (string.GetHashCode differs from run to run).</summary>
    public static ulong Hash(string text)
    {
        ulong h = 14695981039346656037;
        foreach (char ch in text) { h ^= ch; h *= 1099511628211; }
        return h;
    }

    /// <summary>Deterministic roll in [0,1) for an entity and a counter, seeded by the world (docs/modding.md "Determinism contract").</summary>
    public static double Roll(World world, ulong entity, ulong counter = 0)
        => (Rng.Hash((ulong)world.Tick, entity, Purpose, counter) >> 11) * (1.0 / (1UL << 53));
}

/// <summary>
/// Save state of a feature's system as JSON in the save's sidecar (IModSaveData). Derive the system from it and keep the state in
/// <see cref="State"/>; a new game starts from new TState(). The derived class names ITickSystem, IModSaveData itself: the engine calls the default
/// (empty) phase of a class whose base names the interface, so a feature that forgot it must not compile.
/// </summary>
public abstract class KmmStateSystem<TState> where TState : new()
{
    public TState State { get; protected set; } = new();

    public void Write(Stream stream)
    {
        using var w = new StreamWriter(stream, leaveOpen: true);
        w.Write(Kmm.ToJson(State));
    }

    public void Read(Stream stream)
    {
        using var r = new StreamReader(stream, leaveOpen: true);
        State = Kmm.FromJson<TState>(r.ReadToEnd()) ?? new TState();
    }
}
