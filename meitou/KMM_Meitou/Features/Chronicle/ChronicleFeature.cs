using System.Numerics;
using Kmm.Meitou.Fates;
using Kmm.Meitou.Features.Contracts;
using Kmm.Meitou.Features.Diplomacy;
using Kmm.Meitou.Features.Director;
using Kmm.Meitou.Features.Economy;
using Kmm.Meitou.Features.Grimdark;
using Kmm.Meitou.Features.Sanity;
using Kmm.Meitou.Features.Reputation;
using Kmm.Meitou.Features.Siege;
using Kmm.Meitou.Features.Trauma;
using Kmm.Meitou.Features.Warband;
using Meitou.Data.Ui;
using Meitou.Game.Host.Input;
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
    static ChronicleEntry[] _cachedSource = Array.Empty<ChronicleEntry>();
    static ChronicleEntry[] _cachedFiltered = Array.Empty<ChronicleEntry>();
    static int _cachedTab = -1;
    static string[] _conflicts = Array.Empty<string>();
    static volatile string _liveLocation = "The Wastes";
    internal static string LiveLocation => _liveLocation;
    internal static void PublishLocation(string loc) => _liveLocation = string.IsNullOrWhiteSpace(loc) ? "The Wastes" : loc;
    static int _wars, _coalitions, _outposts;
    static int _filterTab; // 0=ALL, 1=WAR, 2=ECON, 3=FAME, 4=OUTPOST, 5=INTEL, 6=DOSSIER, 7=CONTRACTS
    static readonly string[] Tabs = { "ALL", "WAR", "ECON", "FAME", "OUTPOST", "INTEL", "DOSSIER", "JOBS" };
    static readonly string[] TabIds = { "chr_tab_0", "chr_tab_1", "chr_tab_2", "chr_tab_3", "chr_tab_4", "chr_tab_5", "chr_tab_6", "chr_tab_7" };
    static int _tabIntelCnt = -1, _tabDossierCnt = -1, _tabJobsCnt = -1;
    static string _tabIntelLbl = "INTEL", _tabDossierLbl = "DOSSIER", _tabJobsLbl = "JOBS";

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
        1 => kind is "war_started" or "town_taken" or "town_override" or "coalition_formed" or "supply_cut" or "caravan_lost" or "boss_down" or "maimed" or "building_ruined" or "armour_shattered" or "trauma_suffered" or "hunter_dispatched" or "siege_end" or "siege_relief_needed" or "gang_fate" or "rival" or "outpost_raid_repelled" or "outpost_raid_lost" or "battle_summary" or "proximity_alert" or "resolve_tested",
        2 => kind is "shortage" or "caravan_arrived" or "caravan_lost" or "heat" or "big_trade" or "watch_bribed" or "masterwork_forged" or "tribute" or "racket_refused" or "paid" or "expedition",
        3 => kind is "bounty_paid" or "standing_trusted" or "standing_outlaw" or "rel_hostile" or "rel_allied" or "warband_renown" or "recruit_joined" or "recruit_left" or "power_armour_donned" or "blueprint_learned" or "map_read" or "player_imprisoned" or "player_escaped" or "prisoner_freed" or "near_death" or "target_captured" or "audience_held" or "masterwork_forged" or "unique_faction_shift" or "comrade_fallen" or "limb_lost" or "pact" or "rival" or "contract_accepted" or "contract_completed" or "resolve_tested",
        4 => kind is "outpost_founded" or "outpost_public" or "outpost_tier" or "outpost_lost" or "outpost_raid_repelled" or "outpost_raid_lost",
        _ => true,
    };

    internal static void OpenChronicleTab(ModContext c, int tab)
    {
        _filterTab = tab;
        c.Interface.OpenWindow("chronicle");
    }

    internal static (int Wars, int Coalitions, int Outposts, int LogCount) ReadPulse()
    {
        lock (SnapGate) return (_wars, _coalitions, _outposts, _snapshot.Length);
    }

    internal static void ResetUiState()
    {
        lock (SnapGate)
        {
            _cachedSource = Array.Empty<ChronicleEntry>();
            _cachedFiltered = Array.Empty<ChronicleEntry>();
            _cachedTab = -1;
            _wars = 0;
            _coalitions = 0;
            _outposts = 0;
            _conflicts = Array.Empty<string>();
            _snapshot = Array.Empty<ChronicleEntry>();
        }
        _liveLocation = "The Wastes";
        _filterTab = 0;
        KmmCharacterStatusUi.ResetCaches();
    }

    public void Register(ModContext c)
    {
        c.AddSystem("kmm.chronicle", ctx => new ChronicleSystem(ctx.Data), SystemAnchor.End);
        c.AddUi(new KmmCharacterStatusUi(c));
        c.AddKeyAction("kmm.toggle_chronicle", "Toggle World Chronicle", _ =>
        {
            if (c.Interface.IsWindowOpen("chronicle")) c.Interface.CloseWindow("chronicle");
            else c.Interface.OpenWindow("chronicle");
        }, Binding.Of(Key.N));
        c.MeitouUi.AddUtilityPill("chronicle", 20, (hud, canvas, rect) =>
        {
            bool open = c.Interface.IsWindowOpen("chronicle");
            if (canvas.Button("btn_chronicle", rect, "CHRONICLE", selected: open, tooltip: "Open Living World Chronicle (rebindable in Controls)"))
            {
                if (open) c.Interface.CloseWindow("chronicle");
                else c.Interface.OpenWindow("chronicle");
            }
        });
        c.MeitouUi.AddPanel("chronicle", new MeitouPanelOptions("WORLD CHRONICLE", 610f, 430f, Draggable: true, Closable: true, HoldPause: false),
            (hud, canvas, rect) =>
            {
                var (allItems, wars, coalitions, outposts, conflicts) = ReadSnapshot();
                float s = canvas.Scale;
                float pad = 10f * s;
                float x = rect.X + pad;
                float w = rect.Width - pad * 2f;
                float y = rect.Y + pad;

                // Live World Pulse + Warband standing header + quick overlay toggles
                string tierName = Kmm.IsFeatureEnabled("warband")
                    ? WarbandFeature.LiveTier switch { 1 => "VETERANS", 2 => "WARBAND", 3 => "LEGEND", _ => "DRIFTERS" }
                    : "OFF";
                float maxWear = Kmm.IsFeatureEnabled("grimdark") ? GrimdarkCombatFeature.LivePlayerMaxWear : 0f;
                string wearTag = maxWear >= 0.05f ? $"  |  ARM: {(1f - maxWear) * 100f:0}%" : "";
                float toggleW = 68f * s;
                float toggleGap = 3f * s;
                float hdrW = w - (toggleW * 3f + toggleGap * 2f + 6f * s);
                canvas.KeyValue(new UiRect(x, y, hdrW, 18f * s), "WORLD PULSE", $"W:{wars} C:{coalitions} O:{outposts} · {_liveLocation}", canvas.Tokens.BrassLight, 11f * s);
                if (canvas.Button("chr_tgl_lines", new UiRect(x + hdrW + 6f * s, y, toggleW, 18f * s), "LINES", selected: KmmSettings.Instance.ShowMapLines, tooltip: "Toggle strategic map lines"))
                    KmmSettings.Instance.ShowMapLines = !KmmSettings.Instance.ShowMapLines;
                if (canvas.Button("chr_tgl_marks", new UiRect(x + hdrW + 6f * s + toggleW + toggleGap, y, toggleW, 18f * s), "MARKS", selected: KmmSettings.Instance.ShowMapMarkers, tooltip: "Toggle Living World map markers"))
                    KmmSettings.Instance.ShowMapMarkers = !KmmSettings.Instance.ShowMapMarkers;
                if (canvas.Button("chr_tgl_tags", new UiRect(x + hdrW + 6f * s + (toggleW + toggleGap) * 2f, y, toggleW, 18f * s), "3D TAGS", selected: KmmSettings.Instance.ShowNameTags, tooltip: "Toggle 3D overhead world tags"))
                    KmmSettings.Instance.ShowNameTags = !KmmSettings.Instance.ShowNameTags;
                y += 20f * s;
                canvas.KeyValue(new UiRect(x, y, w, 18f * s), "WARBAND", $"{tierName} (PWR {WarbandFeature.LivePower:0}){wearTag}  |  LOG: {allItems.Length}", canvas.Tokens.Good, 11.5f * s);
                y += 20f * s;
                if (Kmm.IsFeatureEnabled("survival") && SurvivalFeature.PlayerInHarshBiome)
                {
                    canvas.Text("ALERT: HARSH BIOME EXPOSURE (+20% hunger, +25% armour wear)", x + 2f * s, y, 10.5f * s, canvas.Tokens.BadBright);
                    y += 18f * s;
                }
                if (Kmm.IsFeatureEnabled("survival") && KmmSettings.Instance.HarshWeatherHazards && !string.IsNullOrEmpty(SurvivalFeature.LiveExposedWarning))
                {
                    canvas.Text("WEATHER ALERT: " + SurvivalFeature.LiveExposedWarning, x + 2f * s, y, 10.5f * s, canvas.Tokens.BadBright);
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
                int intelCnt = Kmm.IsFeatureEnabled("economy") ? EconomyFeature.ReadIntel().Length : 0;
                int dossierCnt = (Kmm.IsFeatureEnabled("nemesis") ? NemesisFeature.ReadDossier().Length : 0)
                    + (Kmm.IsFeatureEnabled("siege") ? SiegeFeature.ReadIntel().Length : 0);
                int jobsCnt = Kmm.IsFeatureEnabled("contracts") ? ContractsFeature.ReadBoard().Length : 0;
                if (intelCnt != _tabIntelCnt) { _tabIntelCnt = intelCnt; _tabIntelLbl = intelCnt > 0 ? $"INTEL ({intelCnt})" : "INTEL"; }
                if (dossierCnt != _tabDossierCnt) { _tabDossierCnt = dossierCnt; _tabDossierLbl = dossierCnt > 0 ? $"DOSSIER ({dossierCnt})" : "DOSSIER"; }
                if (jobsCnt != _tabJobsCnt) { _tabJobsCnt = jobsCnt; _tabJobsLbl = jobsCnt > 0 ? $"JOBS ({jobsCnt})" : "JOBS"; }
                for (int t = 0; t < Tabs.Length; t++)
                {
                    var tr = new UiRect(x + t * (tabW + tabGap), y, tabW, tabH);
                    string label = t switch
                    {
                        5 => _tabIntelLbl,
                        6 => _tabDossierLbl,
                        7 => _tabJobsLbl,
                        _ => Tabs[t],
                    };
                    if (canvas.Button(TabIds[t], tr, label, selected: _filterTab == t))
                        _filterTab = t;
                }
                y += tabH + 8f * s;
                canvas.Rule(x, y, w, soft: true);
                y += 6f * s;

                float listH = Math.Max(40f * s, rect.Y + rect.Height - y - pad);
                float rowH = 22f * s;

                if (_filterTab == 5)
                {
                    var intel = Kmm.IsFeatureEnabled("economy") ? EconomyFeature.ReadIntel() : Array.Empty<EconomyFeature.MarketIntelRow>();
                    var caravans = Kmm.IsFeatureEnabled("director") ? DirectorFeature.ReadCaravans() : Array.Empty<DirectorFeature.CaravanRow>();
                    int shownCars = Math.Min(6, caravans.Length);
                    int totalRows = Math.Max(1, intel.Length) + (shownCars > 0 ? shownCars + 2 : 0);
                    float contentH = Math.Max(listH, totalRows * rowH + 14f * s);
                    float scroll = canvas.BeginScrollWell("chronicle_scroll", new UiRect(x, y, w, listH), contentH);
                    float ry = y + 4f * s - scroll;
                    if (intel.Length == 0)
                    {
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text("Markets are calm: no active shortages or watch lockdowns.", x + 6f * s, ry, 12f * s, canvas.Tokens.Paper);
                        ry += rowH;
                    }
                    else
                    {
                        for (int i = 0; i < intel.Length; i++)
                        {
                            var r = intel[i];
                            if (ry + rowH >= y && ry <= y + listH)
                                canvas.Text($"{r.Town}: {r.Detail}", x + 6f * s, ry, 11.5f * s, r.IsHot ? canvas.Tokens.BadBright : canvas.Tokens.BrassLight);
                            ry += rowH;
                        }
                    }
                    if (shownCars > 0)
                    {
                        ry += 6f * s;
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text($"TRACKED CARAVANS ({caravans.Length} on the roads)", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
                        ry += rowH;
                        for (int i = 0; i < shownCars; i++)
                        {
                            var cv = caravans[i];
                            if (ry + rowH >= y && ry <= y + listH)
                            {
                                string route = !string.IsNullOrEmpty(cv.DestTown) ? $" -> {cv.DestTown}" : "";
                                string cargo = !string.IsNullOrEmpty(cv.Cargo) ? $" [{cv.Cargo}]" : "";
                                canvas.Text($"  {cv.Faction} from {cv.OriginTown}{route}{cargo} ({cv.Men} men)", x + 6f * s, ry, 11f * s, canvas.Tokens.Main);
                            }
                            ry += rowH;
                        }
                    }
                    canvas.EndScrollWell();
                    return;
                }

                if (_filterTab == 6)
                {
                    var pacts = DiplomacyFeature.ReadPacts();
                    var standings = ReputationFeature.ReadStandings();
                    var battles = KmmSettings.Instance.BattleDebriefs ? GrimdarkCombatFeature.ReadBattleReports() : Array.Empty<GrimdarkCombatFeature.BattleReportRow>();
                    var nemeses = NemesisFeature.ReadDossier();
                    var sieges = SiegeFeature.ReadIntel();
                    var hunts = HuntersFeature.ReadDossier();
                    var exps = RivalsFeature.ReadDossier();
                    var rackets = RacketFeature.ReadIntel();
                    var fates = FatesFeature.ReadFates();
                    var territory = Kmm.IsFeatureEnabled("director") ? DirectorFeature.ReadTerritory() : Array.Empty<DirectorFeature.TerritoryRow>();
                    int shownTerr = Math.Min(8, territory.Length);
                    int trackedHeads = FatesFeature.HeadOf.Count;
                    int shownFates = Math.Min(8, fates.Length);
                    int shownBattles = Math.Min(3, battles.Length);
                    int standingRows = (standings.Length > 0 || ReputationFeature.LiveTotalBountiesPaid > 0) ? standings.Length + 2 : 0;
                    int rows = 10 + standingRows + pacts.Length + (shownBattles > 0 ? shownBattles + 2 : 0) + Math.Max(1, nemeses.Length) + sieges.Length + hunts.Length + Math.Max(1, exps.Length) + rackets.Length + (shownTerr > 0 ? shownTerr + 2 : 0) + Math.Max(1, shownFates) + 6;
                    float contentH = Math.Max(listH, rows * rowH + 28f * s);
                    float scroll = canvas.BeginScrollWell("chronicle_scroll", new UiRect(x, y, w, listH), contentH);
                    float ry = y + 4f * s - scroll;

                    if (standingRows > 0)
                    {
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text($"STANDING & BOUNTIES ({ReputationFeature.LiveTotalBountiesPaid:N0}c earned)", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
                        ry += rowH;
                        foreach (var st in standings)
                        {
                            if (ry + rowH >= y && ry <= y + listH)
                                canvas.Text($"  {st.Faction}: {st.Status}", x + 6f * s, ry, 11f * s, st.IsGood ? canvas.Tokens.Good : canvas.Tokens.BadBright);
                            ry += rowH;
                        }
                        ry += 6f * s;
                    }

                    if (shownBattles > 0)
                    {
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text($"RECENT BATTLES ({battles.Length})", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
                        ry += rowH;
                        for (int bi = 0; bi < shownBattles; bi++)
                        {
                            var br = battles[bi];
                            if (ry + rowH >= y && ry <= y + listH)
                            {
                                string koTxt = (br.KosInflicted > 0 || br.KosSuffered > 0) ? $" · KOs {br.KosInflicted}/{br.KosSuffered}" : "";
                                canvas.Text($"  D{br.Day} vs {br.Opponent} ({br.Location}): {br.DmgDealt} dealt / {br.DmgTaken} taken{koTxt}", x + 6f * s, ry, 11f * s, br.DmgDealt >= br.DmgTaken ? canvas.Tokens.Good : canvas.Tokens.BadBright);
                            }
                            ry += rowH;
                        }
                        ry += 6f * s;
                    }

                    if (pacts.Length > 0)
                    {
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text($"ACTIVE PACTS & TRUCES ({pacts.Length})", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
                        ry += rowH;
                        foreach (var pk in pacts)
                        {
                            if (ry + rowH >= y && ry <= y + listH)
                                canvas.Text($"  {pk.Faction}: {pk.Kind} ({pk.DaysLeft}d remaining)", x + 6f * s, ry, 11f * s, canvas.Tokens.Good);
                            ry += rowH;
                        }
                        ry += 6f * s;
                    }

                    if (ry + rowH >= y && ry <= y + listH)
                        canvas.Text($"ACTIVE NEMESES ({nemeses.Length})", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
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
                            {
                                string ep = !string.IsNullOrEmpty(n.Epithet) ? $" {n.Epithet}" : "";
                                string reg = !string.IsNullOrEmpty(n.Region) ? $" · {n.Region}" : "";
                                canvas.Text($"  [R{n.Rank}] {n.Name}{ep} ({n.Faction}{reg}, met {n.Meetings}x): {n.Status}", x + 6f * s, ry, 11f * s, n.Hunting ? canvas.Tokens.BadBright : canvas.Tokens.Main);
                            }
                            ry += rowH;
                        }
                    }

                    if (sieges.Length > 0)
                    {
                        ry += 6f * s;
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text($"ACTIVE SIEGES ({sieges.Length})", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
                        ry += rowH;
                        foreach (var sg in sieges)
                        {
                            if (ry + rowH >= y && ry <= y + listH)
                                canvas.Text($"  {sg.Town}: {(sg.AtWalls ? "AT WALLS" : "MARCHING")} — {sg.Attacker}", x + 6f * s, ry, 11f * s, sg.AtWalls ? canvas.Tokens.BadBright : canvas.Tokens.BrassLight);
                            ry += rowH;
                        }
                    }

                    if (hunts.Length > 0)
                    {
                        ry += 6f * s;
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text($"ACTIVE HUNTS ({hunts.Length})", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
                        ry += rowH;
                        foreach (var ht in hunts)
                        {
                            if (ry + rowH >= y && ry <= y + listH)
                                canvas.Text($"  {ht.HunterFaction} -> {ht.PreyLabel}", x + 6f * s, ry, 11f * s, ht.OnPlayer ? canvas.Tokens.BadBright : canvas.Tokens.Main);
                            ry += rowH;
                        }
                    }

                    ry += 6f * s;
                    if (ry + rowH >= y && ry <= y + listH)
                        canvas.Text($"RIVAL RELIC EXPEDITIONS ({exps.Length})", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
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
                            {
                                string relicSuffix = !ex.IsChampion && ex.ReturningWithRelic && !string.IsNullOrEmpty(ex.RelicName) ? $" [{ex.RelicName}]" : "";
                                var ecol = ex.IsChampion ? canvas.Tokens.BrassLight : (ex.ReturningWithRelic ? canvas.Tokens.BadBright : canvas.Tokens.Good);
                                canvas.Text($"  {ex.Faction} -> {ex.Target}: {ex.Status}{relicSuffix}", x + 6f * s, ry, 11f * s, ecol);
                            }
                            ry += rowH;
                        }
                    }

                    if (rackets.Length > 0)
                    {
                        ry += 6f * s;
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text($"GANG EXTORTION ({rackets.Length})", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
                        ry += rowH;
                        foreach (var rk in rackets)
                        {
                            if (ry + rowH >= y && ry <= y + listH)
                                canvas.Text($"  {rk.Town}: {(rk.OnTheWay ? "enforcers en route" : "recently taxed")} ({rk.Gang})", x + 6f * s, ry, 11f * s, rk.OnTheWay ? canvas.Tokens.BrassLight : canvas.Tokens.Paper);
                            ry += rowH;
                        }
                    }

                    if (shownTerr > 0)
                    {
                        ry += 6f * s;
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text($"TERRITORY & POWER (top {shownTerr} of {territory.Length})", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
                        ry += rowH;
                        for (int i = 0; i < shownTerr; i++)
                        {
                            var tr = territory[i];
                            if (ry + rowH >= y && ry <= y + listH)
                            {
                                string dl = tr.Delta > 0 ? $" (+{tr.Delta})" : tr.Delta < 0 ? $" ({tr.Delta})" : "";
                                var tcol = tr.Delta > 0 ? canvas.Tokens.Good : tr.Delta < 0 ? canvas.Tokens.BadBright : canvas.Tokens.Main;
                                canvas.Text($"  {tr.Faction}: {tr.Towns} towns{dl} · {tr.Platoons} pl, {tr.Men} men", x + 6f * s, ry, 11f * s, tcol);
                            }
                            ry += rowH;
                        }
                    }

                    ry += 6f * s;
                    if (ry + rowH >= y && ry <= y + listH)
                        canvas.Text($"FACTION FATES ({fates.Length} shifted / {trackedHeads} leaders tracked)", x + 6f * s, ry, 11f * s, canvas.Tokens.BrassLight);
                    ry += rowH;
                    if (shownFates == 0)
                    {
                        if (ry + rowH >= y && ry <= y + listH)
                            canvas.Text("  All major factions and gangs still hold steady.", x + 6f * s, ry, 11f * s, canvas.Tokens.Paper);
                    }
                    else
                    {
                        for (int i = 0; i < shownFates; i++)
                        {
                            var f = fates[i];
                            if (ry + rowH >= y && ry <= y + listH)
                            {
                                string days = f.DaysInState > 0 ? $" ({f.DaysInState}d)" : "";
                                canvas.Text($"  {f.Faction} [{f.Level}]: {f.State}{days}", x + 6f * s, ry, 11f * s, canvas.Tokens.Main);
                            }
                            ry += rowH;
                        }
                    }

                    canvas.EndScrollWell();
                    return;
                }

                if (_filterTab == 7)
                {
                    var board = ContractsFeature.ReadBoard();
                    float cardH = 44f * s;
                    float contentH = Math.Max(listH, board.Length * cardH + 12f * s);
                    float scroll = canvas.BeginScrollWell("chronicle_scroll", new UiRect(x, y, w, listH), contentH);
                    if (board.Length == 0)
                    {
                        canvas.Text("No active Living World contracts yet — check back after world events unfold.", x + 6f * s, y + 6f * s, 11.5f * s, canvas.Tokens.Paper);
                    }
                    else
                    {
                        float ry = y + 4f * s - scroll;
                        float btnW = 74f * s;
                        float btnH = 22f * s;
                        for (int i = 0; i < board.Length; i++)
                        {
                            var ct = board[i];
                            if (ry + cardH >= y && ry <= y + listH)
                            {
                                var titleCol = ct.Accepted ? canvas.Tokens.Good : canvas.Tokens.BrassLight;
                                string tag = ct.Accepted ? $" [ACTIVE {ct.Progress}/{ct.Goal}]" : $" [D{ct.ExpiresDay}]";
                                canvas.Text($"{ct.Title}{tag} — {ct.RewardCats:N0}c", x + 6f * s, ry, 11.5f * s, titleCol);
                                canvas.Text(ct.Detail, x + 6f * s, ry + 18f * s, 10.5f * s, canvas.Tokens.Paper);
                                var br = new UiRect(x + w - btnW - 8f * s, ry + 8f * s, btnW, btnH);
                                if (ct.Accepted)
                                {
                                    if (canvas.Button("ct_drop_" + ct.Id, br, "DROP"))
                                        c.Enqueue(new AbandonContractCommand(ct.Id) { Tick = c.Tick + 1 });
                                }
                                else if (ContractsFeature.AcceptedCount < 2)
                                {
                                    if (canvas.Button("ct_acc_" + ct.Id, br, "ACCEPT", selected: true))
                                        c.Enqueue(new AcceptContractCommand(ct.Id) { Tick = c.Tick + 1 });
                                }
                            }
                            ry += cardH;
                        }
                    }
                    canvas.EndScrollWell();
                    return;
                }

                if (_filterTab == 1)
                {
                    var pacts = DiplomacyFeature.ReadPacts();
                    var terr = DirectorFeature.ReadTerritory();
                    int shownLines = 0;
                    if (terr.Length > 0)
                    {
                        canvas.Text("TERRITORY & POWER", x + 6f * s, y, 10.5f * s, canvas.Tokens.BrassLight);
                        y += 16f * s;
                        shownLines++;
                        int showT = Math.Min(6, terr.Length);
                        for (int i = 0; i < showT; i++)
                        {
                            var tr = terr[i];
                            string delta = tr.Delta > 0 ? $" (+{tr.Delta})" : tr.Delta < 0 ? $" ({tr.Delta})" : "";
                            var col = tr.Delta > 0 ? canvas.Tokens.Good : tr.Delta < 0 ? canvas.Tokens.BadBright : canvas.Tokens.Paper;
                            canvas.Text($"  {tr.Faction}: {tr.Towns} towns{delta} · {tr.Men} men", x + 6f * s, y, 10.5f * s, col);
                            y += 16f * s;
                            shownLines++;
                        }
                    }
                    for (int i = 0; i < conflicts.Length && i < 3; i++)
                    {
                        canvas.Text($"ACTIVE: {conflicts[i]}", x + 6f * s, y, 11f * s, canvas.Tokens.BadBright);
                        y += 18f * s;
                        shownLines++;
                    }
                    for (int i = 0; i < pacts.Length && i < 3; i++)
                    {
                        canvas.Text($"PACT: {pacts[i].Faction} ({pacts[i].DaysLeft}d left)", x + 6f * s, y, 11f * s, canvas.Tokens.Good);
                        y += 18f * s;
                        shownLines++;
                    }
                    if (shownLines > 0)
                    {
                        canvas.Rule(x, y, w, soft: true);
                        y += 5f * s;
                        listH = Math.Max(40f * s, rect.Y + rect.Height - y - pad);
                    }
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
                            string raids = o.DefendedCount > 0 ? $" | {o.DefendedCount} defended" : "";
                            canvas.KeyValue(new UiRect(x, y, w, 18f * s), o.Name.ToUpperInvariant(), $"{o.Tier} ({o.Buildings} bld){raids} | {gate}", o.IsPublic ? canvas.Tokens.Good : canvas.Tokens.BrassLight, 11f * s);
                            y += 19f * s;
                        }
                        canvas.Rule(x, y, w, soft: true);
                        y += 5f * s;
                        listH = Math.Max(40f * s, rect.Y + rect.Height - y - pad);
                    }
                }

                ChronicleEntry[] filtered;
                if (!ReferenceEquals(_cachedSource, allItems) || _cachedTab != _filterTab)
                {
                    var tmp = new List<ChronicleEntry>(allItems.Length);
                    for (int i = allItems.Length - 1; i >= 0; i--)
                        if (MatchesTab(allItems[i].Kind, _filterTab)) tmp.Add(allItems[i]);
                    _cachedSource = allItems;
                    _cachedTab = _filterTab;
                    _cachedFiltered = tmp.ToArray();
                }
                filtered = _cachedFiltered;

                float contentH2 = Math.Max(listH, filtered.Length * rowH + 8f * s);
                float scroll2 = canvas.BeginScrollWell("chronicle_scroll", new UiRect(x, y, w, listH), contentH2);

                if (filtered.Length == 0)
                {
                    canvas.Text("No events recorded in this category yet.", x + 6f * s, y + 6f * s, 12f * s, canvas.Tokens.Paper);
                }
                else
                {
                    float ry = y + 4f * s - scroll2;
                    for (int i = 0; i < filtered.Length; i++)
                    {
                        var e = filtered[i];
                        if (ry + rowH >= y && ry <= y + listH)
                        {
                            var col = e.Kind switch
                            {
                                "war_started" or "town_taken" or "heat" or "standing_outlaw" or "outpost_lost" or "building_ruined" or "player_imprisoned" or "near_death" or "comrade_fallen" or "limb_lost" or "armour_shattered" or "trauma_suffered" or "hunter_dispatched" or "siege_relief_needed" or "rival" or "proximity_alert" or "resolve_tested" => canvas.Tokens.BadBright,
                                "bounty_paid" or "standing_trusted" or "warband_renown" or "outpost_founded" or "outpost_public" or "outpost_tier" or "recruit_joined" or "power_armour_donned" or "blueprint_learned" or "map_read" or "player_escaped" or "prisoner_freed" or "target_captured" or "audience_held" or "masterwork_forged" or "pact" or "contract_accepted" or "contract_completed" => canvas.Tokens.Good,
                                "shortage" or "coalition_formed" or "supply_cut" or "town_override" or "big_trade" or "watch_bribed" or "siege_end" or "tribute" or "racket_refused" or "paid" or "gang_fate" or "expedition" => canvas.Tokens.BrassLight,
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

/// <summary>Compact armour integrity, 3D world tags, dialogue replies, character panel dossier, right-click verbs, and building rows.</summary>
sealed class KmmCharacterStatusUi(ModContext mod) : IUiExtension
{
    public string Id => "kmm.chronicle.status";

    public void Register(UiRegistration registration)
    {
        registration.AddCharacterStatus(Status);
        registration.AddItemTooltipLines(ItemLines);
        registration.AddTownPanelLines(TownLines);
        registration.AddMapMarkers(MapMarkers);
        registration.AddMapLines(MapLines);
        registration.AddNameTagOverrides(NameTagOverride);
        registration.AddDialogueReplies(DialogueReplies);
        registration.AddCharacterPanelLines(CharacterPanelLines);
        registration.AddCharacterMenuVerbs(CharacterMenuVerbs);
        registration.AddBuildingRows(BuildingRows);
    }

    static IEnumerable<UiDialogueReply> DialogueReplies(UiDialogueContext ctx)
    {
        if (!KmmSettings.Instance.InteractiveDialogue) return Array.Empty<UiDialogueReply>();
        if (ctx.Npc is not { IsPlayer: false } npc || ctx.Player is not { IsPlayer: true } player)
            return Array.Empty<UiDialogueReply>();
        var list = new List<UiDialogueReply>(3);
        list.Add(new UiDialogueReply("Any word on wars, sieges, or trouble in the wastes?", () =>
        {
            ctx.Enqueue(new AskLocalIntelCommand(npc.Id, player.Id) { Tick = ctx.Tick + 1 });
            ctx.Leave();
        }));
        if (Kmm.IsFeatureEnabled("grimdark") && KmmSettings.Instance.ItemArmourDurability && GrimdarkCombatFeature.LivePlayerMaxWear >= 0.05f)
        {
            list.Add(new UiDialogueReply("Repair my squad's armour (auto-quoted by standing or outpost).", () =>
            {
                ctx.Enqueue(new RepairSquadArmourCommand(npc.Id, player.Id) { Tick = ctx.Tick + 1 });
                ctx.Leave();
            }));
        }
        if (Kmm.IsFeatureEnabled("contracts") && KmmSettings.Instance.DynamicContracts && ContractsFeature.AvailableCount > 0)
        {
            list.Add(new UiDialogueReply("Any contracts or bounties posted locally?", () =>
            {
                ctx.Enqueue(new AskContractsCommand(npc.Id, player.Id) { Tick = ctx.Tick + 1 });
                ctx.Leave();
            }));
        }
        if (Kmm.IsFeatureEnabled("reputation") && ReputationFeature.LiveOutlawFactions > 0 && list.Count < 4)
        {
            list.Add(new UiDialogueReply("Scrub my criminal record with the local Watch (4,000 cats).", () =>
            {
                ctx.Enqueue(new BrokerAmnestyCommand(npc.Id, player.Id) { Tick = ctx.Tick + 1 });
                ctx.Leave();
            }));
        }
        if (list.Count < 3)
        {
            list.Add(new UiDialogueReply("Where are traders paying top cats right now?", () =>
            {
                ctx.Enqueue(new AskTradeTipCommand(npc.Id, player.Id) { Tick = ctx.Tick + 1 });
                ctx.Leave();
            }));
        }
        if (Kmm.IsFeatureEnabled("economy") && EconomyFeature.HasAnyHotTown)
        {
            list.Add(new UiDialogueReply("Bribe the local Watch (1,000 / 1,500 / 2,500 cats by standing).", () =>
            {
                ctx.Enqueue(new CoolWatchHeatCommand(npc.Id, player.Id) { Tick = ctx.Tick + 1 });
                ctx.Leave();
            }));
        }
        return list;
    }

    IEnumerable<UiCharacterLine> CharacterPanelLines(UiCharacterContext ctx)
    {
        if (!KmmSettings.Instance.ShowCharacterPanelIntel) return Array.Empty<UiCharacterLine>();
        var c = ctx.Character;
        List<UiCharacterLine>? list = null;
        if (c.IsPlayer)
        {
            if (Kmm.IsFeatureEnabled("warband") && WarbandFeature.TryGetRank(c.Id, out var rk))
            {
                list ??= new List<UiCharacterLine>(3);
                list.Add(new UiCharacterLine("Rank", $"{rk.Rank} ({rk.Score:0})", Tooltip: "Individual combat rating (Recruit / Fighter / Veteran / Champion / Legend)."));
            }
            float wear = Kmm.IsFeatureEnabled("grimdark") ? GrimdarkCombatFeature.WearOf(c.Id) : 0f;
            if (wear >= 0.02f)
            {
                int integrity = (int)Math.Clamp(MathF.Round((1f - wear) * 100f), 0f, 100f);
                string tier = ArmourDurability.TierName(integrity);
                list ??= new List<UiCharacterLine>(2);
                list.Add(new UiCharacterLine(
                    "Armour Integrity",
                    $"{integrity}% ({tier})",
                    Bar: Math.Clamp(1f - wear, 0f, 1f),
                    Tooltip: wear >= 0.10f
                        ? "Click to Field-Patch Armour (75% field / 100% shelter), or rest in a town or outpost to fully repair."
                        : "Light battlefield wear — recovers while resting.",
                    Press: wear >= 0.10f ? () => ctx.Enqueue(new FieldPatchArmourCommand(c.Id) { Tick = ctx.Tick + 1 }) : null));
            }
            if (Kmm.IsFeatureEnabled("survival") && SurvivalFeature.PlayerInHarshBiome)
            {
                list ??= new List<UiCharacterLine>(2);
                list.Add(new UiCharacterLine(
                    "Exposure",
                    "HARSH",
                    Tooltip: "Harsh edge biome: +20% hunger drain, +25% armour wear."));
            }
            if (Kmm.IsFeatureEnabled("survival") && KmmSettings.Instance.HarshWeatherHazards && SurvivalFeature.TryGetClimate(c.Id, out var cl))
            {
                list ??= new List<UiCharacterLine>(3);
                string foodTxt = cl.HasFood ? "OK" : "LOW";
                string medTxt = cl.HasMeds ? "OK" : "NONE";
                string sunTxt = cl.ScorchingSun ? " · Scorching sun!" : "";
                list.Add(new UiCharacterLine(
                    "Climate Gear",
                    $"Dust {cl.DustPct}% · Acid {cl.AcidPct}% · Burn {cl.BurnPct}% · Gas {cl.GasPct}%",
                    Tooltip: $"Expedition readiness — Food: {foodTxt} · Meds: {medTxt}{sunTxt}"));
                if (cl.Exposed)
                {
                    list.Add(new UiCharacterLine(
                        "Weather Alert",
                        $"{cl.ActiveKind} — EXPOSED ({cl.ActiveProtPct}%)",
                        Tooltip: "Equip regional weather gear (bandana, goggles, dustcoat, swamp/rain hat, mask) or take shelter!"));
                }
            }
            if (Kmm.IsFeatureEnabled("survival") && KmmSettings.Instance.ExpeditionFatigue && SurvivalFeature.FatigueOf(c.Id) is >= 25f and var fat)
            {
                list ??= new List<UiCharacterLine>(3);
                list.Add(new UiCharacterLine(
                    "Fatigue",
                    fat >= 75f ? $"{fat:0}% (EXHAUSTED)" : $"{fat:0}%",
                    Bar: Math.Clamp(fat / 100f, 0f, 1f),
                    Tooltip: fat >= 75f
                        ? "Wasteland Exhaustion (-12% combat speed, +20% hunger). Rest in a bed or town."
                        : "Expedition fatigue — recovers in beds, towns, or outposts."));
            }
            if (Kmm.IsFeatureEnabled("trauma") && TraumaFeature.TryGet(c.Id, out var pTrauma))
            {
                list ??= new List<UiCharacterLine>(3);
                list.Add(new UiCharacterLine(
                    "Trauma",
                    $"{TraumaFeature.SeverityLabel(pTrauma.Severity)} ({pTrauma.HoursLeft:0}h)",
                    Tooltip: "Lingering injury from a severe knockout. Rest in a bed (or your outpost) to recover 3-4x faster."));
            }
            if (Kmm.IsFeatureEnabled("sanity") && KmmSettings.Instance.SanitySystem && SanityFeature.TryGet(c.Id, out var sv) && (sv.Resolve != 0 || sv.Score <= 45f || sv.Score >= 85f || sv.CyberLimbs >= 2))
            {
                list ??= new List<UiCharacterLine>(3);
                string chromeTxt = sv.CyberLimbs > 0 ? $" · {sv.CyberLimbs} Chrome" : "";
                list.Add(new UiCharacterLine(
                    "Sanity",
                    $"{sv.Score:0}% ({SanityFeature.ResolveLabel(sv.Resolve)}){chromeTxt}",
                    Bar: Math.Clamp(sv.Score / 100f, 0f, 1f),
                    Tooltip: sv.Resolve != 0
                        ? $"{SanityFeature.ResolveLabel(sv.Resolve)} — rest in a safe bed or use Tavern Respite in towns/outposts."
                        : "Severe shock triggers a Resolve Check (25% Iron Will / 75% Affliction). Heavy chrome grants Chrome Reflexes (+4-6% speed at 2+ chrome) while lowering sanity cap. Use Tavern Respite in towns/outposts to recover."));
            }
        }
        else
        {
            if (Kmm.IsFeatureEnabled("trauma") && TraumaFeature.TryGet(c.Id, out var nTrauma))
            {
                list ??= new List<UiCharacterLine>(3);
                list.Add(new UiCharacterLine(
                    "Trauma",
                    $"{TraumaFeature.SeverityLabel(nTrauma.Severity)} ({nTrauma.HoursLeft:0}h)",
                    Tooltip: "Weakened from a recent severe knockout."));
            }
            if (Kmm.IsFeatureEnabled("sanity") && KmmSettings.Instance.SanitySystem && SanityFeature.TryGet(c.Id, out var nsv) && (nsv.Resolve != 0 || nsv.CyberLimbs >= 2))
            {
                list ??= new List<UiCharacterLine>(3);
                string chromeTxt = nsv.CyberLimbs > 0 ? $" · {nsv.CyberLimbs} Chrome" : "";
                list.Add(new UiCharacterLine(
                    "Sanity",
                    $"{nsv.Score:0}% ({SanityFeature.ResolveLabel(nsv.Resolve)}){chromeTxt}",
                    Tooltip: "Psychological state under wasteland stress and chrome strain."));
            }
            if (KmmNameTags.TryGet(c.Id, out var tag))
            {
                list ??= new List<UiCharacterLine>(2);
                list.Add(new UiCharacterLine(
                    "Threat",
                    tag.Subtitle,
                    Tooltip: "Click to open Living World Dossier.",
                    Press: () => ChronicleFeature.OpenChronicleTab(mod, 6)));
            }
            if (FatesFeature.LeaderFactionName(c.RecordId) is { } facName)
            {
                list ??= new List<UiCharacterLine>(2);
                list.Add(new UiCharacterLine(
                    "World Fate",
                    $"Leader: {facName}",
                    Tooltip: "Toppling or capturing this leader triggers a Living World faction fate. Click to open Dossier.",
                    Press: () => ChronicleFeature.OpenChronicleTab(mod, 6)));
            }
        }
        return list ?? (IEnumerable<UiCharacterLine>)Array.Empty<UiCharacterLine>();
    }

    static readonly Vector4 ColVerbPatch = new(0.96f, 0.72f, 0.28f, 1f);
    static readonly Vector4 ColVerbDossier = new(0.95f, 0.78f, 0.30f, 1f);

    IEnumerable<UiMenuVerb> CharacterMenuVerbs(UiMenuContext ctx)
    {
        var t = ctx.Target;
        if (t.IsPlayer)
        {
            List<UiMenuVerb>? verbs = null;
            if (Kmm.IsFeatureEnabled("grimdark") && GrimdarkCombatFeature.WearOf(t.Id) >= 0.10f)
            {
                verbs ??= new List<UiMenuVerb>(2);
                verbs.Add(new UiMenuVerb("Field-Patch Armour (+15%)", () => ctx.Enqueue(new FieldPatchArmourCommand(t.Id) { Tick = ctx.Tick + 1 }))
                {
                    Colour = ColVerbPatch,
                });
            }
            if (Kmm.IsFeatureEnabled("sanity") && KmmSettings.Instance.SanitySystem && SanityFeature.TryGet(t.Id, out var sv) && (sv.Score < 75f || sv.Resolve is >= 1 and <= 3))
            {
                verbs ??= new List<UiMenuVerb>(2);
                verbs.Add(new UiMenuVerb("Tavern Respite (-450c, +Sanity)", () => ctx.Enqueue(new TavernRespiteCommand(t.Id) { Tick = ctx.Tick + 1 }))
                {
                    Colour = ColVerbDossier,
                });
            }
            return verbs ?? (IEnumerable<UiMenuVerb>)Array.Empty<UiMenuVerb>();
        }
        if (!t.IsPlayer && (KmmNameTags.TryGet(t.Id, out _) || FatesFeature.LeaderFactionName(t.RecordId) != null))
        {
            return new[]
            {
                new UiMenuVerb("Inspect Living World Dossier", () => ChronicleFeature.OpenChronicleTab(mod, 6))
                {
                    Colour = ColVerbDossier,
                },
            };
        }
        return Array.Empty<UiMenuVerb>();
    }

    IEnumerable<UiBuildingRow> BuildingRows(UiBuildingContext ctx)
    {
        if (!ctx.Building.Owned) return Array.Empty<UiBuildingRow>();
        var roster = OutpostFeature.ReadRoster();
        if (roster.Length == 0) return Array.Empty<UiBuildingRow>();
        var o = roster[0];
        if (roster.Length > 1 && !string.IsNullOrEmpty(ctx.Building.SiteId))
        {
            for (int i = 0; i < roster.Length; i++)
                if (string.Equals(roster[i].Name, ctx.Building.SiteId, StringComparison.OrdinalIgnoreCase)) { o = roster[i]; break; }
        }
        float frac = Math.Clamp(o.Buildings / 15f, 0.1f, 1f);
        return new[]
        {
            new UiBuildingRow("Outpost", frac, $"{o.Tier} ({o.Buildings})",
                o.IsPublic ? "Public trade outpost — click to view Outposts in Chronicle." : "Closed outpost — click to view Outposts in Chronicle.")
            {
                Press = () => ChronicleFeature.OpenChronicleTab(mod, 4),
            },
        };
    }

    static UiNameTagOverride? NameTagOverride(UiNameTagContext ctx)
    {
        if (!KmmSettings.Instance.ShowNameTags) return null;
        if (!KmmNameTags.TryGet(ctx.Character.Id, out var tag)) return null;
        return new UiNameTagOverride
        {
            Visible = tag.ForceVisible ? true : null,
            TextColour = tag.NameColour,
            Subtitle = tag.Subtitle,
            SubtitleColour = tag.SubtitleColour,
        };
    }

    static SiegeFeature.SiegeLine[]? _lastSiegeLines;
    static HuntersFeature.HuntLine[]? _lastHuntLines;
    static RivalsFeature.ExpeditionDossierRow[]? _lastLineExps;
    static UiMapLine[] _cachedLines = Array.Empty<UiMapLine>();
    static readonly Vector4 ColSiegeMarch = new(0.95f, 0.28f, 0.22f, 0.72f);
    static readonly Vector4 ColSiegeWalls = new(1.00f, 0.16f, 0.16f, 0.92f);
    static readonly Vector4 ColHunt = new(0.92f, 0.68f, 0.24f, 0.58f);
    static readonly Vector4 ColHuntPlayer = new(1.00f, 0.42f, 0.12f, 0.88f);
    static readonly Vector4 ColExpLine = new(0.92f, 0.76f, 0.30f, 0.65f);
    static readonly Vector4 ColExpReturnLine = new(0.96f, 0.24f, 0.22f, 0.82f);

    static IEnumerable<UiMapLine> MapLines(UiMapContext ctx)
    {
        if (!KmmSettings.Instance.ShowMapLines) return Array.Empty<UiMapLine>();
        var sieges = SiegeFeature.ReadLines();
        var hunts = HuntersFeature.ReadLines();
        var exps = RivalsFeature.ReadDossier();
        if (ReferenceEquals(sieges, _lastSiegeLines) && ReferenceEquals(hunts, _lastHuntLines) && ReferenceEquals(exps, _lastLineExps))
            return _cachedLines;
        List<UiMapLine>? list = null;
        for (int i = 0; i < sieges.Length && i < 6; i++)
        {
            var s = sieges[i];
            if (MathF.Abs(s.ToX - s.FromX) < 1f && MathF.Abs(s.ToZ - s.FromZ) < 1f) continue;
            list ??= new List<UiMapLine>(16);
            list.Add(new UiMapLine(new[] { new Vector2(s.FromX, s.FromZ), new Vector2(s.ToX, s.ToZ) }, s.AtWalls ? ColSiegeWalls : ColSiegeMarch, s.AtWalls ? 2.8f : 2.2f, FromLevel: 0));
        }
        for (int i = 0; i < hunts.Length && i < 6; i++)
        {
            var h = hunts[i];
            if (MathF.Abs(h.ToX - h.FromX) < 1f && MathF.Abs(h.ToZ - h.FromZ) < 1f) continue;
            list ??= new List<UiMapLine>(16);
            list.Add(new UiMapLine(new[] { new Vector2(h.FromX, h.FromZ), new Vector2(h.ToX, h.ToZ) }, h.OnPlayer ? ColHuntPlayer : ColHunt, h.OnPlayer ? 2.1f : 1.5f, FromLevel: h.OnPlayer ? 0 : 1));
        }
        int expLines = 0;
        for (int i = 0; i < exps.Length && expLines < 4; i++)
        {
            var ex = exps[i];
            if (ex.IsChampion || !ex.HasPos || !ex.HasGoal) continue;
            if (MathF.Abs(ex.GoalX - ex.X) < 1f && MathF.Abs(ex.GoalZ - ex.Z) < 1f) continue;
            list ??= new List<UiMapLine>(16);
            list.Add(new UiMapLine(new[] { new Vector2(ex.X, ex.Z), new Vector2(ex.GoalX, ex.GoalZ) }, ex.ReturningWithRelic ? ColExpReturnLine : ColExpLine, 1.9f, FromLevel: 0));
            expLines++;
        }
        _lastSiegeLines = sieges;
        _lastHuntLines = hunts;
        _lastLineExps = exps;
        _cachedLines = list != null ? list.ToArray() : Array.Empty<UiMapLine>();
        return _cachedLines;
    }

    static EconomyFeature.MarketIntelRow[]? _lastIntel;
    static RivalsFeature.ExpeditionDossierRow[]? _lastExps;
    static SiegeFeature.SiegeIntelRow[]? _lastSieges;
    static NemesisFeature.RivalDossierRow[]? _lastNemeses;
    static RacketFeature.RacketIntelRow[]? _lastRackets;
    static ContractsFeature.ContractRow[]? _lastContracts;
    static UiMapMarker[] _cachedMarkers = Array.Empty<UiMapMarker>();

    internal static void ResetCaches()
    {
        _lastSiegeLines = null;
        _lastHuntLines = null;
        _lastLineExps = null;
        _cachedLines = Array.Empty<UiMapLine>();
        _lastIntel = null;
        _lastExps = null;
        _lastSieges = null;
        _lastNemeses = null;
        _lastRackets = null;
        _lastContracts = null;
        _cachedMarkers = Array.Empty<UiMapMarker>();
    }
    static readonly Vector4 ColContractMark = new(0.28f, 0.90f, 0.56f, 1f);
    static readonly Vector4 ColRelic = new(1f, 0.25f, 0.20f, 1f);
    static readonly Vector4 ColExp = new(0.95f, 0.72f, 0.25f, 1f);
    static readonly Vector4 ColHot = new(0.95f, 0.25f, 0.25f, 0.95f);
    static readonly Vector4 ColShort = new(0.95f, 0.78f, 0.30f, 0.95f);
    static readonly Vector4 ColSiegeMark = new(1.00f, 0.18f, 0.16f, 1f);
    static readonly Vector4 ColNemesisMark = new(1.00f, 0.22f, 0.20f, 1f);
    static readonly Vector4 ColRacketMark = new(0.96f, 0.64f, 0.20f, 0.95f);

    static IEnumerable<UiMapMarker> MapMarkers(UiMapContext ctx)
    {
        if (!KmmSettings.Instance.ShowMapMarkers) return Array.Empty<UiMapMarker>();
        var intel = EconomyFeature.ReadIntel();
        var exps = RivalsFeature.ReadDossier();
        var sieges = SiegeFeature.ReadIntel();
        var nemeses = NemesisFeature.ReadDossier();
        var rackets = RacketFeature.ReadIntel();
        var contracts = ContractsFeature.ReadBoard();
        if (ReferenceEquals(intel, _lastIntel) && ReferenceEquals(exps, _lastExps)
            && ReferenceEquals(sieges, _lastSieges) && ReferenceEquals(nemeses, _lastNemeses)
            && ReferenceEquals(rackets, _lastRackets) && ReferenceEquals(contracts, _lastContracts))
            return _cachedMarkers;
        List<UiMapMarker>? list = null;
        for (int i = 0; i < contracts.Length; i++)
        {
            var ct = contracts[i];
            if (!ct.Accepted || !ct.HasPos) continue;
            list ??= new List<UiMapMarker>(16);
            list.Add(new UiMapMarker(
                new Vector2(ct.X, ct.Z),
                "SmallPlace",
                ColContractMark,
                $"Contract: {ct.Title}",
                $"Contract\t{ct.Title}\nReward\t{ct.RewardCats:N0} cats\nGoal\t{ct.Detail} ({ct.Progress}/{ct.Goal})",
                FromLevel: 0,
                Scale: 1.18f));
        }
        for (int i = 0; i < sieges.Length && i < 6; i++)
        {
            var sg = sieges[i];
            list ??= new List<UiMapMarker>(16);
            list.Add(new UiMapMarker(
                new Vector2(sg.TownX, sg.TownZ),
                "SmallPlace",
                ColSiegeMark,
                sg.AtWalls ? "Under Siege" : "Siege Incoming",
                $"Town\t{sg.Town}\nAttacker\t{sg.Attacker}\nStatus\t{(sg.AtWalls ? "Assault at the walls" : "Army marching")}",
                FromLevel: 0,
                Scale: 1.15f));
        }
        int nemCount = 0;
        for (int i = 0; i < nemeses.Length && nemCount < 4; i++)
        {
            var n = nemeses[i];
            if (!n.Hunting || !n.HasPos) continue;
            string ep = !string.IsNullOrEmpty(n.Epithet) ? $" {n.Epithet}" : "";
            list ??= new List<UiMapMarker>(16);
            list.Add(new UiMapMarker(
                new Vector2(n.X, n.Z),
                "Movement",
                ColNemesisMark,
                $"Nemesis: {n.Name}{ep}",
                $"Sworn Nemesis\t{n.Name}{ep}\nRank\t{n.Rank}\nStatus\t{n.Status}",
                FromLevel: 0,
                Scale: 1.20f));
            nemCount++;
        }
        int expCount = 0;
        for (int i = 0; i < exps.Length && expCount < 4; i++)
        {
            var ex = exps[i];
            if (!ex.HasPos) continue;
            list ??= new List<UiMapMarker>(16);
            string label = ex.IsChampion ? $"{ex.Faction} Relic Champion" : $"{ex.Faction} Expedition";
            string tip = ex.IsChampion
                ? $"Relic Champion\t{ex.Faction}\nRelic\t{(string.IsNullOrEmpty(ex.RelicName) ? "Unknown relic" : ex.RelicName)}\nOrigin\t{ex.Target}"
                : $"Rival Expedition\t{ex.Faction}\nTarget\t{ex.Target}\nStatus\t{ex.Status}{(!string.IsNullOrEmpty(ex.RelicName) ? $"\nRelic\t{ex.RelicName}" : "")}";
            list.Add(new UiMapMarker(
                new Vector2(ex.X, ex.Z),
                "Movement",
                ex.ReturningWithRelic || ex.IsChampion ? ColRelic : ColExp,
                label,
                tip,
                FromLevel: 0,
                Scale: ex.IsChampion ? 1.20f : 1.15f));
            expCount++;
        }
        int rkCount = 0;
        for (int i = 0; i < rackets.Length && rkCount < 4; i++)
        {
            var rk = rackets[i];
            if (!rk.OnTheWay) continue;
            list ??= new List<UiMapMarker>(16);
            list.Add(new UiMapMarker(
                new Vector2(rk.TownX, rk.TownZ),
                "SmallPlace",
                ColRacketMark,
                "Extortion",
                $"Town\t{rk.Town}\nGang\t{rk.Gang}\nStatus\tEnforcers approaching",
                FromLevel: 1,
                Scale: 0.95f));
            rkCount++;
        }
        int townCount = 0;
        HashSet<string>? seenTowns = null;
        for (int i = 0; i < intel.Length && townCount < 8; i++)
        {
            var r = intel[i];
            if (!r.HasMapAlert) continue;
            seenTowns ??= new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            if (!seenTowns.Add(r.Town)) continue;
            list ??= new List<UiMapMarker>(16);
            list.Add(new UiMapMarker(
                new Vector2(r.X, r.Z),
                "SmallPlace",
                r.IsHot ? ColHot : ColShort,
                r.IsHot ? "Watch Lockdown" : "Shortage",
                $"Town\t{r.Town}\nMarket\t{r.Detail}",
                FromLevel: 1,
                Scale: 0.90f));
            townCount++;
        }
        _lastIntel = intel;
        _lastExps = exps;
        _lastSieges = sieges;
        _lastNemeses = nemeses;
        _lastRackets = rackets;
        _lastContracts = contracts;
        _cachedMarkers = list != null ? list.ToArray() : Array.Empty<UiMapMarker>();
        return _cachedMarkers;
    }

    static readonly UiItemTooltipLine[] ForgedLine =
    {
        new("Origin", "Player-forged (full resale)") { After = "Sell value" },
    };

    static readonly UiItemTooltipLine[] PowerArmourLine =
    {
        new("Class", "Ceramite plate (deflects light cuts, resists stagger)"),
    };

    static readonly UiItemTooltipLine[] ForgedPowerArmourLine =
    {
        new("Origin", "Player-forged (full resale)") { After = "Sell value" },
        new("Class", "Ceramite plate (deflects light cuts, resists stagger)"),
    };

    static readonly UiTownLine[] CalmTownLine =
    {
        new("Market", "Calm", "No active shortages or watch crackdowns reported."),
    };

    static IReadOnlyList<UiItemTooltipLine> ItemLines(UiItemTooltipContext ctx)
    {
        if (!KmmSettings.Instance.ShowItemTooltips) return Array.Empty<UiItemTooltipLine>();
        bool forged = ctx.TagOf("KMM_Meitou") == "forged";
        bool power = GrimdarkCombatFeature.IsPowerArmourName(ctx.Name);
        bool hasCond = KmmSettings.Instance.ItemArmourDurability && ArmourDurability.HasTag(ctx);
        if (!hasCond)
        {
            if (forged && power) return ForgedPowerArmourLine;
            if (forged) return ForgedLine;
            if (power) return PowerArmourLine;
            return Array.Empty<UiItemTooltipLine>();
        }
        var condLine = ArmourDurability.TooltipLine(ArmourDurability.Get(ctx));
        var rows = new List<UiItemTooltipLine>(3);
        rows.Add(condLine);
        if (forged) rows.Add(ForgedLine[0]);
        if (power) rows.Add(PowerArmourLine[0]);
        return rows;
    }

    static IReadOnlyList<UiTownLine> TownLines(UiTownContext ctx)
    {
        if (!KmmSettings.Instance.ShowTownIntel) return Array.Empty<UiTownLine>();
        string name = ctx.Town.Name;
        List<UiTownLine>? rows = null;

        var intel = EconomyFeature.ReadIntel();
        for (int i = 0; i < intel.Length; i++)
        {
            var r = intel[i];
            if (!string.Equals(r.Town, name, StringComparison.OrdinalIgnoreCase)) continue;
            rows ??= new List<UiTownLine>(4);
            rows.Add(new UiTownLine("Market", r.IsHot ? "Hot" : "Shortage", $"{r.Town}: {r.Detail}"));
            break;
        }

        var sieges = SiegeFeature.ReadIntel();
        for (int i = 0; i < sieges.Length; i++)
        {
            var sg = sieges[i];
            if (!string.Equals(sg.Town, name, StringComparison.OrdinalIgnoreCase)) continue;
            rows ??= new List<UiTownLine>(4);
            rows.Add(new UiTownLine("Siege", sg.AtWalls ? $"Assault ({sg.Attacker})" : $"March ({sg.Attacker})",
                sg.AtWalls ? $"{sg.Attacker} forces are storming {sg.Town}." : $"{sg.Attacker} army marching on {sg.Town}."));
            break;
        }

        var rackets = RacketFeature.ReadIntel();
        for (int i = 0; i < rackets.Length; i++)
        {
            var rk = rackets[i];
            if (!string.Equals(rk.Town, name, StringComparison.OrdinalIgnoreCase)) continue;
            rows ??= new List<UiTownLine>(4);
            rows.Add(new UiTownLine("Racket", rk.OnTheWay ? "Enforcers" : "Taxed",
                rk.OnTheWay ? $"{rk.Gang} enforcers approaching for tribute." : $"Recently paid tribute to {rk.Gang}."));
            break;
        }

        if (ctx.Owned)
        {
            var roster = OutpostFeature.ReadRoster();
            for (int i = 0; i < roster.Length; i++)
            {
                var o = roster[i];
                if (!string.Equals(o.Name, name, StringComparison.OrdinalIgnoreCase)) continue;
                rows ??= new List<UiTownLine>(4);
                string defNote = o.DefendedCount > 0 ? $" · {o.DefendedCount} raids repelled" : "";
                rows.Add(new UiTownLine("Outpost", $"{o.Tier} ({o.Buildings})",
                    (o.IsPublic ? "Open to public trade and friendly travelers" : "Closed to outsiders") + defNote + "."));
                break;
            }
        }

        return rows ?? (IReadOnlyList<UiTownLine>)CalmTownLine;
    }

    static UiCharacterStatus? Status(UiCharacterContext ctx)
    {
        if (!ctx.Character.IsPlayer) return null;
        float wear = GrimdarkCombatFeature.WearOf(ctx.Character.Id);
        if (wear < 0.05f) return null;
        int integrity = (int)Math.Clamp(MathF.Round((1f - wear) * 100f), 0f, 100f);
        string tierName = WarbandFeature.LiveTier switch { 1 => "Veterans", 2 => "Warband", 3 => "Legend", _ => "Drifters" };
        return UiCharacterStatus.Beside($"ARM {integrity}%", $"Armour Integrity\t{integrity}%\nWarband\t{tierName}");
    }
}

sealed class ChronicleSystem(PopulationData data) : KmmStateSystem<ChronicleState>, ITickSystem, IItemUseObserver, IItemCreatedObserver, ICharacterDeathObserver, ILimbObserver, IModSaveData, IWorldReady, IStateHashed
{
    long _cursor;
    int _lastPulseHour = int.MinValue;
    int _proxDay = int.MinValue;
    readonly HashSet<string> _proxAlerted = new();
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
        if (item.Kind != ItemCreatedKind.Crafted || item.Character.IsNone) return;
        var t = world.Characters;
        if (!t.TryResolveNext(item.Character, out int s) || t.Cold(s) is not { IsPlayer: true }) return;
        var rec = data.Db.Find(item.Item.Record);
        if (rec != null && rec.Type is global::Meitou.Data.Fcs.FcsRecordType.Weapon or global::Meitou.Data.Fcs.FcsRecordType.Armour or global::Meitou.Data.Fcs.FcsRecordType.Crossbow)
            item.Item.SetTag("KMM_Meitou", "forged");
        if (item.Item.Level < 75) return;
        string itemName = rec?.Name ?? item.Item.Record;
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

    void UpdateLocation(World world)
    {
        var t = world.Characters;
        string loc = "The Wastes";
        for (int i = 0; i < t.HighWater; i++)
        {
            if (t.Cold(i) is not { IsPlayer: true, Medical.Dead: false }) continue;
            var pos = t.Previous[i].Position;
            int site = data.TownAt(pos);
            if (site >= 0 && site < data.Sites.Count)
                loc = data.Sites[site].Record?.Name ?? "Settlement";
            else if (data.BiomeGroupAt(new Vector2(pos.X, pos.Z)) is { } bid && data.Db.Find(bid)?.Name is { } bn)
                loc = bn;
            break;
        }
        int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
        int hh = (int)Math.Floor(world.GameHours) % 24;
        ChronicleFeature.PublishLocation($"D{day} {hh:00}:00 · {loc}");
    }

    public void Ready(World world, bool fromSave)
    {
        _cursor = 0;
        _lastPulseHour = int.MinValue;
        _proxDay = int.MinValue;
        _proxAlerted.Clear();
        ChronicleFeature.ResetUiState();
        UpdateLocation(world);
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
                "caravan_arrived" => $"{FName(world, (int)e.A)} caravan reached {TName((int)e.B)} with {(e.Text is "food" or "weapons" or "armour" or "contraband" ? e.Text : "supplies")}",
                "caravan_lost" => e.B >= 0
                    ? $"{FName(world, (int)e.A)} caravan bound for {TName((int)e.B)} lost ({(e.Text is "food" or "weapons" or "armour" or "contraband" ? e.Text : "supplies")})"
                    : $"{FName(world, (int)e.A)} caravan lost on the road",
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
                "outpost_raid_repelled" => $"Outpost raid repelled: {e.Text}",
                "outpost_raid_lost" => $"Outpost raid breached: {e.Text}",
                "battle_summary" => e.Text,
                "dark_surgery" => $"Back-alley surgery raised Watch suspicion in {TName((int)e.B)}",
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
                "resolve_tested" => $"{e.Text}'s resolve is tested... {SanityFeature.ResolveLabel((int)e.A).ToUpperInvariant()}!",
                "trauma_suffered" => $"{e.Text} suffered combat trauma: {TraumaFeature.SeverityLabel((int)e.A)} ({e.Value:0}h)",
                "contract_accepted" => $"Contract accepted: {e.Text}",
                "contract_completed" => $"Contract completed: {e.Text} (+{e.Value:N0} cats)",
                "hunter_dispatched" => $"Hunt launched: {FName(world, (int)e.A)} ({e.Text}) tracking your squad",
                "pact" => $"Diplomatic pact sealed with {FName(world, (int)e.A)} ({e.Value:0} cats)",
                "paid" => $"Tribute paid to {FName(world, (int)e.A)} ({e.Value:0} cats)",
                "siege_end" => e.Text switch
                {
                    "sacked" => $"{TName((int)e.B)} was sacked by {FName(world, (int)e.A)}",
                    "truce" => $"{TName((int)e.B)} siege by {FName(world, (int)e.A)} halted by truce",
                    _ => $"{TName((int)e.B)} repelled a siege by {FName(world, (int)e.A)}",
                },
                "siege_relief_needed" => $"{TName((int)e.B)} besieged by {FName(world, (int)e.A)} ({e.Value:0} attackers) — relief needed",
                "tribute" => $"{FName(world, (int)e.A)} extorted {e.Text} from {TName((int)e.B)}",
                "racket_refused" => $"{TName((int)e.B)} refused extortion by {FName(world, (int)e.A)}",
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
            if (hour != _lastPulseHour) CheckProximityAlerts(world, day);
            _lastPulseHour = hour;
            UpdateLocation(world);
            var p = Pulse(world);
            ChronicleFeature.PublishSnapshot(State.Entries, p.Wars, p.Coalitions, p.Outposts, p.Conflicts);
        }
    }

    void CheckProximityAlerts(World world, int day)
    {
        if (day != _proxDay) { _proxDay = day; _proxAlerted.Clear(); }
        var t = world.Characters;
        float px = 0f, pz = 0f;
        bool hasPlayer = false;
        for (int i = 0; i < t.HighWater; i++)
        {
            if (t.Cold(i) is not { IsPlayer: true, Medical.Dead: false }) continue;
            var pos = t.Previous[i].Position;
            px = pos.X; pz = pos.Z;
            hasPlayer = true;
            break;
        }
        if (!hasPlayer) return;
        const float alertR = 3500f, alertR2 = alertR * alertR;

        void TryEmit(string key, string line)
        {
            if (!_proxAlerted.Add(key)) return;
            State.Entries.Add(new ChronicleEntry { Day = day, Kind = "proximity_alert", Line = line });
            while (State.Entries.Count > Math.Max(10, State.MaxEntries)) State.Entries.RemoveAt(0);
            Kmm.Log("chronicle", $"proximity_alert: {line}");
        }

        var nemeses = NemesisFeature.ReadDossier();
        for (int i = 0; i < nemeses.Length; i++)
        {
            var n = nemeses[i];
            if (!n.Hunting || !n.HasPos) continue;
            float dx = n.X - px, dz = n.Z - pz, d2 = dx * dx + dz * dz;
            if (d2 <= alertR2)
            {
                string ep = !string.IsNullOrEmpty(n.Epithet) ? $" {n.Epithet}" : "";
                TryEmit($"nem:{n.Name}", $"Scout warning: Sworn Nemesis {n.Name}{ep} (R{n.Rank}) spotted ~{MathF.Sqrt(d2):0}m away!");
            }
        }
        var exps = RivalsFeature.ReadDossier();
        for (int i = 0; i < exps.Length; i++)
        {
            var ex = exps[i];
            if (!ex.ReturningWithRelic || !ex.HasPos) continue;
            float dx = ex.X - px, dz = ex.Z - pz, d2 = dx * dx + dz * dz;
            if (d2 <= alertR2) TryEmit($"exp:{ex.Target}", $"Scout warning: {ex.Faction} relic expedition near ~{MathF.Sqrt(d2):0}m away!");
        }
        int pf = world.Players.Factions.Count > 0 ? world.Players.Factions[0].Index : -1;
        if (pf >= 0)
        {
            var cars = DirectorFeature.ReadCaravans();
            for (int i = 0; i < cars.Length; i++)
            {
                var cv = cars[i];
                if (cv.FactionIdx < 0 || data.Relations.Get(cv.FactionIdx, pf) > -5f) continue;
                float dx = cv.X - px, dz = cv.Z - pz, d2 = dx * dx + dz * dz;
                if (d2 <= alertR2) TryEmit($"car:{cv.Tag}", $"Hostile caravan ({cv.Faction}, {cv.Men} men) spotted ~{MathF.Sqrt(d2):0}m away!");
            }
        }
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(State.Entries.Count);
        foreach (var e in State.Entries) { h.Add(e.Day); h.Add(Kmm.Hash(e.Kind)); h.Add(Kmm.Hash(e.Line)); }
    }
}
