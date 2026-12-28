using System.Collections.Concurrent;
using System.Numerics;
using System.Threading;
using Meitou.Data.World;
using Meitou.Modding;

namespace Kmm.Meitou;

/// <summary>
/// Custom gunshot sounds for firearms and gun turrets (Meitou API 11 AddShotSound, display-only, zero StateHash impact).
/// Also drives ballistic tracer streaks (AddProjectileFeed + AddTracer) strictly for mapped firearms, leaving bows and crossbows untouched.
/// </summary>
public sealed class ShotSoundsFeature : IKmmFeature
{
    public string Id => "shot_sounds";

    sealed class ShotSoundConfig
    {
        public Dictionary<string, string[]> Classes { get; set; } = new(StringComparer.OrdinalIgnoreCase);
        public Dictionary<string, WeaponEntry> Weapons { get; set; } = new(StringComparer.Ordinal);
    }

    sealed class WeaponEntry
    {
        public string Class { get; set; } = "";
        public float Vol { get; set; } = 1f;
    }

    readonly record struct MappedWeapon(string[] Variants, float Volume, string Class);

    struct ActiveTracer
    {
        public Vector3 Head;
        public Vector3 Tail;
        public Vector3 Vel;
        public float Age;
        public float Life;
        public Vector4 Colour;
    }

    static readonly Vector4 ColEnergy = new(0.35f, 0.85f, 1.0f, 0.95f);
    static readonly Vector4 ColHeavy = new(1.0f, 0.56f, 0.18f, 0.95f);
    static readonly Vector4 ColStandard = new(1.0f, 0.78f, 0.34f, 0.92f);

    static Vector4 TracerColour(string cls)
    {
        if (cls.Contains("plasma", StringComparison.OrdinalIgnoreCase) || cls.Contains("las", StringComparison.OrdinalIgnoreCase))
            return ColEnergy;
        if (cls.Contains("heavy", StringComparison.OrdinalIgnoreCase) || cls.Contains("autocannon", StringComparison.OrdinalIgnoreCase) || cls.Contains("bolter", StringComparison.OrdinalIgnoreCase))
            return ColHeavy;
        return ColStandard;
    }

    public void Register(ModContext c)
    {
        var cfg = Kmm.Config<ShotSoundConfig>("shot_sounds");
        if (cfg.Weapons.Count == 0 || cfg.Classes.Count == 0)
        {
            Kmm.Log("shot_sounds", "disabled (no weapons or classes configured)");
            return;
        }

        var preloadSet = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var map = new Dictionary<string, MappedWeapon>(cfg.Weapons.Count, StringComparer.Ordinal);
        int skipped = 0;

        foreach (var (sid, entry) in cfg.Weapons)
        {
            if (string.IsNullOrEmpty(sid) || string.IsNullOrEmpty(entry.Class)) { skipped++; continue; }
            if (!cfg.Classes.TryGetValue(entry.Class, out var raw) || raw is not { Length: > 0 }) { skipped++; continue; }
            var variants = raw.Where(p => !string.IsNullOrWhiteSpace(p) && p.EndsWith(".wav", StringComparison.OrdinalIgnoreCase)).ToArray();
            if (variants.Length == 0) { skipped++; continue; }
            float vol = Math.Clamp(float.IsFinite(entry.Vol) ? entry.Vol : 1f, 0.05f, 4f);
            map[sid] = new MappedWeapon(variants, vol, entry.Class);
            foreach (var v in variants) preloadSet.Add(v);
        }

        if (map.Count == 0 || preloadSet.Count == 0)
        {
            Kmm.Log("shot_sounds", $"disabled (0 valid mappings, skipped={skipped})");
            return;
        }

        var preload = preloadSet.OrderBy(p => p, StringComparer.OrdinalIgnoreCase).ToArray();
        var recentShooters = new ConcurrentDictionary<CharacterId, (long Ms, string Class)>();
        var activeGunBolts = new Dictionary<int, string>(64);
        var tracers = new List<ActiveTracer>(32);
        var tracerGate = new object();
        int lastWorldNumber = -1;
        int counter = 0;
        int firstLogged = 0;
        int firstTracer = 0;
        int firstDecal = 0;

        c.AddShotSound((shot, handed) =>
        {
            if (handed.Action != ShotSoundAction.Keep) return handed;
            if (shot.Weapon is not { Length: > 0 } weapon) return handed;
            if (!map.TryGetValue(weapon, out var mapped)) return handed;

            if (recentShooters.Count > 128) recentShooters.Clear();
            recentShooters[shot.Shooter] = (Environment.TickCount64, mapped.Class);

            float scale = KmmSettings.Instance.ShotSoundVolume;
            if (scale <= 0.01f) return handed;

            int idx = (int)((uint)Interlocked.Increment(ref counter) % (uint)mapped.Variants.Length);
            string sound = mapped.Variants[idx];
            float finalVol = Math.Clamp(mapped.Volume * scale, 0.05f, 4f);

            if (Interlocked.Exchange(ref firstLogged, 1) == 0)
                Kmm.Log("shot_sounds", $"first shot: {weapon} -> {sound} vol={finalVol:0.00}");

            return ShotSoundChoice.Play(sound, finalVol);
        }, preload);

        c.AddProjectileFeed(events =>
        {
            if (!KmmSettings.Instance.FirearmTracers) return;
            long now = Environment.TickCount64;
            for (int i = 0; i < events.Count; i++)
            {
                var ev = events[i];
                if (ev.Change == ProjectileChange.Fired)
                {
                    if (recentShooters.IsEmpty || !recentShooters.TryGetValue(ev.Shooter, out var rec) || now - rec.Ms > 500) continue;
                    if (!float.IsFinite(ev.Position.X) || !float.IsFinite(ev.Position.Y) || !float.IsFinite(ev.Position.Z)
                        || !float.IsFinite(ev.Direction.X) || !float.IsFinite(ev.Direction.Y) || !float.IsFinite(ev.Direction.Z)
                        || ev.Direction.LengthSquared() < 0.01f) continue;

                    var dir = Vector3.Normalize(ev.Direction);
                    float speed = Math.Clamp(float.IsFinite(ev.Speed) && ev.Speed > 1f ? ev.Speed : 180f, 40f, 600f);
                    float len = Math.Clamp(speed * 0.035f, 3.0f, 15.0f);
                    var col = TracerColour(rec.Class);
                    var head = ev.Position;
                    var tail = head - dir * len;

                    c.AddTracer(head, tail, width: 0.20f, col);
                    lock (tracerGate)
                    {
                        if (activeGunBolts.Count >= 64) activeGunBolts.Clear();
                        activeGunBolts[ev.Id] = rec.Class;
                        if (tracers.Count < 32)
                            tracers.Add(new ActiveTracer { Head = head, Tail = tail, Vel = dir * speed, Age = 0f, Life = 0.09f, Colour = col });
                    }
                    if (Interlocked.Exchange(ref firstTracer, 1) == 0)
                        Kmm.Log("shot_sounds", $"first firearm tracer ok class={rec.Class}");
                }
                else if (ev.Change == ProjectileChange.Landed)
                {
                    string? cls;
                    lock (tracerGate)
                    {
                        if (!activeGunBolts.Remove(ev.Id, out cls)) continue;
                    }
                    if (!float.IsFinite(ev.Position.X) || !float.IsFinite(ev.Position.Y) || !float.IsFinite(ev.Position.Z)
                        || !float.IsFinite(ev.Direction.X) || !float.IsFinite(ev.Direction.Z)) continue;
                    bool heavy = cls.Contains("cannon", StringComparison.OrdinalIgnoreCase) || cls.Contains("bolter", StringComparison.OrdinalIgnoreCase) || cls.Contains("plasma", StringComparison.OrdinalIgnoreCase) || cls.Contains("shotgun", StringComparison.OrdinalIgnoreCase);
                    float size = heavy ? 1.4f : 0.85f;
                    var d2 = new Vector2(ev.Direction.X, ev.Direction.Z);
                    if (d2.LengthSquared() < 0.001f) d2 = Vector2.UnitX;
                    else d2 = Vector2.Normalize(d2);
                    // Dark charcoal soot ABGR colour (0xC0181A1C)
                    c.AddTerrainDecal(TerrainDecalType.Splash, ev.Position, d2, size, 0xC0181A1Cu, lifeSeconds: 45f);
                    if (Interlocked.Exchange(ref firstDecal, 1) == 0)
                        Kmm.Log("shot_sounds", $"first firearm scorch decal ok class={cls}");
                }
                else if (ev.Change == ProjectileChange.Gone)
                {
                    lock (tracerGate) activeGunBolts.Remove(ev.Id);
                }
            }
        });

        c.AddFrame(frame =>
        {
            if (frame.WorldNumber != lastWorldNumber)
            {
                lastWorldNumber = frame.WorldNumber;
                recentShooters.Clear();
                lock (tracerGate) { activeGunBolts.Clear(); tracers.Clear(); }
            }
            if (!KmmSettings.Instance.FirearmTracers)
            {
                lock (tracerGate) tracers.Clear();
                return;
            }
            float dt = (float)Math.Clamp(frame.Seconds, 0.0, 0.05);
            if (dt <= 0f) return;
            lock (tracerGate)
            {
                for (int i = tracers.Count - 1; i >= 0; i--)
                {
                    var tr = tracers[i];
                    tr.Age += dt;
                    if (tr.Age >= tr.Life)
                    {
                        tracers.RemoveAt(i);
                        continue;
                    }
                    tr.Head += tr.Vel * dt;
                    tr.Tail += tr.Vel * dt;
                    float fade = 1f - tr.Age / tr.Life;
                    var col = new Vector4(tr.Colour.X, tr.Colour.Y, tr.Colour.Z, tr.Colour.W * fade);
                    c.AddTracer(tr.Head, tr.Tail, width: 0.20f, col);
                    tracers[i] = tr;
                }
            }
        });

        Kmm.Log("shot_sounds", $"registered {map.Count} weapons across {preload.Length} wavs (skipped={skipped})");
    }
}
