using Kmm.Meitou.Fates;
using Kmm.Meitou.Features.Economy;
using Kmm.Meitou.Features.Grimdark;
using Kmm.Meitou.Features.Reputation;
using Kmm.Meitou.Features.Warband;
using Meitou.Data.Ui;
using Meitou.Game.Ui;
using Meitou.Game.Ui.Kit;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Items;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Chronicle;

public sealed class ChronicleEntry
{
    public int Day { get; set; }
    public string Kind { get; set; } = "";
    public string Line { get; set; } = "";
}

public sealed class ChronicleState
{
    public List<ChronicleEntry> Entries { get; set; } = new();
    public int MaxEntries { get; set; } = 120;
}

/// <summary>
/// Native Vulkan HUD World Chronicle (v4.0 -> v6.0): adds a compact CHRONICLE utility pill above the Command Dock that toggles a
/// draggable native panel with live World Pulse (wars, coalitions, player outposts) and category filter tabs.
/// </summary>
sealed class ChronicleFeature : IKmmFeature
{
    public string Id => "chronicle";
    static readonly object SnapGate = new();
    static ChronicleEntry[] _snapshot = Array.Empty<ChronicleEntry>();
    static string[] _conflicts = Array.Empty<string>();
    static int _wars, _coalitions, _outposts;
    static int _filterTab; // 0=ALL, 1=WAR, 2=ECON, 3=FAME, 4=OUTPOST, 5=INTEL, 6=DOSSIER
    static readonly string[] Tabs = { "ALL", "WAR", "ECON", "FAME", "OUTPOST", "INTEL", "DOSSIER" };

    internal static void PublishSnapshot(List<ChronicleEntry> entries, int wars, int coalitions, int outposts, string[]? conflicts = null)
    {
        var copy = entries.ToArray();
        lock (SnapGate)
        {
            _snapshot = copy;
            _wars = wars;
            _coalitions = coalitions;
            _outposts = outposts;
            if (conflicts != null) _conflicts = conflicts;
        }
    }

    static (ChronicleEntry[] Items, int Wars, int Coalitions, int Outposts, string[] Conflicts) ReadSnapshot()
    {
        lock (SnapGate) return (_snapshot, _wars, _coalitions, _outposts, _conflicts);
    }

    static bool MatchesTab(string kind, int tab) => tab switch
    {
        1 => kind is "war_started" or "town_taken" or "town_override" or "coalition_formed" or "supply_cut" or "boss_down" or "maimed" or "building_ruined" or "armour_shattered" or "hunter_dispatched" or "siege_end" or "gang_fate" or "rival",
        2 => kind is "shortage" or "heat" or "big_trade" or "watch_bribed" or "masterwork_forged" or "tribute" or "paid" or "expedition",
        3 => kind is "bounty_paid" or "standing_trusted" or "standing_outlaw" or "rel_hostile" or "rel_allied" or "warband_renown" or "recruit_joined" or "recruit_left" or "power_armour_donned" or "blueprint_learned" or "map_read" or "player_imprisoned" or "player_escaped" or "prisoner_freed" or "near_death" or "target_captured" or "audience_held" or "masterwork_forged" or "unique_faction_shift" or "comrade_fallen" or "limb_lost" or "pact" or "rival",
        4 => kind is "outpost_founded" or "outpost_public" or "outpost_tier" or "outpost_lost",
        _ => true,
    };

    public void Register(ModContext c)
    {
        c.AddSystem("kmm.chronicle", ctx => new ChronicleSystem(ctx.Data), SystemAnchor.End);
        c.MeitouUi.AddUtilityPill("chronicle", 20, (hud, canvas, rect) =>
        {
            bool open = c.Interface.IsWindowOpen("chronicle");
            if (canvas.Button("btn_chronicle", rect, "CHRONICLE", selected: open, tooltip: "Open Living World Chronicle"))
            {
                if (open) c.Interface.CloseWindow("chronicle");
                else c.Interface.OpenWindow("chronicle");
            }
        });
        c.MeitouUi.AddPanel("chronicle", new MeitouPanelOptions("WORLD CHRONICLE", 550f, 410f, Draggable: true, Closable: true, HoldPause: false),
            (hud, canvas, rect) =>
            {
                var (allItems, wars, coalitions, outposts, conflicts) = ReadSnapshot();
                float s = canvas.Scale;
                float pad = 10f * s;
                float x = rect.X + pad;
                float w = rect.Width - pad * 2f;
                float y = rect.Y + pad;

                // Live World Pulse + Warband standing header
                string tierName = WarbandFeature.LiveTier switch { 1 => "VETERANS", 2 => "WARBAND", 3 => "LEGEND", _ => "DRIFTERS" };
                float maxWear = GrimdarkCombatFeature.LivePlayerMaxWear;
                string wearTag = maxWear >= 0.10f ? $"  |  ARMOUR: {(1f - maxWear) * 100f:0}%" : "";
                canvas.KeyValue(new UiRect(x, y, w, 18f * s), "WORLD PULSE", $"WARS: {wars}  |  COALITIONS: {coalitions}  |  OUTPOSTS: {outposts}", canvas.Tokens.BrassLight, 11.5f * s);
                y += 20f * s;
                canvas.KeyValue(new UiRect(x, y, w, 18f * s), "WARBAND", $"{tierName} (PWR {WarbandFeature.LivePower:0}){wearTag}  |  LOG: {allItems.Length}", canvas.Tokens.Good, 11.5f * s);
                y += 20f * s;
                if (SurvivalFeature.PlayerInHarshBiome)
                {
                    canvas.Text("ALERT: HARSH BIOME EXPOSURE (+20% hunger, +25% armour wear)", x + 2f * s, y, 10.5f * s, canvas.Tokens.BadBright);
                    y += 18f * s;
                }
                if (maxWear >= 0.22f)
                {
                    canvas.Text("ALERT: ARMOUR HEAVILY BATTERED — rest in a town or outpost to repair", x + 2f * s, y, 10.5f * s, canvas.Tokens.BadBright);
                    y += 18f * s;
                }
                y += 2f * s;

                // Category filter tabs
                float tabGap = 4f * s;
                float tabW = (w - tabGap * (Tabs.Length - 1)) / Tabs.Length;
                float tabH = 22f * s;
                for (int t = 0; t < Tabs.Length; t++)
                {
                    var tr = new UiRect(x + t * (tabW + tabGap), y, tabW, tabH);
                    if (canvas.Button("chr_tab_" + t, tr, Tabs[t], selected: _filterTab == t))
                        _filterTab = t;
                }
                y += tabH + 8f * s;
                canvas.Rule(x, y, w, soft: true);
                y += 6f * s;

                float listH = Math.Max(40f * s, rect.Y + rect.Height - y - pad);
                float rowH = 22f * s;

                if (_filterTab == 5)
                {
                    var intel = EconomyFeature.ReadIntel();
                    float contentH = Math.Max(listH, intel.Length * rowH + 8f * s);
                    float scroll = canvas.BeginScrollWell("chronicle_scroll", new UiRect(x, y, w, listH), contentH);
                    if (intel.Length == 0)
                    {
                        canvas.Text("Markets are calm: no active shortages or watch lockdowns.", x + 6f * s, y + 6f * s, 12f * s, canvas.Tokens.Paper);
                    }
                    else
                    {
                        float ry = y + 4f * s - scroll;
                        for (int i = 0; i < intel.Length; i++)
                        {
                            var r = intel[i];
                            if (ry + rowH >= y && ry <= y + listH)
                                canvas.Text($"{r.Town}: {r.Detail}", x + 6f * s, ry, 11.5f * s, r.IsHot ? canvas.Tokens.BadBright : canvas.Tokens.BrassLight);
                            ry += rowH;
                        }
                    }
                    canvas.EndScrollWell();
                    return;
                }

                if (_filterTab == 6)
                {
                    var nemeses = NemesisFeature.ReadDossier();
                    var exps = RivalsFeature.ReadDossier();
                    int trackedHeads = FatesFeature.HeadOf.Count;
                    int rows = 4 + Math.Max(1, nemeses.Length) + Math.Max(1, exps.Length);
                    float contentH = Math.Max(listH, rows * rowH + 16f * s);
                    float scroll = canvas.BeginScrollWell("chronicle_scroll", new UiRect(x, y, w, listH), contentH);
                    float ry = y + 4f * s - scroll;

                    if (ry + rowH >= y && ry <= y + listH)
                        canvas.Text($"ACTIVE NEMESES ({nemeses.Length})", x + 6f * s, ry, 11.5f * s, canvas.Tokens.BrassLight);
                    ry += rowH;
                    if (nemeses.Length == 0)
                    {
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text("  No sworn enemies tracking you yet.", x + 6f * s, ry, 11f * s, canvas.Tokens.Paper);
                        ry += rowH;
                    }
                    else
                    {
                        foreach (var n in nemeses)
                        {
                            if (ry + rowH >= y && ry <= y + listH)
                                canvas.Text($"  [R{n.Rank}] {n.Name}: {n.Status}", x + 6f * s, ry, 11f * s, n.Hunting ? canvas.Tokens.BadBright : canvas.Tokens.Main);
                            ry += rowH;
                        }
                    }

                    ry += 6f * s;
                    if (ry + rowH >= y && ry <= y + listH)
                        canvas.Text($"RIVAL RELIC EXPEDITIONS ({exps.Length})", x + 6f * s, ry, 11.5f * s, canvas.Tokens.BrassLight);
                    ry += rowH;
                    if (exps.Length == 0)
                    {
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text("  No rival expeditions currently in the field.", x + 6f * s, ry, 11f * s, canvas.Tokens.Paper);
                        ry += rowH;
                    }
                    else
                    {
                        foreach (var ex in exps)
                        {
                            if (ry + rowH >= y && ry <= y + listH)
                                canvas.Text($"  {ex.Faction} -> {ex.Target}: {ex.Status}", x + 6f * s, ry, 11f * s, ex.ReturningWithRelic ? canvas.Tokens.BadBright : canvas.Tokens.Good);
                            ry += rowH;
                        }
                    }

                    ry += 6f * s;
                    if (ry + rowH >= y && ry <= y + listH)
                        canvas.Text($"WORLD FATES TRACKED: {trackedHeads} faction leaders monitored across the map.", x + 6f * s, ry, 11f * s, canvas.Tokens.Paper);

                    canvas.EndScrollWell();
                    return;
                }

                if (_filterTab == 1 && conflicts.Length > 0)
                {
                    for (int i = 0; i < conflicts.Length && i < 3; i++)
                    {
                        canvas.Text($"ACTIVE: {conflicts[i]}", x + 6f * s, y, 11f * s, canvas.Tokens.BadBright);
                        y += 18f * s;
                    }
                    canvas.Rule(x, y, w, soft: true);
                    y += 5f * s;
                    listH = Math.Max(40f * s, rect.Y + rect.Height - y - pad);
                }

                if (_filterTab == 3)
                {
                    var st = ReputationFeature.ReadStandings();
                    if (st.Length > 0)
                    {
                        for (int i = 0; i < st.Length && i < 3; i++)
                        {
                            var r = st[i];
                            canvas.KeyValue(new UiRect(x, y, w, 18f * s), r.Faction.ToUpperInvariant(), r.Status, r.IsGood ? canvas.Tokens.Good : canvas.Tokens.BadBright, 11f * s);
                            y += 19f * s;
                        }
                        canvas.Rule(x, y, w, soft: true);
                        y += 5f * s;
                        listH = Math.Max(40f * s, rect.Y + rect.Height - y - pad);
                    }
                }

                if (_filterTab == 4)
                {
                    var roster = OutpostFeature.ReadRoster();
                    if (roster.Length > 0)
                    {
                        for (int i = 0; i < roster.Length && i < 3; i++)
                        {
                            var o = roster[i];
                            string gate = o.IsPublic ? "PUBLIC TRADE" : "CLOSED";
                            canvas.KeyValue(new UiRect(x, y, w, 18f * s), o.Name.ToUpperInvariant(), $"{o.Tier} ({o.Buildings} bld) | {gate}", o.IsPublic ? canvas.Tokens.Good : canvas.Tokens.BrassLight, 11f * s);
                            y += 19f * s;
                        }
                        canvas.Rule(x, y, w, soft: true);
                        y += 5f * s;
                        listH = Math.Max(40f * s, rect.Y + rect.Height - y - pad);
                    }
                }

                var filtered = new List<ChronicleEntry>(allItems.Length);
                for (int i = allItems.Length - 1; i >= 0; i--)
                    if (MatchesTab(allItems[i].Kind, _filterTab)) filtered.Add(allItems[i]);

                float contentH2 = Math.Max(listH, filtered.Count * rowH + 8f * s);
                float scroll2 = canvas.BeginScrollWell("chronicle_scroll", new UiRect(x, y, w, listH), contentH2);

                if (filtered.Count == 0)
                {
                    canvas.Text("No events recorded in this category yet.", x + 6f * s, y + 6f * s, 12f * s, canvas.Tokens.Paper);
                }
                else
                {
                    float ry = y + 4f * s - scroll2;
                    for (int i = 0; i < filtered.Count; i++)
                    {
                        var e = filtered[i];
                        if (ry + rowH >= y && ry <= y + listH)
                        {
                            var col = e.Kind switch
                            {
                                "war_started" or "town_taken" or "heat" or "standing_outlaw" or "outpost_lost" or "building_ruined" or "player_imprisoned" or "near_death" or "comrade_fallen" or "limb_lost" or "armour_shattered" or "hunter_dispatched" or "rival" => canvas.Tokens.BadBright,
                                "bounty_paid" or "standing_trusted" or "warband_renown" or "outpost_founded" or "outpost_public" or "outpost_tier" or "recruit_joined" or "power_armour_donned" or "blueprint_learned" or "map_read" or "player_escaped" or "prisoner_freed" or "target_captured" or "audience_held" or "masterwork_forged" or "pact" => canvas.Tokens.Good,
                                "shortage" or "coalition_formed" or "supply_cut" or "town_override" or "big_trade" or "watch_bribed" or "siege_end" or "tribute" or "paid" or "gang_fate" or "expedition" => canvas.Tokens.BrassLight,
                                _ => canvas.Tokens.Main,
                            };
                            canvas.Text($"[D{e.Day}] {e.Line}", x + 6f * s, ry, 11.5f * s, col);
                        }
                        ry += rowH;
                    }
                }
                canvas.EndScrollWell();
            });
    }
}

sealed class ChronicleSystem(PopulationData data) : KmmStateSystem<ChronicleState>, ITickSystem, IItemUseObserver, IItemCreatedObserver, ICharacterDeathObserver, ILimbObserver, IModSaveData, IWorldReady, IStateHashed
{
    long _cursor;
    int _lastPulseHour = int.MinValue;
    bool _firstItemUse, _firstCraft, _firstFallen, _firstLimb;

    public void LimbChanged(World world, in LimbChange change)
    {
        if (!change.Lost) return;
        var t = world.Characters;
        if (!t.TryResolveNext(change.Character, out int s) || t.Cold(s) is not { IsPlayer: true }) return;
        string name = t.NameOf(change.Character);
        if (string.IsNullOrEmpty(name)) return;
        if (!_firstLimb) { _firstLimb = true; Kmm.Log("chronicle", $"first ILimbObserver player limb lost ok: {name} {change.PartName}"); }
        int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
        State.Entries.Add(new ChronicleEntry { Day = day, Kind = "limb_lost", Line = $"{name} lost their {change.PartName} ({change.Cause})" });
        while (State.Entries.Count > Math.Max(10, State.MaxEntries)) State.Entries.RemoveAt(0);
        var p = Pulse(world);
        ChronicleFeature.PublishSnapshot(State.Entries, p.Wars, p.Coalitions, p.Outposts, p.Conflicts);
    }

    public void Died(World world, in CharacterDeath death)
    {
        var t = world.Characters;
        if (!t.TryResolveNext(death.Victim, out int s) || t.Cold(s) is not { IsPlayer: true }) return;
        string name = t.NameOf(death.Victim);
        if (string.IsNullOrEmpty(name)) return;
        if (!_firstFallen) { _firstFallen = true; Kmm.Log("chronicle", $"first ICharacterDeathObserver player fallen ok: {name}"); }
        int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
        string by = death.KillerFaction >= 0 ? $" (slain by {FName(world, death.KillerFaction)})" : "";
        State.Entries.Add(new ChronicleEntry { Day = day, Kind = "comrade_fallen", Line = $"Fallen comrade: {name}{by}" });
        while (State.Entries.Count > Math.Max(10, State.MaxEntries)) State.Entries.RemoveAt(0);
        var p = Pulse(world);
        ChronicleFeature.PublishSnapshot(State.Entries, p.Wars, p.Coalitions, p.Outposts, p.Conflicts);
    }

    public void Created(World world, in ItemCreated item)
    {
        if (item.Kind != ItemCreatedKind.Crafted || item.Character.IsNone || item.Item.Level < 75) return;
        var t = world.Characters;
        if (!t.TryResolveNext(item.Character, out int s) || t.Cold(s) is not { IsPlayer: true }) return;
        string itemName = data.Db.Find(item.Item.Record)?.Name ?? item.Item.Record;
        string crafter = t.NameOf(item.Character);
        if (string.IsNullOrEmpty(itemName)) return;
        if (!_firstCraft) { _firstCraft = true; Kmm.Log("chronicle", $"first IItemCreatedObserver masterwork ok: {itemName} lvl={item.Item.Level} by {crafter}"); }
        int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
        State.Entries.Add(new ChronicleEntry { Day = day, Kind = "masterwork_forged", Line = $"Masterwork forged: {itemName} by {crafter}" });
        while (State.Entries.Count > Math.Max(10, State.MaxEntries)) State.Entries.RemoveAt(0);
        var p = Pulse(world);
        ChronicleFeature.PublishSnapshot(State.Entries, p.Wars, p.Coalitions, p.Outposts, p.Conflicts);
    }

    public void ItemUsedUp(World world, in ItemUsed use)
    {
        if (use.Kind is not (ItemUseKind.Blueprint or ItemUseKind.Map)) return;
        string itemName = data.Db.Find(use.Record)?.Name ?? use.Record;
        if (string.IsNullOrEmpty(itemName)) return;
        if (!_firstItemUse) { _firstItemUse = true; Kmm.Log("chronicle", $"first IItemUseObserver ok: kind={use.Kind} item={itemName}"); }
        int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
        string kind = use.Kind == ItemUseKind.Blueprint ? "blueprint_learned" : "map_read";
        string line = use.Kind == ItemUseKind.Blueprint ? $"Blueprint unlocked: {itemName}" : $"Charted map: {itemName}";
        State.Entries.Add(new ChronicleEntry { Day = day, Kind = kind, Line = line });
        while (State.Entries.Count > Math.Max(10, State.MaxEntries)) State.Entries.RemoveAt(0);
        var p = Pulse(world);
        ChronicleFeature.PublishSnapshot(State.Entries, p.Wars, p.Coalitions, p.Outposts, p.Conflicts);
    }

    string FName(World w, int f) => f < 0 || f >= data.Factions.Count ? "Unknown" : data.IsPlayerFaction(w, f) ? "The Nameless" : data.FactionRecord(f).Name;
    string TName(int s) => s >= 0 && s < data.Sites.Count ? (data.Sites[s].Record?.Name ?? "Unknown") : "the wastes";

    (int Wars, int Coalitions, int Outposts, string[] Conflicts) Pulse(World world)
    {
        var list = new List<string>();
        foreach (var w in world.Players.Wars.All)
            list.Add($"{FName(world, w.LeaderA)} vs {FName(world, w.LeaderB)}");
        foreach (var col in world.Players.Coalitions.All)
            list.Add($"Coalition: {(string.IsNullOrWhiteSpace(col.Name) ? "Unnamed" : col.Name)}");
        int outposts = 0;
        foreach (var t in world.Buildings.Towns)
            if (!t.Twin && data.IsPlayerFaction(world, t.Owner)) outposts++;
        return (world.Players.Wars.All.Count, world.Players.Coalitions.All.Count, outposts, list.ToArray());
    }

    public void Ready(World world, bool fromSave)
    {
        var p = Pulse(world);
        ChronicleFeature.PublishSnapshot(State.Entries, p.Wars, p.Coalitions, p.Outposts, p.Conflicts);
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        bool dirty = false;
        int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
        foreach (var e in KmmEvents.Read(world, ref _cursor))
        {
            string? line = e.Kind switch
            {
                "war_started" => $"War broke out: {FName(world, (int)e.A)} vs {FName(world, (int)e.B)}",
                "town_taken" => $"{TName((int)e.B)} fell to {FName(world, (int)e.A)}",
                "town_override" => $"Power shift at {TName((int)e.B)}: {FName(world, (int)e.A)} took control",
                "shortage" => $"{TName((int)e.B)} faces a {e.Text} shortage",
                "heat" => $"Watch crackdown in {TName((int)e.B)} (hot market)",
                "big_trade" => e.A == 1 ? $"Major sale: {e.Text} in {TName((int)e.B)} ({e.Value:0} cats)" : $"Major purchase: {e.Text} in {TName((int)e.B)} ({e.Value:0} cats)",
                "bounty_paid" => $"Bounty collected on {e.Text} ({e.Value:0} cats)",
                "standing_trusted" => $"Trusted Hunter standing earned with {FName(world, (int)e.A)}",
                "standing_outlaw" => $"Marked Notorious Outlaw by {FName(world, (int)e.A)}",
                "coalition_formed" => $"Coalition formed against {FName(world, (int)e.A)} ({e.Text})",
                "supply_cut" => $"{FName(world, (int)e.A)} war supply caravan destroyed",
                "maimed" => $"{FName(world, (int)e.A)} maimed {e.Text}",
                "outpost_founded" => $"Player outpost founded: {e.Text}",
                "outpost_public" => $"Outpost opened to public trade: {e.Text}",
                "outpost_tier" => $"Outpost grew: {e.Text}",
                "outpost_lost" => $"Player outpost lost: {e.Text}",
                "building_ruined" => $"Settlement structure reduced to rubble",
                "rel_hostile" => $"{FName(world, (int)e.A)} declared open hostility",
                "rel_allied" => $"Alliance forged with {FName(world, (int)e.A)}",
                "warband_renown" => $"Warband renown reached tier: {e.Text}",
                "recruit_joined" => $"{e.Text} joined the warband",
                "recruit_left" => $"{e.Text} departed the warband",
                "power_armour_donned" => $"Power Armour donned by {e.Text}",
                "player_imprisoned" => $"{e.Text} was thrown into a cage",
                "player_escaped" => $"{e.Text} broke free from captivity",
                "prisoner_freed" => e.Value > 0 ? $"Bought {e.Text}'s freedom from slavers" : $"Liberated {e.Text} from captivity",
                "near_death" => $"{e.Text} barely survived catastrophic blood loss",
                "target_captured" => $"Captured notable target: {e.Text}",
                "watch_bribed" => $"Watch pacified in {TName((int)e.B)} (heat cooled)",
                "audience_held" => $"Parleyed with {e.Text}",
                "unique_faction_shift" => $"{e.Text} switched allegiance to {FName(world, (int)e.A)}",
                "boss_down" => $"Leader fallen: {e.Text} ({FName(world, (int)e.A)})",
                "armour_shattered" => $"{e.Text}'s armour is heavily battered ({(1.0 - e.Value) * 100.0:0}% integrity) — rest to repair",
                "hunter_dispatched" => $"Hunt launched: {FName(world, (int)e.A)} ({e.Text}) tracking your squad",
                "pact" => $"Diplomatic pact sealed with {FName(world, (int)e.A)} ({e.Value:0} cats)",
                "paid" => $"Tribute paid to {FName(world, (int)e.A)} ({e.Value:0} cats)",
                "siege_end" => e.Text == "sacked" ? $"{TName((int)e.B)} was sacked by {FName(world, (int)e.A)}" : $"{TName((int)e.B)} repelled a siege by {FName(world, (int)e.A)}",
                "tribute" => $"{FName(world, (int)e.A)} extorted {e.Text} from {TName((int)e.B)}",
                "gang_fate" => $"Faction fate: {FName(world, (int)e.A)} is now {e.Text}",
                "expedition" => e.Text switch
                {
                    "back" => $"{FName(world, (int)e.A)} recovered relics from {TName((int)e.B)}",
                    "lost" => $"{FName(world, (int)e.A)} lost an expedition at {TName((int)e.B)}",
                    _ => null,
                },
                "rival" => e.Text switch
                {
                    "return" => $"Nemesis returned (Rank {e.Value:0}) seeking vengeance",
                    "death" => "A sworn Nemesis has finally fallen",
                    "beat" => "A rival bested your squad and grew in notoriety",
                    _ => null,
                },
                _ => null,
            };
            if (line == null) continue;
            State.Entries.Add(new ChronicleEntry { Day = day, Kind = e.Kind, Line = line });
            while (State.Entries.Count > Math.Max(10, State.MaxEntries)) State.Entries.RemoveAt(0);
            dirty = true;
        }
        int hour = (int)Math.Floor(world.GameHours);
        if (dirty || hour != _lastPulseHour)
        {
            _lastPulseHour = hour;
            var p = Pulse(world);
            ChronicleFeature.PublishSnapshot(State.Entries, p.Wars, p.Coalitions, p.Outposts, p.Conflicts);
        }
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(State.Entries.Count);
        foreach (var e in State.Entries) { h.Add(e.Day); h.Add(Kmm.Hash(e.Kind)); h.Add(Kmm.Hash(e.Line)); }
    }
}
