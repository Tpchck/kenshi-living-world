using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Crime;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Reputation;

/// <summary>config/reputation.json: tunables for bounty fame, town heat relief, and diplomatic threshold shocks.</summary>
public sealed class ReputationConfig
{
    public bool Enabled = true;
    public int MinBountyRumor = 1000;
    public float HostileThreshold = -30f;
    public float AlliedThreshold = 50f;
}

public sealed class ReputationState
{
    public long TotalBountiesPaid;
    public int BountiesCount;
    public int LastDay = int.MinValue;
    public List<int> KnownWars = new();
}

/// <summary>
/// Living-world memory of player deeds: turning in bounties builds fame in bar rumors and cools Town Heat in the watch's city;
/// crossing hostile/allied diplomatic thresholds broadcasts shocks across nearby bars.
/// </summary>
sealed class ReputationFeature : IKmmFeature
{
    public string Id => "reputation";
    public void Register(ModContext c) => c.AddSystem("kmm.reputation", _ => new ReputationSystem(Kmm.Config<ReputationConfig>("reputation")), SystemAnchor.End);
}

sealed class ReputationSystem : KmmStateSystem<ReputationState>, ITickSystem, IModSaveData, IBountyPaymentObserver, IRelationChangeObserver, IWarObserver, IStateHashed
{
    readonly ReputationConfig _c;
    long _bountiesDay, _relShocksDay, _warsDay;
    bool _firstBounty, _firstRel, _firstWar;

    public ReputationSystem(ReputationConfig c) { _c = c; }

    public void BountyPaid(World world, in BountyPayment payment)
    {
        if (!_c.Enabled || payment.Amount <= 0) return;
        State.TotalBountiesPaid += payment.Amount;
        State.BountiesCount++;
        _bountiesDay++;
        var pop = world.SystemOf<PopulationSystem>();
        int site = -1;
        if (pop != null && !payment.Claimant.IsNone && world.Characters.TryResolveNext(payment.Claimant, out int slot))
            site = pop.Data.TownAt(world.Characters.Previous[slot].Position);
        string targetName = payment.Target.IsNone ? "a wanted outlaw" : world.Characters.NameOf(payment.Target);
        if (string.IsNullOrWhiteSpace(targetName)) targetName = "a wanted outlaw";
        if (!_firstBounty)
        {
            _firstBounty = true;
            Kmm.Log("reputation", $"first IBountyPaymentObserver ok: {targetName} for {payment.Amount} cats (town={site})");
        }
        Kmm.Log("reputation", $"acted bounty_paid target={targetName} amount={payment.Amount} faction={payment.PayingFaction} town={site}");
        if (payment.Amount >= _c.MinBountyRumor)
            KmmEvents.Publish(world, "bounty_paid", payment.PayingFaction, site, payment.Amount, targetName);
    }

    public void RelationChanged(World world, in RelationChange change)
    {
        if (!_c.Enabled) return;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null || change.Faction < 0 || change.Faction >= pop.Data.Factions.Count) return;
        if (pop.Data.Factions[change.Faction].NotReal) return;
        if (!pop.Data.IsPlayerFaction(world, change.Towards)) return;

        bool becameHostile = change.Before > _c.HostileThreshold && change.After <= _c.HostileThreshold;
        bool becameAllied = change.Before < _c.AlliedThreshold && change.After >= _c.AlliedThreshold;
        if (!becameHostile && !becameAllied) return;

        _relShocksDay++;
        string kind = becameHostile ? "rel_hostile" : "rel_allied";
        if (!_firstRel)
        {
            _firstRel = true;
            Kmm.Log("reputation", $"first IRelationChangeObserver ok: {kind} faction={change.Faction} {change.Before:0}->{change.After:0}");
        }
        Kmm.Log("reputation", $"acted {kind} faction={change.Faction} ({pop.Data.FactionRecord(change.Faction).Name}) {change.Before:0}->{change.After:0} cause={change.Cause.Type}");
        KmmEvents.Publish(world, kind, change.Faction, -1, change.After, change.Cause.Type.ToString());
    }

    public void OnWarChanged(World world)
    {
        if (!_c.Enabled) return;
        var current = new HashSet<int>();
        foreach (var w in world.Players.Wars.All)
        {
            current.Add(w.Id);
            if (!State.KnownWars.Contains(w.Id))
            {
                State.KnownWars.Add(w.Id);
                _warsDay++;
                if (!_firstWar)
                {
                    _firstWar = true;
                    Kmm.Log("reputation", $"first IWarObserver ok: war {w.Id} ({w.LeaderA} vs {w.LeaderB})");
                }
                Kmm.Log("reputation", $"acted war_started id={w.Id} A={w.LeaderA} B={w.LeaderB} name={w.Name}");
                KmmEvents.Publish(world, "war_started", w.LeaderA, w.LeaderB, w.Id, w.Name);
            }
        }
        State.KnownWars.RemoveAll(id => !current.Contains(id));
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int day = (int)Math.Floor(world.GameHours / 24.0);
        if (day == State.LastDay) return;
        if (State.LastDay != int.MinValue)
            Kmm.Log("reputation", $"day {State.LastDay}: bounties={_bountiesDay} total={State.BountiesCount} ({State.TotalBountiesPaid} cats) rel_shocks={_relShocksDay} wars={_warsDay}");
        State.LastDay = day;
        _bountiesDay = _relShocksDay = _warsDay = 0;
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(State.TotalBountiesPaid);
        h.Add(State.BountiesCount);
        foreach (var id in State.KnownWars.OrderBy(x => x)) h.Add(id);
    }
}
