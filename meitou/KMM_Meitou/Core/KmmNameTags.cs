using System.Numerics;
using Meitou.Simulation;

namespace Kmm.Meitou;

/// <summary>
/// Thread-safe, zero-per-frame-allocation registry for 3D overhead character name-tag overrides.
/// Simulation systems publish immutable snapshots on serial steps; the host UI thread only reads the merged dictionary.
/// </summary>
internal static class KmmNameTags
{
    internal readonly record struct CharacterTag(bool ForceVisible, Vector4? NameColour, string Subtitle, Vector4 SubtitleColour);

    static readonly object Gate = new();
    static readonly Dictionary<CharacterId, CharacterTag> Empty = new();

    static Dictionary<CharacterId, CharacterTag> _nemesis = Empty;
    static Dictionary<CharacterId, CharacterTag> _rivals = Empty;
    static Dictionary<CharacterId, CharacterTag> _hunters = Empty;
    static Dictionary<CharacterId, CharacterTag> _sanity = Empty;
    static Dictionary<CharacterId, CharacterTag> _wear = Empty;
    static volatile Dictionary<CharacterId, CharacterTag> _merged = Empty;

    internal static void PublishNemesis(Dictionary<CharacterId, CharacterTag> tags)
    {
        lock (Gate)
        {
            if (_nemesis.Count == 0 && tags.Count == 0) return;
            _nemesis = tags.Count > 0 ? tags : Empty;
            RebuildLocked();
        }
    }

    internal static void PublishRivals(Dictionary<CharacterId, CharacterTag> tags)
    {
        lock (Gate)
        {
            if (_rivals.Count == 0 && tags.Count == 0) return;
            _rivals = tags.Count > 0 ? tags : Empty;
            RebuildLocked();
        }
    }

    internal static void PublishHunters(Dictionary<CharacterId, CharacterTag> tags)
    {
        lock (Gate)
        {
            if (_hunters.Count == 0 && tags.Count == 0) return;
            _hunters = tags.Count > 0 ? tags : Empty;
            RebuildLocked();
        }
    }

    internal static void PublishSanity(Dictionary<CharacterId, CharacterTag> tags)
    {
        lock (Gate)
        {
            if (_sanity.Count == 0 && tags.Count == 0) return;
            _sanity = tags.Count > 0 ? tags : Empty;
            RebuildLocked();
        }
    }

    internal static void PublishWear(Dictionary<CharacterId, CharacterTag> tags)
    {
        lock (Gate)
        {
            if (_wear.Count == 0 && tags.Count == 0) return;
            _wear = tags.Count > 0 ? tags : Empty;
            RebuildLocked();
        }
    }

    internal static void ClearAll()
    {
        lock (Gate)
        {
            _nemesis = Empty;
            _rivals = Empty;
            _hunters = Empty;
            _sanity = Empty;
            _wear = Empty;
            _merged = Empty;
        }
    }

    static void RebuildLocked()
    {
        int total = _nemesis.Count + _rivals.Count + _hunters.Count + _sanity.Count + _wear.Count;
        if (total == 0)
        {
            _merged = Empty;
            return;
        }
        // Priority order (highest wins): Nemesis > Rivals > Hunters > Sanity > Wear.
        var next = new Dictionary<CharacterId, CharacterTag>(total);
        foreach (var kv in _wear) next[kv.Key] = kv.Value;
        foreach (var kv in _sanity) next[kv.Key] = kv.Value;
        foreach (var kv in _hunters) next[kv.Key] = kv.Value;
        foreach (var kv in _rivals) next[kv.Key] = kv.Value;
        foreach (var kv in _nemesis) next[kv.Key] = kv.Value;
        _merged = next;
    }

    internal static bool TryGet(CharacterId id, out CharacterTag tag) => _merged.TryGetValue(id, out tag);
}
