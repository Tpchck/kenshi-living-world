using Kmm.Meitou.Features.Director;
using Kmm.Meitou.Features.Economy;
using Kmm.Meitou.Features.Siege;
using Meitou.Data.Fcs;
using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Crime;
using Meitou.Simulation.Dialogue;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;
using Meitou.Simulation.Trading;

namespace Kmm.Meitou.Features.Contracts;

public sealed class ContractRec
{
    public int Id { get; set; }
    public string Kind { get; set; } = "";         // relief | nemesis | siege_bounty | relic_intercept | caravan_raid | caravan_escort | racket_cleanup | blockade_runner
    public string Title { get; set; } = "";
    public string Detail { get; set; } = "";
    public string TargetName { get; set; } = "";
    public string Category { get; set; } = "";     // food | weapons | armour | contraband
    public int FactionIdx { get; set; } = -1;
    public int GangFactionIdx { get; set; } = -1;
    public int Site { get; set; } = -1;
    public long RewardCats { get; set; }
    public float X { get; set; }
    public float Z { get; set; }
    public bool HasPos { get; set; }
    public bool Accepted { get; set; }
    public int ExpiresDay { get; set; }
    public int Progress { get; set; }
    public int Goal { get; set; } = 1;
}

public sealed class ContractsState
{
    public int NextId { get; set; } = 1;
    public int LastHour { get; set; } = int.MinValue;
    public int CompletedCount { get; set; }
    public List<ContractRec> Items { get; set; } = new();
}

/// <summary>
/// Dynamic Living World Contracts (Feature #21): turns live crises (shortages, sieges, high-rank Nemeses,
/// returning rival relic expeditions) into playable, rewarding contracts with map markers, dialogue quotes,
/// and direct Chronicle accept/drop buttons. Toggled via MOD SETTINGS (DynamicContracts).
/// </summary>
sealed class ContractsFeature : IKmmFeature
{
    public string Id => "contracts";
    internal sealed record ContractRow(int Id, string Kind, string Title, string Detail, long RewardCats, bool Accepted, int Progress, int Goal, int ExpiresDay, float X, float Z, bool HasPos);
    static volatile ContractRow[] _snapshot = Array.Empty<ContractRow>();
    internal static volatile int AvailableCount;
    internal static volatile int AcceptedCount;
    internal static ContractRow[] ReadBoard() => _snapshot;
    internal static void Publish(List<ContractRec> items)
    {
        if (items.Count == 0)
        {
            _snapshot = Array.Empty<ContractRow>();
            AvailableCount = 0;
            AcceptedCount = 0;
            return;
        }
        var arr = new ContractRow[items.Count];
        int avail = 0, acc = 0;
        for (int i = 0; i < items.Count; i++)
        {
            var r = items[i];
            if (r.Accepted) acc++; else avail++;
            arr[i] = new ContractRow(r.Id, r.Kind, r.Title, r.Detail, r.RewardCats, r.Accepted, r.Progress, r.Goal, r.ExpiresDay, r.X, r.Z, r.HasPos);
        }
        _snapshot = arr;
        AvailableCount = avail;
        AcceptedCount = acc;
    }

    public void Register(ModContext c) => c.AddSystem("kmm.contracts", _ => new ContractsSystem(), SystemAnchor.End);
}

sealed class ContractsSystem : KmmStateSystem<ContractsState>, ITickSystem, IModSaveData, ITradeObserver, IBountyPaymentObserver, IWorldReady, IStateHashed
{
    const int MaxAvailable = 4;
    const int MaxAccepted = 2;
    readonly object _gate = new();
    long _evCursor;
    bool _firstGen, _firstAccept, _firstDone;

    public void Ready(World world, bool fromSave)
    {
        _evCursor = 0;
        lock (_gate) ContractsFeature.Publish(State.Items);
        Kmm.Log("contracts", $"ready fromSave={fromSave} items={State.Items.Count} completed={State.CompletedCount}");
    }

    static string ClassifyItem(PopulationData data, string recordId)
    {
        var rec = data.Db.Find(recordId);
        if (rec == null) return "";
        if (rec.Type == FcsRecordType.Weapon || rec.Type == FcsRecordType.Crossbow) return "weapons";
        if (rec.Type == FcsRecordType.Armour) return "armour";
        string nm = rec.Name ?? "";
        if (nm.Contains("hashish", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("grog", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("sake", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("rum", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("first aid", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("medkit", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("splint", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("repair kit", StringComparison.OrdinalIgnoreCase))
            return "contraband";
        if (rec.Type == FcsRecordType.Item && (nm.Contains("bread", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("meat", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("ration", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("rice", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("dustwich", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("gohan", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("chew", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("grain", StringComparison.OrdinalIgnoreCase)
            || nm.Contains("cactus", StringComparison.OrdinalIgnoreCase)))
            return "food";
        return "";
    }

    public void Traded(World world, in TradeSale sale)
    {
        if (!KmmSettings.Instance.DynamicContracts || sale.Buyback || sale.Units <= 0 || sale.Kind != TradeSaleKind.WindowSell) return;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null) return;
        int site = sale.Seller.Squad >= 0 && world.Squads.Find(sale.Seller.Squad) is { Town: >= 0 } ss ? ss.Town : -1;
        if (site < 0 && sale.Buyer.Squad >= 0 && world.Squads.Find(sale.Buyer.Squad) is { Town: >= 0 } bs) site = bs.Town;
        if (site < 0) return;
        string cat = ClassifyItem(pop.Data, sale.Record);
        if (string.IsNullOrEmpty(cat)) return;

        List<ContractRec>? done = null;
        lock (_gate)
        {
            for (int i = 0; i < State.Items.Count; i++)
            {
                var c = State.Items[i];
                if (!c.Accepted || c.Site != site) continue;
                if (c.Kind == "relief")
                {
                    if (!string.Equals(c.Category, cat, StringComparison.OrdinalIgnoreCase)) continue;
                }
                else if (c.Kind == "blockade_runner")
                {
                    if (cat != "food" && cat != "contraband") continue;
                }
                else continue;
                c.Progress = Math.Min(c.Goal, c.Progress + sale.Units);
                if (c.Progress >= c.Goal) (done ??= new()).Add(c);
            }
            if (done != null)
            {
                foreach (var c in done) State.Items.Remove(c);
                ContractsFeature.Publish(State.Items);
            }
        }
        if (done != null)
            foreach (var c in done) Complete(world, pop, c);
    }

    public void BountyPaid(World world, in BountyPayment payment)
    {
        if (!KmmSettings.Instance.DynamicContracts || payment.Amount <= 0) return;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null) return;

        List<ContractRec>? done = null;
        lock (_gate)
        {
            for (int i = 0; i < State.Items.Count; i++)
            {
                var c = State.Items[i];
                if (!c.Accepted || (c.Kind != "siege_bounty" && c.Kind != "racket_cleanup")) continue;
                if (c.FactionIdx >= 0 && payment.PayingFaction >= 0 && c.FactionIdx != payment.PayingFaction) continue;
                c.Progress++;
                if (c.Progress >= c.Goal) (done ??= new()).Add(c);
            }
            if (done != null)
            {
                foreach (var c in done) State.Items.Remove(c);
                ContractsFeature.Publish(State.Items);
            }
        }
        if (done != null)
            foreach (var c in done) Complete(world, pop, c);
    }

    void Complete(World world, PopulationSystem pop, ContractRec c)
    {
        if (c.RewardCats > 0) world.Player.Money += c.RewardCats;
        State.CompletedCount++;
        if (c.FactionIdx >= 0 && c.FactionIdx < pop.Data.Factions.Count && world.Players.Factions.Count > 0)
        {
            int pf = world.Players.Factions[0].Index;
            float relBoost = c.Kind == "siege_bounty" ? 10f : 8f;
            PlayerRelations.Add(world, pop.Data.Relations, c.FactionIdx, pf, relBoost, new RelationCause(RelationCauseType.Deed), "contract completed");
        }
        KmmEvents.Publish(world, "contract_completed", c.FactionIdx, c.Site, c.RewardCats, c.Title);
        if (!_firstDone) { _firstDone = true; Kmm.Log("contracts", $"first contract completed ok: {c.Title} +{c.RewardCats}c"); }
        else Kmm.Log("contracts", $"acted contract_completed '{c.Title}' reward={c.RewardCats}");
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        if (commands.Count > 0) HandleCommands(world, commands);
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null) return;

        // Check KmmEvents for Nemesis defeat, rival expedition destruction, racket/siege triggers, and completions
        int evDay = Math.Max(1, (int)Math.Floor(world.GameHours) / 24 + 1);
        List<ContractRec>? eventDone = null;
        List<string>? eventPosted = null;
        foreach (var e in KmmEvents.Read(world, ref _evCursor))
        {
            if (e.Kind == "rival" && e.Text == "death")
            {
                var rcid = e.A != 0 ? world.LastingIds.Find(new LastingId((ulong)e.A)) : CharacterId.None;
                string rname = !rcid.IsNone ? world.Characters.NameOf(rcid) : "";
                lock (_gate)
                {
                    ContractRec? matched = null;
                    if (!string.IsNullOrEmpty(rname))
                    {
                        for (int i = 0; i < State.Items.Count; i++)
                        {
                            var c = State.Items[i];
                            if (c.Accepted && c.Kind == "nemesis" && string.Equals(c.TargetName, rname, StringComparison.OrdinalIgnoreCase))
                            { matched = c; break; }
                        }
                    }
                    else
                    {
                        for (int i = 0; i < State.Items.Count; i++)
                        {
                            var c = State.Items[i];
                            if (c.Accepted && c.Kind == "nemesis") { matched = c; break; }
                        }
                    }
                    if (matched != null)
                    {
                        matched.Progress = matched.Goal;
                        (eventDone ??= new()).Add(matched);
                        State.Items.Remove(matched);
                        ContractsFeature.Publish(State.Items);
                    }
                }
            }
            else if (e.Kind == "expedition" && e.Text == "lost")
            {
                int lairIdx = (int)e.B;
                string lairName = (lairIdx >= 0 && lairIdx < pop.Data.Sites.Count) ? (pop.Data.Sites[lairIdx].Record?.Name ?? "") : "";
                lock (_gate)
                {
                    ContractRec? matched = null;
                    if (!string.IsNullOrEmpty(lairName) || lairIdx >= 0)
                    {
                        for (int i = 0; i < State.Items.Count; i++)
                        {
                            var c = State.Items[i];
                            if (!c.Accepted || c.Kind != "relic_intercept") continue;
                            if ((lairIdx >= 0 && c.Site == lairIdx) || (!string.IsNullOrEmpty(lairName) && string.Equals(c.TargetName, lairName, StringComparison.OrdinalIgnoreCase)))
                            { matched = c; break; }
                        }
                    }
                    else
                    {
                        for (int i = 0; i < State.Items.Count; i++)
                        {
                            var c = State.Items[i];
                            if (c.Accepted && c.Kind == "relic_intercept") { matched = c; break; }
                        }
                    }
                    if (matched != null)
                    {
                        matched.Progress = matched.Goal;
                        (eventDone ??= new()).Add(matched);
                        State.Items.Remove(matched);
                        ContractsFeature.Publish(State.Items);
                    }
                }
            }
            else if (e.Kind == "caravan_arrived")
            {
                int facIdx = (int)e.A;
                int destSite = (int)e.B;
                lock (_gate)
                {
                    var matched = FindAcceptedEscort(facIdx, destSite);
                    if (matched != null)
                    {
                        matched.Progress = matched.Goal;
                        (eventDone ??= new()).Add(matched);
                        State.Items.Remove(matched);
                        ContractsFeature.Publish(State.Items);
                    }
                }
            }
            else if (e.Kind == "caravan_lost")
            {
                int facIdx = (int)e.A;
                int destSite = (int)e.B;
                ContractRec? failed = null;
                lock (_gate)
                {
                    failed = FindAcceptedEscort(facIdx, destSite);
                    if (failed != null)
                    {
                        State.Items.Remove(failed);
                        ContractsFeature.Publish(State.Items);
                    }
                }
                if (failed != null)
                    Kmm.Log("contracts", $"acted contract_failed '{failed.Title}' reason=caravan_lost");
            }
            else if (e.Kind is "racket_extorted" or "racket_refused")
            {
                if (!KmmSettings.Instance.DynamicContracts) continue;
                int gangIdx = (int)e.A;
                int site = (int)e.B;
                if (site < 0 || site >= pop.Data.Sites.Count) site = FindSiteByName(pop.Data, e.Text);
                if (site < 0 || site >= pop.Data.Sites.Count) continue;
                var srec = pop.Data.Sites[site];
                string town = !string.IsNullOrEmpty(srec.Record?.Name) ? srec.Record!.Name! : (!string.IsNullOrEmpty(e.Text) ? e.Text : "Town");
                int ownerIdx = pop.Data.FactionOfSite(site);
                string gangName = gangIdx >= 0 && gangIdx < pop.Data.Factions.Count ? (pop.Data.FactionRecord(gangIdx).Name ?? "Bandits") : "Bandits";
                var pos = srec.Position;
                lock (_gate)
                {
                    if (TryAddRacketCleanup(site, town, ownerIdx, gangIdx, gangName, pos.X, pos.Z, evDay))
                    {
                        ContractsFeature.Publish(State.Items);
                        (eventPosted ??= new()).Add($"racket_cleanup:{town}");
                    }
                }
            }
            else if (e.Kind == "siege_relief_needed")
            {
                if (!KmmSettings.Instance.DynamicContracts) continue;
                int site = (int)e.B;
                if (site < 0 || site >= pop.Data.Sites.Count) site = FindSiteByName(pop.Data, e.Text);
                if (site < 0 || site >= pop.Data.Sites.Count) continue;
                var srec = pop.Data.Sites[site];
                string town = !string.IsNullOrEmpty(srec.Record?.Name) ? srec.Record!.Name! : (!string.IsNullOrEmpty(e.Text) ? e.Text : "Town");
                var pos = srec.Position;
                lock (_gate)
                {
                    if (TryAddBlockadeRunner(pop.Data, site, town, pos.X, pos.Z, evDay))
                    {
                        ContractsFeature.Publish(State.Items);
                        (eventPosted ??= new()).Add($"blockade_runner:{town}");
                    }
                }
            }
            else if (e.Kind == "boss_down")
            {
                int gangIdx = (int)e.A;
                if (gangIdx < 0) continue;
                lock (_gate)
                {
                    List<ContractRec>? matched = null;
                    for (int i = 0; i < State.Items.Count; i++)
                    {
                        var c = State.Items[i];
                        if (c.Accepted && c.Kind == "racket_cleanup" && c.GangFactionIdx == gangIdx)
                            (matched ??= new()).Add(c);
                    }
                    if (matched != null)
                    {
                        for (int i = 0; i < matched.Count; i++)
                        {
                            var c = matched[i];
                            c.Progress = c.Goal;
                            (eventDone ??= new()).Add(c);
                            State.Items.Remove(c);
                        }
                        ContractsFeature.Publish(State.Items);
                    }
                }
            }
            else if (e.Kind == "siege_end" && e.Text is "held" or "sacked" or "truce")
            {
                int attacker = (int)e.A;
                int site = (int)e.B;
                if (attacker < 0 || site < 0) continue;
                lock (_gate)
                {
                    List<ContractRec>? matched = null;
                    for (int i = 0; i < State.Items.Count; i++)
                    {
                        var c = State.Items[i];
                        if (c.Accepted && c.Kind == "racket_cleanup" && c.GangFactionIdx == attacker && c.Site == site)
                            (matched ??= new()).Add(c);
                    }
                    if (matched != null)
                    {
                        for (int i = 0; i < matched.Count; i++)
                        {
                            var c = matched[i];
                            c.Progress = c.Goal;
                            (eventDone ??= new()).Add(c);
                            State.Items.Remove(c);
                        }
                        ContractsFeature.Publish(State.Items);
                    }
                }
            }
        }
        if (eventPosted != null)
        {
            for (int i = 0; i < eventPosted.Count; i++)
                Kmm.Log("contracts", $"acted contract_posted {eventPosted[i]}");
            if (!_firstGen) { _firstGen = true; Kmm.Log("contracts", $"first dynamic contracts generated ok: event={eventPosted[0]}"); }
        }
        if (eventDone != null)
            foreach (var c in eventDone) Complete(world, pop, c);

        if (!KmmSettings.Instance.DynamicContracts) return;
        int hour = (int)Math.Floor(world.GameHours);
        if (hour == State.LastHour) return;
        State.LastHour = hour;
        int day = Math.Max(1, hour / 24 + 1);
        RefreshBoard(world, pop, day);
    }

    void HandleCommands(World world, IReadOnlyList<SimCommand> commands)
    {
        DialogueSystem? dlg = null;
        for (int i = 0; i < commands.Count; i++)
        {
            switch (commands[i])
            {
                case AcceptContractCommand acc:
                {
                    string? acceptedTitle = null;
                    lock (_gate)
                    {
                        int curAccepted = State.Items.Count(x => x.Accepted);
                        if (curAccepted >= MaxAccepted) break;
                        var rec = State.Items.FirstOrDefault(x => x.Id == acc.ContractId && !x.Accepted);
                        if (rec == null) break;
                        rec.Accepted = true;
                        acceptedTitle = rec.Title;
                        ContractsFeature.Publish(State.Items);
                    }
                    if (acceptedTitle != null)
                    {
                        KmmEvents.Publish(world, "contract_accepted", -1, -1, 0, acceptedTitle);
                        if (!_firstAccept) { _firstAccept = true; Kmm.Log("contracts", $"first contract accepted ok: {acceptedTitle}"); }
                    }
                    break;
                }
                case AbandonContractCommand drop:
                {
                    lock (_gate)
                    {
                        int idx = State.Items.FindIndex(x => x.Id == drop.ContractId && x.Accepted);
                        if (idx >= 0)
                        {
                            State.Items.RemoveAt(idx);
                            ContractsFeature.Publish(State.Items);
                        }
                    }
                    break;
                }
                case AskContractsCommand ask:
                {
                    dlg ??= world.SystemOf<DialogueSystem>();
                    if (dlg == null || !world.Characters.IsAlive(ask.Npc)) break;
                    string kind = "", title = "", detail = "", target = "";
                    long reward = 0;
                    float tx = 0f, tz = 0f;
                    bool hasPos = false, found = false;
                    lock (_gate)
                    {
                        ContractRec? top = null;
                        int bestPrio = int.MaxValue;
                        for (int j = 0; j < State.Items.Count; j++)
                        {
                            var cand = State.Items[j];
                            if (cand.Accepted) continue;
                            int p = ContractPriority(cand.Kind);
                            if (top == null
                                || p < bestPrio
                                || (p == bestPrio && (cand.RewardCats > top.RewardCats || (cand.RewardCats == top.RewardCats && cand.Id < top.Id))))
                            {
                                top = cand;
                                bestPrio = p;
                            }
                        }
                        if (top != null)
                        {
                            found = true;
                            kind = top.Kind;
                            title = top.Title;
                            detail = top.Detail;
                            target = top.TargetName;
                            reward = top.RewardCats;
                            tx = top.X;
                            tz = top.Z;
                            hasPos = top.HasPos;
                        }
                    }
                    string line;
                    if (!found)
                    {
                        line = "No urgent contracts posted right now — check back once the wastes stir again.";
                    }
                    else
                    {
                        string br = BearingText(world, ask.Npc, tx, tz, hasPos);
                        string pay = reward.ToString("N0", System.Globalization.CultureInfo.InvariantCulture);
                        string place = !string.IsNullOrEmpty(target) ? target : title;
                        line = kind switch
                        {
                            "blockade_runner" => $"Urgent work: {place}{br} is choked under siege — slip past the lines and break the blockade. {detail}. Pays {pay} cats. Check your Chronicle CONTRACTS tab.",
                            "nemesis" => $"Blood money on the board: {title}{br}. {detail}. Bring them down for {pay} cats. Check your Chronicle CONTRACTS tab.",
                            "relic_intercept" => $"High-value snatch: {title}{br}. {detail}. Cut them off for {pay} cats. Check your Chronicle CONTRACTS tab.",
                            "siege_bounty" => $"War work: {place}{br} is paying blade hands. {detail}. Worth {pay} cats. Check your Chronicle CONTRACTS tab.",
                            "racket_cleanup" => $"Gangs are bleeding {place}{br}. {detail}. Clear the pressure for {pay} cats. Check your Chronicle CONTRACTS tab.",
                            "caravan_escort" => $"Road job: {title}{br}. {detail}. Guard the haul for {pay} cats. Check your Chronicle CONTRACTS tab.",
                            "caravan_raid" => $"Dirty coin if you have the stomach: {title}{br}. {detail}. Hit the wagons for {pay} cats. Check your Chronicle CONTRACTS tab.",
                            "relief" => $"Supply run: {place}{br} is hurting for stock. {detail}. Pays {pay} cats. Check your Chronicle CONTRACTS tab.",
                            _ => $"Open contract: {title}{br} — {detail} (pays {pay} cats). Check your Chronicle CONTRACTS tab.",
                        };
                    }
                    dlg.Say(world, ask.Npc, line, new SpeechOptions { OnlyWhenFree = false, Logged = true });
                    break;
                }
            }
        }
    }

    static int ContractPriority(string kind) => kind switch
    {
        "blockade_runner" => 0,
        "nemesis" => 1,
        "relic_intercept" => 2,
        "siege_bounty" => 3,
        "racket_cleanup" => 4,
        "caravan_escort" => 5,
        "caravan_raid" => 6,
        "relief" => 7,
        _ => 8,
    };

    static string BearingText(World world, CharacterId npc, float tx, float tz, bool hasPos)
    {
        if (!hasPos || !float.IsFinite(tx) || !float.IsFinite(tz)) return "";
        if (!world.Characters.TryResolveNext(npc, out int s)) return "";
        var np = world.Characters.Previous[s].Position;
        float dx = tx - np.X, dz = tz - np.Z;
        float dist = MathF.Sqrt(dx * dx + dz * dz);
        if (dist < 1800f) return " nearby";
        // Kenshi world X=east/west, Z=south/north (smaller Z = north)
        double angle = Math.Atan2(dx, -dz) * (180.0 / Math.PI);
        if (angle < 0) angle += 360.0;
        string dir = angle switch
        {
            < 22.5 or >= 337.5 => "north",
            < 67.5 => "northeast",
            < 112.5 => "east",
            < 157.5 => "southeast",
            < 202.5 => "south",
            < 247.5 => "southwest",
            < 292.5 => "west",
            _ => "northwest",
        };
        string far = dist < 12000f ? "not far" : dist < 28000f ? "about a day's march" : "far";
        return $" ({far} {dir})";
    }

    ContractRec? FindAcceptedEscort(int facIdx, int destSite)
    {
        if (destSite >= 0)
        {
            for (int i = 0; i < State.Items.Count; i++)
            {
                var c = State.Items[i];
                if (c.Accepted && c.Kind == "caravan_escort" && c.Site >= 0 && c.Site == destSite)
                    return c;
            }
        }
        if (facIdx >= 0)
        {
            for (int i = 0; i < State.Items.Count; i++)
            {
                var c = State.Items[i];
                if (c.Accepted && c.Kind == "caravan_escort" && (c.Site < 0 || destSite < 0) && c.FactionIdx == facIdx)
                    return c;
            }
        }
        return null;
    }

    int FindSiteByName(PopulationData data, string townName)
    {
        for (int i = 0; i < data.Sites.Count; i++)
            if (string.Equals(data.Sites[i].Record?.Name, townName, StringComparison.OrdinalIgnoreCase)) return i;
        return -1;
    }

    bool TryAddRacketCleanup(int site, string town, int ownerIdx, int gangIdx, string gangName, float x, float z, int day)
    {
        if (State.Items.Count(q => !q.Accepted) >= MaxAvailable) return false;
        if (State.Items.Any(q => q.Kind == "racket_cleanup" && ((site >= 0 && q.Site == site) || string.Equals(q.TargetName, town, StringComparison.OrdinalIgnoreCase))))
            return false;
        State.Items.Add(new ContractRec
        {
            Id = State.NextId++,
            Kind = "racket_cleanup",
            Title = $"Drive Off Extortion: {town}",
            Detail = $"Turn in a bounty or strike {gangName} pressuring {town}",
            TargetName = town,
            FactionIdx = ownerIdx,
            GangFactionIdx = gangIdx,
            Site = site,
            RewardCats = 2800,
            X = x,
            Z = z,
            HasPos = float.IsFinite(x) && float.IsFinite(z),
            ExpiresDay = day + 7,
            Goal = 1,
        });
        return true;
    }

    bool TryAddBlockadeRunner(PopulationData data, int site, string town, float x, float z, int day)
    {
        if (State.Items.Count(q => !q.Accepted) >= MaxAvailable) return false;
        if (State.Items.Any(q => q.Kind == "blockade_runner" && ((site >= 0 && q.Site == site) || string.Equals(q.TargetName, town, StringComparison.OrdinalIgnoreCase))))
            return false;
        int ownerIdx = site >= 0 ? data.FactionOfSite(site) : -1;
        State.Items.Add(new ContractRec
        {
            Id = State.NextId++,
            Kind = "blockade_runner",
            Category = "food",
            Title = $"Break Blockade: {town}",
            Detail = $"Sell 3 food or supplies/contraband items inside besieged {town}",
            TargetName = town,
            FactionIdx = ownerIdx,
            Site = site,
            RewardCats = 3600,
            X = x,
            Z = z,
            HasPos = float.IsFinite(x) && float.IsFinite(z),
            ExpiresDay = day + 5,
            Goal = 3,
        });
        return true;
    }

    void RefreshBoard(World world, PopulationSystem pop, int day)
    {
        var data = pop.Data;
        bool changed = false;
        lock (_gate)
        {
            // 0. Check accepted caravan_raid contracts for destroyed/missing caravans and track caravan_escort positions
            var liveCaravans = DirectorFeature.ReadCaravans();
            for (int i = State.Items.Count - 1; i >= 0; i--)
            {
                var c = State.Items[i];
                if (c.Kind == "caravan_escort")
                {
                    for (int j = 0; j < liveCaravans.Length; j++)
                    {
                        if (!string.Equals(liveCaravans[j].Tag, c.TargetName, StringComparison.Ordinal)) continue;
                        float lx = liveCaravans[j].X, lz = liveCaravans[j].Z;
                        bool hasPos = float.IsFinite(lx) && float.IsFinite(lz);
                        if (c.X != lx || c.Z != lz || c.HasPos != hasPos)
                        {
                            c.X = lx; c.Z = lz; c.HasPos = hasPos;
                            changed = true;
                        }
                        break;
                    }
                    continue;
                }
                if (!c.Accepted || c.Kind != "caravan_raid") continue;
                bool stillAlive = false;
                for (int j = 0; j < liveCaravans.Length; j++)
                    if (string.Equals(liveCaravans[j].Tag, c.TargetName, StringComparison.Ordinal)) { stillAlive = true; c.X = liveCaravans[j].X; c.Z = liveCaravans[j].Z; c.HasPos = float.IsFinite(c.X) && float.IsFinite(c.Z); break; }
                if (!stillAlive)
                {
                    c.Progress = c.Goal;
                    State.Items.RemoveAt(i);
                    changed = true;
                    Complete(world, pop, c);
                }
            }

            // Expire old contracts
            for (int i = State.Items.Count - 1; i >= 0; i--)
            {
                if (State.Items[i].ExpiresDay <= day)
                {
                    State.Items.RemoveAt(i);
                    changed = true;
                }
            }

            int avail = State.Items.Count(x => !x.Accepted);
            // 1. Active siege contractor bounty & blockade runner supply contract
            if (avail < MaxAvailable)
            {
                var sieges = SiegeFeature.ReadIntel();
                for (int i = 0; i < sieges.Length && avail < MaxAvailable; i++)
                {
                    var sg = sieges[i];
                    if (State.Items.Any(x => x.Kind == "siege_bounty" && string.Equals(x.TargetName, sg.Town, StringComparison.OrdinalIgnoreCase))) continue;
                    int site = FindSiteByName(data, sg.Town);
                    int fac = site >= 0 ? data.FactionOfSite(site) : -1;
                    State.Items.Add(new ContractRec
                    {
                        Id = State.NextId++,
                        Kind = "siege_bounty",
                        Title = $"War Contractor: {sg.Town}",
                        Detail = $"Turn in any bounty during the siege by {sg.Attacker}",
                        TargetName = sg.Town,
                        FactionIdx = fac,
                        Site = site,
                        RewardCats = 3200,
                        X = sg.TownX,
                        Z = sg.TownZ,
                        HasPos = float.IsFinite(sg.TownX) && float.IsFinite(sg.TownZ),
                        ExpiresDay = day + 6,
                        Goal = 1,
                    });
                    avail++; changed = true;
                }
                for (int i = 0; i < sieges.Length && avail < MaxAvailable; i++)
                {
                    var sg = sieges[i];
                    if (!sg.AtWalls) continue;
                    int site = FindSiteByName(data, sg.Town);
                    if (TryAddBlockadeRunner(data, site, sg.Town, sg.TownX, sg.TownZ, day))
                    {
                        avail++; changed = true;
                    }
                }
            }

            // 2. High-rank Nemesis bounty
            if (avail < MaxAvailable)
            {
                var nemeses = NemesisFeature.ReadDossier();
                for (int i = 0; i < nemeses.Length && avail < MaxAvailable; i++)
                {
                    var n = nemeses[i];
                    if (n.Rank < 2) continue;
                    if (State.Items.Any(x => x.Kind == "nemesis" && string.Equals(x.TargetName, n.Name, StringComparison.OrdinalIgnoreCase))) continue;
                    State.Items.Add(new ContractRec
                    {
                        Id = State.NextId++,
                        Kind = "nemesis",
                        Title = $"Bounty: {n.Name} (R{n.Rank})",
                        Detail = $"Eliminate your Rank {n.Rank} sworn Nemesis",
                        TargetName = n.Name,
                        RewardCats = 2500L * n.Rank,
                        X = n.X,
                        Z = n.Z,
                        HasPos = n.HasPos,
                        ExpiresDay = day + 10,
                        Goal = 1,
                    });
                    avail++; changed = true;
                }
            }

            // 3. Rival relic expedition intercept
            if (avail < MaxAvailable)
            {
                var exps = RivalsFeature.ReadDossier();
                for (int i = 0; i < exps.Length && avail < MaxAvailable; i++)
                {
                    var ex = exps[i];
                    if (!ex.ReturningWithRelic) continue;
                    if (State.Items.Any(x => x.Kind == "relic_intercept" && string.Equals(x.TargetName, ex.Target, StringComparison.OrdinalIgnoreCase))) continue;
                    State.Items.Add(new ContractRec
                    {
                        Id = State.NextId++,
                        Kind = "relic_intercept",
                        Title = $"Intercept Relic: {ex.Faction}",
                        Detail = $"Relic carrier departing {ex.Target} — track on map",
                        TargetName = ex.Target,
                        RewardCats = 4000,
                        X = ex.X,
                        Z = ex.Z,
                        HasPos = ex.HasPos,
                        ExpiresDay = day + 5,
                        Goal = 1,
                    });
                    avail++; changed = true;
                }
            }

            // 4. Town shortage / food demand relief supply
            if (avail < MaxAvailable)
            {
                var intel = EconomyFeature.ReadIntel();
                for (int i = 0; i < intel.Length && avail < MaxAvailable; i++)
                {
                    var r = intel[i];
                    if (r.IsHot) continue;
                    string cat = r.Detail.Contains("weapons", StringComparison.OrdinalIgnoreCase) ? "weapons"
                        : r.Detail.Contains("armour", StringComparison.OrdinalIgnoreCase) ? "armour"
                        : r.Detail.Contains("contraband", StringComparison.OrdinalIgnoreCase) ? "contraband"
                        : "food";
                    if (State.Items.Any(x => x.Kind == "relief" && string.Equals(x.TargetName, r.Town, StringComparison.OrdinalIgnoreCase))) continue;
                    int site = FindSiteByName(data, r.Town);
                    if (site < 0) continue;
                    var pos = data.Sites[site].Position;
                    int goal = cat == "food" ? 4 : 2;
                    long reward = r.Detail.Contains("SHORTAGE", StringComparison.OrdinalIgnoreCase) ? 2200 : 1600;
                    State.Items.Add(new ContractRec
                    {
                        Id = State.NextId++,
                        Kind = "relief",
                        Title = $"Relief: {r.Town} ({cat})",
                        Detail = $"Sell {goal} {cat} items to traders in {r.Town}",
                        TargetName = r.Town,
                        Category = cat,
                        FactionIdx = data.FactionOfSite(site),
                        Site = site,
                        RewardCats = reward,
                        X = pos.X,
                        Z = pos.Z,
                        HasPos = float.IsFinite(pos.X) && float.IsFinite(pos.Z),
                        ExpiresDay = day + 7,
                        Goal = goal,
                    });
                    avail++; changed = true;
                }
            }

            // 4b. Hostile / rival caravan intercept & friendly/neutral caravan escort contracts
            if (avail < MaxAvailable && liveCaravans.Length > 0 && world.Players.Factions.Count > 0)
            {
                int pf = world.Players.Factions[0].Index;
                for (int i = 0; i < liveCaravans.Length && avail < MaxAvailable; i++)
                {
                    var cv = liveCaravans[i];
                    if (State.Items.Any(x => x.Kind == "caravan_raid" && string.Equals(x.TargetName, cv.Tag, StringComparison.Ordinal))) continue;
                    float rel = pop.Data.Relations.Get(cv.FactionIdx, pf);
                    if (rel > -5f) continue;
                    State.Items.Add(new ContractRec
                    {
                        Id = State.NextId++,
                        Kind = "caravan_raid",
                        Title = $"Ambush Caravan: {cv.Faction}",
                        Detail = $"Intercept hostile {cv.Men}-man supply caravan from {cv.OriginTown}",
                        TargetName = cv.Tag,
                        FactionIdx = cv.FactionIdx,
                        RewardCats = 2600,
                        X = cv.X,
                        Z = cv.Z,
                        HasPos = float.IsFinite(cv.X) && float.IsFinite(cv.Z),
                        ExpiresDay = day + 6,
                        Goal = 1,
                    });
                    avail++; changed = true;
                }

                if (avail < MaxAvailable && !State.Items.Any(x => x.Kind == "caravan_escort"))
                {
                    for (int i = 0; i < liveCaravans.Length; i++)
                    {
                        var cv = liveCaravans[i];
                        float rel = pop.Data.Relations.Get(cv.FactionIdx, pf);
                        if (rel < 0f) continue;
                        State.Items.Add(new ContractRec
                        {
                            Id = State.NextId++,
                            Kind = "caravan_escort",
                            Title = $"Escort Caravan: {cv.Faction}",
                            Detail = $"Guard {cv.Men}-man supply caravan from {cv.OriginTown} to its destination",
                            TargetName = cv.Tag,
                            FactionIdx = cv.FactionIdx,
                            RewardCats = 2200,
                            X = cv.X,
                            Z = cv.Z,
                            HasPos = float.IsFinite(cv.X) && float.IsFinite(cv.Z),
                            ExpiresDay = day + 6,
                            Goal = 1,
                        });
                        avail++; changed = true;
                        break;
                    }
                }
            }

            if (changed)
            {
                ContractsFeature.Publish(State.Items);
                if (!_firstGen && State.Items.Count > 0)
                {
                    _firstGen = true;
                    Kmm.Log("contracts", $"first dynamic contracts generated ok: count={State.Items.Count} top='{State.Items[0].Title}'");
                }
            }
        }
    }

    public void Hash(ref StateHasher h)
    {
        lock (_gate)
        {
            h.Add(State.NextId);
            h.Add(State.CompletedCount);
            h.Add(State.Items.Count);
            foreach (var c in State.Items)
            {
                h.Add(c.Id);
                h.Add(Kmm.Hash(c.Kind));
                h.Add(c.GangFactionIdx);
                h.Add(c.Site);
                h.Add(c.RewardCats);
                h.Add(c.Accepted);
                h.Add(c.Progress);
                h.Add(c.Goal);
                h.Add(c.ExpiresDay);
            }
        }
    }
}
