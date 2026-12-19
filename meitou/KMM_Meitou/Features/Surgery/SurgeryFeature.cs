using HarmonyLib;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Items;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// P2: slavers and cannibals maim the defeated; two prosthetic legs may take boots (docs/modules/meitou/surgery.md). The player's own knife is
/// the mods Execution (limbs, executions) and Organ Harvesting. Reads: IKnockoutObserver, ILimbObserver. Acts: LimbSurgery.Amputate, one Harmony
/// postfix on InventoryCommands.SectionClosed.
/// </summary>
sealed class SurgeryFeature : IKmmFeature
{
    public string Id => "surgery";

    public sealed class Maimer { public string name { get; set; } = ""; public string[] factions { get; set; } = Array.Empty<string>(); public double chance { get; set; } }
    public sealed class MaimCfg
    {
        public bool enabled { get; set; } = true;
        public int per_day { get; set; } = 3;
        public double arm_share { get; set; } = 0.15;
        public bool treated_stump { get; set; }
        public List<Maimer> maimers { get; set; } = new();
    }
    public sealed class BootsCfg { public bool enabled { get; set; } = true; }
    public sealed class Cfg
    {
        public string[] limb_names { get; set; } = { "left arm", "right arm", "left leg", "right leg" };
        public MaimCfg maim { get; set; } = new();
        public BootsCfg boots { get; set; } = new();
    }

    /// <summary>Saved: victims already maimed (lasting ids), the day and its count.</summary>
    public sealed class State { public List<ulong> Done { get; set; } = new(); public int Day { get; set; } = int.MinValue; public int Today { get; set; } }

    static readonly Cfg Config = Kmm.Config<Cfg>("surgery");
    static long _bootsOpened;
    static int _bootsFirst;

    public void Register(ModContext c)
    {
        c.AddSystem("kmm.surgery", ctx => new SurgerySystem(ctx.Data, Config), SystemAnchor.End);
        if (Config.boots.enabled) PatchBoots(c);
    }

    // ---- boots: the engine closes "boots" while neither leg is the original; the player's squad may wear them on prosthetic legs ----
    static void PatchBoots(ModContext c)
    {
        try
        {
            var m = AccessTools.Method(typeof(InventoryCommands), nameof(InventoryCommands.SectionClosed));
            c.Harmony.Patch(m, postfix: new HarmonyMethod(typeof(SurgeryFeature), nameof(BootsPost)));
            Kmm.Log("surgery", "first Harmony patch InventoryCommands.SectionClosed ok");
        }
        catch (Exception e) { Kmm.Log("surgery", "first Harmony patch InventoryCommands.SectionClosed failed: " + e.Message); }
    }

    // Pure read of the wearer; runs wherever the engine asks (also parallel phases): no world access.
    public static void BootsPost(ref bool __result, CharacterCold? wearer, string section)
    {
        if (!__result || section != "boots" || wearer is not { IsPlayer: true, Race: { NoShoes: false } } || wearer.Medical is not { } m) return;
        var l = m.LimbPart(2)?.Limb; var r = m.LimbPart(3)?.Limb;
        bool ok(LimbState? s) => s is LimbState.Original or LimbState.Replaced;
        if (!ok(l) || !ok(r)) return;   // a stump or a crushed leg keeps the vanilla ban
        __result = false;
        Interlocked.Increment(ref _bootsOpened);
        if (Interlocked.Exchange(ref _bootsFirst, 1) == 0) Kmm.Log("surgery", "acted boots section opened for a player character with prosthetic legs (first)");
    }

    sealed class SurgerySystem(PopulationData data, Cfg cfg) : KmmStateSystem<State>, ITickSystem, IModSaveData, IKnockoutObserver, ILimbObserver
    {
        readonly object _gate = new();
        readonly List<(CharacterId Victim, CharacterId By)> _kos = new();
        long _maimed, _maimSkipped, _limbsLost, _limbsBySurgery;
        int _day = int.MinValue;
        bool _firstMaim, _firstLimb;

        public void KnockoutChanged(World world, in KnockoutChange change)
        {
            if (!change.Unconscious || !cfg.maim.enabled) return;
            var t = world.Characters;
            if (!t.TryResolveNext(change.Character, out int s) || t.Cold(s) is not { } v || v.IsPlayer || v.DefeatedBy.IsNone) return;
            lock (_gate) _kos.Add((change.Character, v.DefeatedBy));
        }

        public void LimbChanged(World world, in LimbChange change)
        {
            if (!change.Lost) return;
            _limbsLost++;
            if (change.Cause == LimbCause.Surgery) _limbsBySurgery++;
            if (!_firstLimb) { _firstLimb = true; Kmm.Log("surgery", $"first ILimbObserver.LimbChanged lost {change.PartName} cause={change.Cause}"); }
        }

        public void SlowWorld(World world)
        {
            int day = (int)Math.Floor(world.GameHours / 24.0);
            if (day != _day)
            {
                if (_day != int.MinValue)
                    Kmm.Log("surgery", $"day {_day}: maimed={_maimed} maim_skipped={_maimSkipped} limbs_lost={_limbsLost} by_surgery={_limbsBySurgery} boots_opened={Interlocked.Read(ref _bootsOpened)}");
                _day = day; _maimed = _maimSkipped = _limbsLost = _limbsBySurgery = 0;
            }
            List<(CharacterId Victim, CharacterId By)> kos;
            lock (_gate) { if (_kos.Count == 0) return; kos = new(_kos); _kos.Clear(); }
            if (State.Day != day) { State.Day = day; State.Today = 0; }
            var t = world.Characters;
            foreach (var (victim, by) in kos)
            {
                try
                {
                    if (!t.TryResolveNext(victim, out int vs) || t.Cold(vs) is not { } v || v.Medical is not { Dead: false, Unconscious: true }) continue;
                    if (!t.TryResolveNext(by, out int bs) || t.Cold(bs) is not { } b || b.Medical is not { Dead: false }) continue;
                    var m = cfg.maim.maimers.FirstOrDefault(x => x.factions.Contains(data.FactionId(b.Faction)));
                    if (m == null || b.Faction == v.Faction || data.IsPlayerFaction(world, v.Faction) || world.Uniques.RecordOf(victim) != null || v.Fighter?.IsAnimal == true) { _maimSkipped++; continue; }
                    ulong key = v.LastingId.Value != 0 ? v.LastingId.Value : (ulong)v.SpawnedTick * 1000003UL + (ulong)vs;
                    if (State.Done.Contains(key) || State.Today >= cfg.maim.per_day) { _maimSkipped++; continue; }
                    if (Kmm.Roll(world, (ulong)vs, (ulong)world.Tick) >= m.chance) { _maimSkipped++; continue; }
                    bool arm = Kmm.Roll(world, (ulong)vs + 77, (ulong)world.Tick) < cfg.maim.arm_share;
                    int limb = arm ? 1 : 2 + (int)(Kmm.Roll(world, (ulong)vs + 99, (ulong)world.Tick) * 2) % 2;
                    State.Done.Add(key); if (State.Done.Count > 512) State.Done.RemoveAt(0);
                    bool ok = LimbSurgery.Amputate(world, data, victim, limb, new LimbAmputation { By = by, TreatedStump = cfg.maim.treated_stump });
                    if (!_firstMaim) { _firstMaim = true; Kmm.Log("surgery", "first LimbSurgery.Amputate (maim) " + (ok ? "ok" : "refused")); }
                    if (!ok) { _maimSkipped++; continue; }
                    State.Today++; _maimed++;
                    Kmm.Log("surgery", $"acted Maim {m.name} {t.NameOf(by)} cut the {cfg.limb_names[limb]} of {t.NameOf(victim)}");
                }
                catch (Exception e) { Kmm.Log("surgery", "maim failed: " + e.Message); }
            }
        }
    }
}
