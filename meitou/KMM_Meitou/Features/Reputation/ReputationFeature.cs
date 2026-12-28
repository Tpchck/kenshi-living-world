using System.Collections.Concurrent;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Carrying;
using Meitou.Simulation.Crime;
using Meitou.Simulation.Dialogue;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Locks;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Reputation;

/// <summary>config/reputation.json: tunables for bounty fame, town heat relief, faction standing, and diplomatic threshold shocks.</summary>
public sealed class ReputationConfig
{
    public bool Enabled = true;
    public int MinBountyRumor = 1000;
    public int TrustedHunterBounties = 3;
    public int NotoriousOutlawCrimes = 3;
    public float HostileThreshold = -30f;
    public float AlliedThreshold = 50f;
}

public sealed class ReputationState
{
    public long TotalBountiesPaid;
    public int BountiesCount;
    public int LastDay = int.MinValue;
    public List<int> KnownWars = new();
    public List<int> KnownCoalitions = new();
    public Dictionary<int, int> BountiesByFaction = new();
    public Dictionary<int, int> CrimesByFaction = new();
}

/// <summary>
/// Living-world memory of player deeds: turning in bounties builds fame in bar rumors and cools Town Heat in the watch's city;
/// crossing hostile/allied diplomatic thresholds broadcasts shocks across nearby bars.
/// </summary>
sealed class ReputationFeature : IKmmFeature
{
    public string Id => "reputation";
    internal sealed record StandingRow(string Faction, string Status, bool IsGood);
    static volatile StandingRow[] _standings = Array.Empty<StandingRow>();
    internal static StandingRow[] ReadStandings() => _standings;
    internal static void PublishStandings(List<StandingRow> rows) => _standings = rows.ToArray();
    static long _liveTotalBountiesPaid;
    internal static long LiveTotalBountiesPaid
    {
        get => Interlocked.Read(ref _liveTotalBountiesPaid);
        set => Interlocked.Exchange(ref _liveTotalBountiesPaid, value);
    }
    internal static volatile int LiveOutlawFactions;
    public void Register(ModContext c) => c.AddSystem("kmm.reputation", _ => new ReputationSystem(Kmm.Config<ReputationConfig>("reputation")), SystemAnchor.End);
}

sealed class ReputationSystem : KmmStateSystem<ReputationState>, ITickSystem, IModSaveData, IBountyPaymentObserver, ICrimeObserver, IRelationChangeObserver, IWarObserver, ICoalitionObserver, IBedFilter, ICarryObserver, IDialogueChoiceObserver, IFactionChangeObserver, IWorldReady, IStateHashed
{
    readonly ReputationConfig _c;
    readonly ConcurrentDictionary<int, int> _bountiesCache = new();
    readonly ConcurrentDictionary<int, int> _crimesCache = new();
    long _bountiesDay, _relShocksDay, _warsDay, _coalitionsDay, _evCursor;
    bool _firstBounty, _firstRel, _firstWar, _firstCoalition, _firstCarry, _firstDialog, _firstFacChg;
    int _firstBed;
    int _lastCaptureDay = int.MinValue, _lastAudienceDay = int.MinValue, _lastFacDay = int.MinValue;

    public void FactionChanged(World world, in FactionChange change)
    {
        if (!_c.Enabled || change.After < 0 || change.Before == change.After) return;
        if (world.Uniques.RecordOf(change.Character) == null) return;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null || pop.Data.IsPlayerFaction(world, change.After) || pop.Data.IsPlayerFaction(world, change.Before)) return;
        string name = world.Characters.NameOf(change.Character);
        if (string.IsNullOrEmpty(name)) return;
        if (!_firstFacChg) { _firstFacChg = true; Kmm.Log("reputation", $"first IFactionChangeObserver unique ok: {name} {change.Before}->{change.After}"); }
        int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
        if (day != _lastFacDay)
        {
            _lastFacDay = day;
            KmmEvents.Publish(world, "unique_faction_shift", change.After, -1, 0, name);
        }
    }

    public void ChoicePicked(World world, in DialogueChoiceEvent choice)
    {
        if (!_c.Enabled || choice.Leave) return;
        var t = world.Characters;
        string txt = choice.Text ?? "";
        if (!_firstDialog) { _firstDialog = true; Kmm.Log("reputation", $"first IDialogueChoiceObserver ok: npc={t.NameOf(choice.Npc)}"); }

        // Watch/Pacifier bribe or peace negotiation cools Town Heat in the current city
        if (txt.Contains("bribe", StringComparison.OrdinalIgnoreCase) || txt.Contains("pacif", StringComparison.OrdinalIgnoreCase) || txt.Contains("forgive", StringComparison.OrdinalIgnoreCase))
        {
            var pop = world.SystemOf<PopulationSystem>();
            if (pop != null && t.TryResolveNext(choice.Player, out int ps))
            {
                int site = pop.Data.TownAt(t.Previous[ps].Position);
                if (site >= 0) KmmEvents.Publish(world, "watch_bribed", -1, site, 0, t.NameOf(choice.Npc));
            }
        }

        // Parleying with a unique character records an audience in the Chronicle (max once per day)
        if (world.Uniques.RecordOf(choice.Npc) != null)
        {
            int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
            if (day != _lastAudienceDay)
            {
                _lastAudienceDay = day;
                KmmEvents.Publish(world, "audience_held", -1, -1, 0, t.NameOf(choice.Npc));
            }
        }
    }

    public void CarryChanged(World world, in CarryChange change)
    {
        if (!_c.Enabled || !change.PickedUp) return;
        var t = world.Characters;
        if (!t.TryResolveNext(change.Carrier, out int cs) || t.Cold(cs) is not { IsPlayer: true }) return;
        if (!t.TryResolveNext(change.Carried, out int vs) || t.Cold(vs) is not { IsPlayer: false } vic) return;
        if (world.Uniques.RecordOf(change.Carried) == null) return;
        if (!_firstCarry) { _firstCarry = true; Kmm.Log("reputation", $"first ICarryObserver ok: captured unique {t.NameOf(change.Carried)}"); }
        int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
        if (day != _lastCaptureDay)
        {
            _lastCaptureDay = day;
            KmmEvents.Publish(world, "target_captured", vic.Faction, -1, 0, t.NameOf(change.Carried));
        }
    }

    public ReputationSystem(ReputationConfig c) { _c = c; }

    public bool IsTrustedHunter(int faction) => _c.Enabled && faction >= 0 && _bountiesCache.TryGetValue(faction, out var n) && n >= _c.TrustedHunterBounties;
    public bool IsNotoriousOutlaw(int faction) => _c.Enabled && faction >= 0 && _crimesCache.TryGetValue(faction, out var n) && n >= _c.NotoriousOutlawCrimes && !IsTrustedHunter(faction);

    // ---------- IBedFilter (parallel, pure read): corpses refused beds; outlaws refused faction beds; trusted hunters welcome; public player outposts host friendly visitors ----------
    public bool Allows(World world, in BedAsk ask)
    {
        if (!world.Characters.TryResolveNext(ask.Sleeper, out int s) || world.Characters.Cold(s) is not { } sleeper)
            return ask.Allowed;
        // Corpses must never be placed in beds (prevents 106 FindBedAndPutIn <-> 138 FindADeadGuy pickup/putdown loop)
        if (sleeper.Medical is { Dead: true })
            return false;
        if (!_c.Enabled || ask.Owner < 0) return ask.Allowed;
        if (sleeper.IsPlayer)
        {
            if (IsNotoriousOutlaw(ask.Owner))
            {
                if (Interlocked.Exchange(ref _firstBed, 1) == 0)
                    Kmm.Log("reputation", $"first IBedFilter ok: refused bed to Notorious Outlaw in faction {ask.Owner}");
                return false;
            }
            if (!ask.Allowed && IsTrustedHunter(ask.Owner))
            {
                if (Interlocked.Exchange(ref _firstBed, 1) == 0)
                    Kmm.Log("reputation", $"first IBedFilter ok: granted bed to Trusted Hunter in faction {ask.Owner}");
                return true;
            }
            return ask.Allowed;
        }
        if (!ask.Allowed && OutpostFeature.HasAnyPublicOutpost && sleeper.Fighter?.IsAnimal != true && sleeper.Faction >= 0)
        {
            var pop = world.SystemOf<PopulationSystem>();
            if (pop != null && pop.Data.IsPlayerFaction(world, ask.Owner) && !pop.Data.Relations.IsHostile(sleeper.Faction, ask.Owner))
            {
                if (Interlocked.Exchange(ref _firstBed, 1) == 0)
                    Kmm.Log("reputation", $"first IBedFilter ok: public player outpost hosted friendly visitor from faction {sleeper.Faction}");
                return true;
            }
        }
        return ask.Allowed;
    }

    void RefreshStandings(World world)
    {
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null)
        {
            ReputationFeature.PublishStandings(new());
            ReputationFeature.LiveOutlawFactions = 0;
            ReputationFeature.LiveTotalBountiesPaid = State.TotalBountiesPaid;
            return;
        }
        var rows = new List<ReputationFeature.StandingRow>();
        int outlaws = 0;
        foreach (var kv in _bountiesCache)
        {
            if (kv.Key >= 0 && kv.Key < pop.Data.Factions.Count && kv.Value >= _c.TrustedHunterBounties)
                rows.Add(new(pop.Data.FactionRecord(kv.Key).Name, $"TRUSTED HUNTER ({kv.Value} bounties)", true));
        }
        foreach (var kv in _crimesCache)
        {
            if (kv.Key >= 0 && kv.Key < pop.Data.Factions.Count && kv.Value >= _c.NotoriousOutlawCrimes && !IsTrustedHunter(kv.Key))
            {
                rows.Add(new(pop.Data.FactionRecord(kv.Key).Name, $"NOTORIOUS OUTLAW ({kv.Value} crimes)", false));
                outlaws++;
            }
        }
        ReputationFeature.PublishStandings(rows);
        ReputationFeature.LiveOutlawFactions = outlaws;
        ReputationFeature.LiveTotalBountiesPaid = State.TotalBountiesPaid;
    }

    public void Ready(World world, bool fromSave)
    {
        _evCursor = 0;
        _bountiesDay = _relShocksDay = _warsDay = _coalitionsDay = 0;
        _firstBounty = _firstRel = _firstWar = _firstCoalition = _firstCarry = _firstDialog = _firstFacChg = false;
        _firstBed = 0;
        _lastCaptureDay = int.MinValue;
        _lastAudienceDay = int.MinValue;
        _lastFacDay = int.MinValue;
        _bountiesCache.Clear();
        foreach (var kv in State.BountiesByFaction) _bountiesCache[kv.Key] = kv.Value;
        _crimesCache.Clear();
        foreach (var kv in State.CrimesByFaction) _crimesCache[kv.Key] = kv.Value;
        RefreshStandings(world);
    }

    public void CrimeNoted(World world, in CrimeEvent crime)
    {
        if (!_c.Enabled || (crime.Kind != CrimeEventKind.Witnessed && crime.Kind != CrimeEventKind.Booked)) return;
        if (crime.Faction < 0 || crime.Culprit.IsNone || !world.Characters.IsAlive(crime.Culprit)) return;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null || crime.Faction >= pop.Data.Factions.Count) return;
        var cold = world.Characters.Cold(crime.Culprit.Slot);
        if (cold == null || (!cold.IsPlayer && !pop.Data.IsPlayerFaction(world, cold.Faction))) return;
        int next = State.CrimesByFaction.GetValueOrDefault(crime.Faction) + 1;
        State.CrimesByFaction[crime.Faction] = next;
        _crimesCache[crime.Faction] = next;
        if (next == _c.NotoriousOutlawCrimes)
        {
            Kmm.Log("reputation", $"acted standing_outlaw faction={crime.Faction} crimes={next}");
            KmmEvents.Publish(world, "standing_outlaw", crime.Faction, -1, next, "");
        }
        if (next >= _c.NotoriousOutlawCrimes) RefreshStandings(world);
    }

    public void OnCoalitionChanged(World world)
    {
        if (!_c.Enabled) return;
        var current = new HashSet<int>();
        foreach (var col in world.Players.Coalitions.All)
        {
            current.Add(col.Id);
            if (!State.KnownCoalitions.Contains(col.Id))
            {
                State.KnownCoalitions.Add(col.Id);
                _coalitionsDay++;
                if (!_firstCoalition)
                {
                    _firstCoalition = true;
                    Kmm.Log("reputation", $"first ICoalitionObserver ok: coalition {col.Id} ({col.Name})");
                }
                Kmm.Log("reputation", $"acted coalition_formed id={col.Id} name={col.Name}");
                KmmEvents.Publish(world, "coalition_formed", 0, -1, col.Id, string.IsNullOrWhiteSpace(col.Name) ? "a faction coalition" : col.Name);
            }
        }
        State.KnownCoalitions.RemoveAll(id => !current.Contains(id));
    }

    public void BountyPaid(World world, in BountyPayment payment)
    {
        if (!_c.Enabled || payment.Amount <= 0) return;
        State.TotalBountiesPaid += payment.Amount;
        State.BountiesCount++;
        _bountiesDay++;
        if (payment.PayingFaction >= 0)
        {
            int next = State.BountiesByFaction.GetValueOrDefault(payment.PayingFaction) + 1;
            State.BountiesByFaction[payment.PayingFaction] = next;
            _bountiesCache[payment.PayingFaction] = next;
            if (next == _c.TrustedHunterBounties)
            {
                Kmm.Log("reputation", $"acted standing_trusted faction={payment.PayingFaction} bounties={next}");
                KmmEvents.Publish(world, "standing_trusted", payment.PayingFaction, -1, next, "");
            }
            if (next >= _c.TrustedHunterBounties) RefreshStandings(world);
        }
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
        if (commands.Count > 0)
        {
            DialogueSystem? dlg = null;
            for (int i = 0; i < commands.Count; i++)
            {
                if (commands[i] is not BrokerAmnestyCommand cmd) continue;
                dlg ??= world.SystemOf<DialogueSystem>();
                if (dlg == null || !world.Characters.IsAlive(cmd.Npc)) continue;
                var pop = world.SystemOf<PopulationSystem>();
                int fac = -1;
                if (pop != null && world.Characters.TryResolveNext(cmd.Player, out int ps))
                {
                    int site = pop.Data.TownAt(world.Characters.Previous[ps].Position);
                    if (site >= 0) fac = pop.Data.FactionOfSite(site);
                }
                if (fac < 0 || !State.CrimesByFaction.TryGetValue(fac, out int cr) || cr <= 0)
                {
                    dlg.Say(world, cmd.Npc, "You don't have any active crime strikes with the local Watch.", new SpeechOptions { OnlyWhenFree = false, Logged = false });
                    continue;
                }
                if (world.Player.Money < 4000)
                {
                    dlg.Say(world, cmd.Npc, "Scrubbing a crime strike runs 4,000 cats upfront. Come back when you've got it.", new SpeechOptions { OnlyWhenFree = false, Logged = true });
                    continue;
                }
                world.Player.Money -= 4000;
                int next = cr - 1;
                if (next <= 0) { State.CrimesByFaction.Remove(fac); _crimesCache.TryRemove(fac, out _); }
                else { State.CrimesByFaction[fac] = next; _crimesCache[fac] = next; }
                int siteNow = pop != null && world.Characters.TryResolveNext(cmd.Player, out int ps2) ? pop.Data.TownAt(world.Characters.Previous[ps2].Position) : -1;
                if (siteNow >= 0) KmmEvents.Publish(world, "watch_bribed", fac, siteNow, 4000, world.Characters.NameOf(cmd.Npc));
                RefreshStandings(world);
                dlg.Say(world, cmd.Npc, "Papers scrubbed and witnesses quieted. Your record with the local Watch is cleaner (-1 crime strike, 4,000 cats).", new SpeechOptions { OnlyWhenFree = false, Logged = true });
                Kmm.Log("reputation", $"acted broker_amnesty faction={fac} strikes={cr}->{next} cost=4000");
            }
        }
        if (_c.Enabled)
        {
            foreach (var e in KmmEvents.Read(world, ref _evCursor))
            {
                if (e.Kind != "outpost_raid_repelled") continue;
                int evDay = (int)Math.Floor(world.GameHours / 24.0);
                if (State.LastDay == int.MinValue) State.LastDay = evDay;
                Kmm.Log("reputation", $"acted outpost_defense_reputation day={evDay} attacker={e.A} outpost={e.B} ({e.Text})");
            }
        }
        int day = (int)Math.Floor(world.GameHours / 24.0);
        if (day == State.LastDay) return;
        if (State.LastDay != int.MinValue)
            Kmm.Log("reputation", $"day {State.LastDay}: bounties={_bountiesDay} total={State.BountiesCount} ({State.TotalBountiesPaid} cats) rel_shocks={_relShocksDay} wars={_warsDay}");
        State.LastDay = day;
        _bountiesDay = _relShocksDay = _warsDay = _coalitionsDay = 0;
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(State.TotalBountiesPaid);
        h.Add(State.BountiesCount);
        h.Add(State.LastDay);
        foreach (var id in State.KnownWars.OrderBy(x => x)) h.Add(id);
        foreach (var id in State.KnownCoalitions.OrderBy(x => x)) h.Add(id);
        foreach (var kv in State.BountiesByFaction.OrderBy(x => x.Key)) { h.Add(kv.Key); h.Add(kv.Value); }
        foreach (var kv in State.CrimesByFaction.OrderBy(x => x.Key)) { h.Add(kv.Key); h.Add(kv.Value); }
    }
}
