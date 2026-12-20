using Meitou.Data.Gameplay;
using Meitou.Data.Gameplay.Bodies;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Combat;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Warband;

/// <summary>config/warband.json: player warband renown tracking and weak-enemy intimidation (ICombatEngageFilter).</summary>
public sealed class WarbandConfig
{
    public bool Enabled = true;
    public bool FearEnabled = true;
    public float FearMinPlayerPower = 40f;
    public float FearSkillGap = 25f;
    public float Tier1Power = 40f;
    public float Tier2Power = 60f;
    public float Tier3Power = 80f;
}

public sealed class WarbandState
{
    public int RenownTier;
    public float PeakPower;
    public int LastHour = int.MinValue;
    public int LastDay = int.MinValue;
}

/// <summary>
/// Player warband as a living actor of the world: measures the player's real combat strength once per hour, broadcasts renown
/// milestones to Rumors, and makes weak cowardly bandits hesitate instead of suicidally charging veteran warriors.
/// </summary>
sealed class WarbandFeature : IKmmFeature
{
    public string Id => "warband";
    internal static volatile float LivePower;
    internal static volatile int LiveTier;
    public void Register(ModContext c) => c.AddSystem("kmm.warband", ctx => new WarbandSystem(ctx.Data, Kmm.Config<WarbandConfig>("warband")), SystemAnchor.End);
}

sealed class WarbandSystem(PopulationData data, WarbandConfig cfg) : KmmStateSystem<WarbandState>, ITickSystem, IModSaveData, ICombatEngageFilter, IRecruitObserver, IWorldReady, IStateHashed
{
    volatile float _playerPower;
    long _deterred;
    int _firstDeter;
    bool _firstRecruit;

    public void Ready(World world, bool fromSave)
    {
        _playerPower = State.PeakPower;
        WarbandFeature.LivePower = _playerPower;
        WarbandFeature.LiveTier = State.RenownTier;
    }

    public void RecruitChanged(World world, in RecruitChange change)
    {
        if (!cfg.Enabled) return;
        string name = world.Characters.NameOf(change.Character);
        if (string.IsNullOrEmpty(name)) return;
        if (!_firstRecruit) { _firstRecruit = true; Kmm.Log("warband", $"first IRecruitObserver ok: {name} joined={change.Joined}"); }
        KmmEvents.Publish(world, change.Joined ? "recruit_joined" : "recruit_left", change.OtherFaction, -1, 0, name);
        State.LastHour = int.MinValue; // trigger immediate warband census refresh
    }

    static float CombatSkill(CharacterCold c)
    {
        if (c.Stats is not { } st) return 0f;
        return (st[StatsEnumerated.MeleeAttack] + st[StatsEnumerated.MeleeDefence] + st[StatsEnumerated.Toughness]) / 3f;
    }

    // ---------- ICombatEngageFilter (parallel, pure read): weak cowardly bandits don't suicidally charge veterans ----------
    public bool Allows(World world, in EngageAsk ask)
    {
        if (!cfg.Enabled || !cfg.FearEnabled || ask.Picked || ask.Defensive) return true;
        if (_playerPower < cfg.FearMinPlayerPower) return true;

        var t = world.Characters;
        if (!t.TryResolveNext(ask.Attacker, out int aSlot) || t.Cold(aSlot) is not { } att) return true;
        if (!t.TryResolveNext(ask.Target, out int tSlot) || t.Cold(tSlot) is not { } tgt) return true;

        // Only deter weak NPCs initiating unprovoked attacks on player warband members
        if (att.IsPlayer || data.IsPlayerFaction(world, att.Faction)) return true;
        if (!tgt.IsPlayer && !data.IsPlayerFaction(world, tgt.Faction)) return true;
        if (att.Fighter?.IsAnimal == true || att.Faction < 0 || att.Faction >= data.Factions.Count) return true;

        var fac = data.FactionRecord(att.Faction);
        // Fearless factions (RunAwayRatioOfSquadSize <= 0), military, police, and law-enforcement never hesitate
        if (fac.RunAwayRatioOfSquadSize <= 0f) return true;
        if (fac.FundamentalType != FundamentalType.Bandit) return true;

        // Campaign raiders or squads already in active combat still fight
        if (att.InCombat) return true;
        if (att.SquadId >= 0 && world.Squads.Find(att.SquadId) is { PlatoonId: >= 0 } sq && world.Platoons.Find(sq.PlatoonId)?.Campaign is not null)
            return true;

        float attSkill = CombatSkill(att);
        float tgtSkill = CombatSkill(tgt);
        if (tgtSkill - attSkill < cfg.FearSkillGap) return true;

        Interlocked.Increment(ref _deterred);
        if (Interlocked.Exchange(ref _firstDeter, 1) == 0)
            Kmm.Log("warband", $"first ICombatEngageFilter deter ok: {t.NameOf(ask.Attacker)} (sk={attSkill:0}) backed off from {t.NameOf(ask.Target)} (sk={tgtSkill:0})");
        return false;
    }

    // ---------- hourly strength census & renown milestones ----------
    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        if (!cfg.Enabled) return;
        int hour = (int)Math.Floor(world.GameHours);
        if (hour == State.LastHour) return;
        State.LastHour = hour;

        var t = world.Characters;
        float sum = 0f, top = 0f;
        int count = 0;
        foreach (var sq in world.Squads.All)
        {
            if (sq.Dead || !data.IsPlayerFaction(world, sq.Faction)) continue;
            foreach (var m in sq.Members)
            {
                if (!t.TryResolveNext(m, out int s) || t.Cold(s) is not { } c || c.Medical is { Dead: true } || c.Fighter?.IsAnimal == true) continue;
                float sk = CombatSkill(c);
                sum += sk;
                if (sk > top) top = sk;
                count++;
            }
        }
        // Blend mean squad strength with strongest champion (so a lone veteran Astartes still commands fear)
        float power = count > 0 ? (sum / count) * 0.65f + top * 0.35f : 0f;
        _playerPower = power;
        WarbandFeature.LivePower = power;
        if (power > State.PeakPower) State.PeakPower = power;

        int tier = power >= cfg.Tier3Power ? 3 : power >= cfg.Tier2Power ? 2 : power >= cfg.Tier1Power ? 1 : 0;
        if (tier > State.RenownTier)
        {
            State.RenownTier = tier;
            string label = tier switch { 1 => "veterans", 2 => "warband", _ => "legend" };
            KmmEvents.Publish(world, "warband_renown", 0, -1, power, label);
            Kmm.Log("warband", $"acted renown tier={tier} ({label}) power={power:0.0} members={count}");
        }
        WarbandFeature.LiveTier = State.RenownTier;

        int day = hour / 24;
        if (day != State.LastDay)
        {
            if (State.LastDay != int.MinValue)
                Kmm.Log("warband", $"day {State.LastDay}: power={power:0.0} peak={State.PeakPower:0.0} tier={State.RenownTier} deterred={Interlocked.Exchange(ref _deterred, 0)}");
            State.LastDay = day;
        }
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(State.RenownTier);
        h.Add(State.PeakPower);
    }
}
