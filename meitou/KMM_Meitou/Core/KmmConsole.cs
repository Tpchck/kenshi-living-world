using System.Text;
using Kmm.Meitou.Fates;
using Kmm.Meitou.Features.Chronicle;
using Kmm.Meitou.Features.Contracts;
using Kmm.Meitou.Features.Diplomacy;
using Kmm.Meitou.Features.Director;
using Kmm.Meitou.Features.Economy;
using Kmm.Meitou.Features.Grimdark;
using Kmm.Meitou.Features.Pockets;
using Kmm.Meitou.Features.Sanity;
using Kmm.Meitou.Features.Reputation;
using Kmm.Meitou.Features.Siege;
using Kmm.Meitou.Features.Trauma;
using Kmm.Meitou.Features.Warband;
using Meitou.Modding;

namespace Kmm.Meitou;

/// <summary>
/// Read-only in-game console command ("kmm") reading strictly volatile snapshots and KmmSettings.
/// </summary>
internal static class KmmConsole
{
    internal static string Run(ConsoleCommandContext ctx)
    {
        string sub = ctx.Arguments.Count > 0 ? ctx.Arguments[0].ToLowerInvariant() : "status";
        var sb = new StringBuilder(640);
        switch (sub)
        {
            case "status":
            {
                var p = ChronicleFeature.ReadPulse();
                string tier = WarbandFeature.LiveTier switch { 1 => "VETERANS", 2 => "WARBAND", 3 => "LEGEND", _ => "DRIFTERS" };
                string sanityTxt = Kmm.IsFeatureEnabled("sanity")
                    ? $"sanity={SanityFeature.AveragePlayerSanity:0}% (afflicted={SanityFeature.AfflictedCount})"
                    : "sanity=off";
                string traumaTxt = Kmm.IsFeatureEnabled("trauma")
                    ? $"trauma_active={TraumaFeature.LiveCount}"
                    : "trauma=off";
                sb.AppendLine($"KMM Living World | {ChronicleFeature.LiveLocation} | features={Kmm.EnabledFeatures.Count} wars={p.Wars} coalitions={p.Coalitions} pacts={DiplomacyFeature.ReadPacts().Length} outposts={p.Outposts} log={p.LogCount}");
                sb.AppendLine($"Warband: {tier} (power={WarbandFeature.LivePower:0.0}) | {sanityTxt} | peak_wear={GrimdarkCombatFeature.LivePlayerMaxWear * 100f:0}% | {traumaTxt} | harsh_biome={SurvivalFeature.PlayerInHarshBiome}");
                sb.AppendLine($"Active: sieges={SiegeFeature.ReadIntel().Length} nemeses={NemesisFeature.ReadDossier().Length} hunts={HuntersFeature.ReadDossier().Length} expeditions={RivalsFeature.ReadDossier().Length} contracts={ContractsFeature.AcceptedCount}/{ContractsFeature.AvailableCount} market_alerts={EconomyFeature.ReadIntel().Length} rackets={RacketFeature.ReadIntel().Length} fates={FatesFeature.ReadFates().Length}/{FatesFeature.HeadOf.Count}");
                break;
            }
            case "features":
            {
                var list = Kmm.EnabledFeatures;
                sb.AppendLine($"Enabled features ({list.Count}): {string.Join(", ", list)}");
                break;
            }
            case "pockets":
            {
                bool on = Kmm.IsFeatureEnabled("regional_pockets") && KmmSettings.Instance.RegionalPockets;
                sb.AppendLine($"Regional pockets: enabled={on} | spawned={RegionalPocketsFeature.LiveSpawned} filled={RegionalPocketsFeature.LiveFilled} items_added={RegionalPocketsFeature.LiveItemsAdded} missing_sids={RegionalPocketsFeature.LiveMissingSids}");
                break;
            }
            case "contracts":
            {
                var board = ContractsFeature.ReadBoard();
                sb.AppendLine($"Contracts ({ContractsFeature.AcceptedCount} accepted / {ContractsFeature.AvailableCount} open):");
                foreach (var c in board)
                    sb.AppendLine($"  [#{c.Id} {(c.Accepted ? "ACTIVE" : "OPEN")}] {c.Title} ({c.RewardCats:N0}c) — {c.Progress}/{c.Goal}, exp D{c.ExpiresDay}");
                break;
            }
            case "pacts":
            {
                var pacts = DiplomacyFeature.ReadPacts();
                sb.AppendLine($"Active pacts/truces ({pacts.Length}):");
                foreach (var pk in pacts) sb.AppendLine($"  {pk.Faction}: {pk.Kind} ({pk.DaysLeft}d left)");
                break;
            }
            case "trauma":
                sb.AppendLine(Kmm.IsFeatureEnabled("trauma")
                    ? $"Combat trauma active across world: {TraumaFeature.LiveCount} characters (setting={KmmSettings.Instance.CombatTrauma})."
                    : "Combat trauma feature is off in config/features.json.");
                break;
            case "sanity":
                sb.AppendLine(Kmm.IsFeatureEnabled("sanity")
                    ? $"Player avg sanity: {SanityFeature.AveragePlayerSanity:0.0}% | Afflicted minds (players+NPCs): {SanityFeature.AfflictedCount} (setting={KmmSettings.Instance.SanitySystem})."
                    : "Sanity feature is off in config/features.json.");
                break;
            case "standing":
            {
                var st = ReputationFeature.ReadStandings();
                sb.AppendLine($"Total bounties earned: {ReputationFeature.LiveTotalBountiesPaid:N0}c | Outlaw factions: {ReputationFeature.LiveOutlawFactions}");
                foreach (var r in st) sb.AppendLine($"  {r.Faction}: {r.Status}");
                break;
            }
            case "durability":
            {
                float maxW = GrimdarkCombatFeature.LivePlayerMaxWear;
                int minCond = (int)Math.Clamp(MathF.Round((1f - maxW) * 100f), 0f, 100f);
                sb.AppendLine($"Per-item armour durability: enabled={KmmSettings.Instance.ItemArmourDurability} | worst equipped player piece={minCond}% ({ArmourDurability.TierName(minCond)})");
                break;
            }
            case "battles":
            {
                var brs = GrimdarkCombatFeature.ReadBattleReports();
                sb.AppendLine($"Recent battle debriefs ({brs.Length}, enabled={KmmSettings.Instance.BattleDebriefs}):");
                foreach (var b in brs)
                {
                    string ko = (b.KosInflicted > 0 || b.KosSuffered > 0) ? $", KOs {b.KosInflicted}/{b.KosSuffered}" : "";
                    sb.AppendLine($"  D{b.Day} vs {b.Opponent} ({b.Location}): {b.DmgDealt} dealt / {b.DmgTaken} taken ({b.HitsLanded}/{b.HitsTaken} hits, {b.ArmourWearEvents} wear{ko})");
                }
                break;
            }
            case "territory":
            {
                var terr = DirectorFeature.ReadTerritory();
                sb.AppendLine($"Territory & power ({terr.Length} major factions):");
                foreach (var t in terr)
                {
                    string dl = t.Delta > 0 ? $" (+{t.Delta})" : t.Delta < 0 ? $" ({t.Delta})" : "";
                    sb.AppendLine($"  {t.Faction}: {t.Towns} towns{dl} | {t.Platoons} platoons, {t.Men} men (str {t.Strength})");
                }
                break;
            }
            case "caravans":
            {
                var cvs = DirectorFeature.ReadCaravans();
                sb.AppendLine($"Tracked road caravans ({cvs.Length}):");
                foreach (var cv in cvs)
                {
                    string route = !string.IsNullOrEmpty(cv.DestTown) ? $" -> {cv.DestTown}" : "";
                    string cargo = !string.IsNullOrEmpty(cv.Cargo) ? $" [{cv.Cargo}]" : "";
                    sb.AppendLine($"  [{cv.Tag}] {cv.Faction} from {cv.OriginTown}{route}{cargo} ({cv.Men} men) @ ({cv.X:0}, {cv.Z:0})");
                }
                break;
            }
            case "intel":
            {
                var intel = EconomyFeature.ReadIntel();
                var rackets = RacketFeature.ReadIntel();
                sb.AppendLine($"Market intel ({intel.Length}):");
                foreach (var r in intel) sb.AppendLine($"  {r.Town}: {r.Detail}");
                sb.AppendLine($"Gang extortion ({rackets.Length}):");
                foreach (var rk in rackets) sb.AppendLine($"  {rk.Town}: {(rk.OnTheWay ? "enforcers en route" : "recently taxed")} ({rk.Gang})");
                break;
            }
            case "threats":
            {
                var sieges = SiegeFeature.ReadIntel();
                var nemeses = NemesisFeature.ReadDossier();
                var hunts = HuntersFeature.ReadDossier();
                var exps = RivalsFeature.ReadDossier();
                sb.AppendLine($"Sieges ({sieges.Length}):");
                foreach (var sg in sieges) sb.AppendLine($"  {sg.Town}: {(sg.AtWalls ? "AT WALLS" : "MARCHING")} — {sg.Attacker}");
                sb.AppendLine($"Nemeses ({nemeses.Length}):");
                foreach (var n in nemeses) sb.AppendLine($"  [R{n.Rank}] {n.Name}{(n.Epithet.Length > 0 ? " " + n.Epithet : "")} ({n.Faction}{(n.Region.Length > 0 ? " · " + n.Region : "")}, met {n.Meetings}x): {n.Status}");
                sb.AppendLine($"Hunts ({hunts.Length}):");
                foreach (var h in hunts) sb.AppendLine($"  {h.HunterFaction} -> {h.PreyLabel}");
                sb.AppendLine($"Rival Expeditions ({exps.Length}):");
                foreach (var e in exps)
                {
                    string relicSuffix = !e.IsChampion && e.ReturningWithRelic && !string.IsNullOrEmpty(e.RelicName) ? $" [{e.RelicName}]" : "";
                    sb.AppendLine($"  {e.Faction} -> {e.Target}: {e.Status}{relicSuffix}");
                }
                break;
            }
            case "fates":
            {
                var fates = FatesFeature.ReadFates();
                sb.AppendLine($"Faction fates: {fates.Length} shifted / {FatesFeature.HeadOf.Count} leaders tracked");
                foreach (var f in fates) sb.AppendLine($"  {f.Faction} [{f.Level}]: {f.State} ({f.DaysInState}d)");
                break;
            }
            case "outposts":
            {
                var roster = OutpostFeature.ReadRoster();
                sb.AppendLine($"Player outposts ({roster.Length}):");
                foreach (var o in roster) sb.AppendLine($"  {o.Name}: {o.Tier} ({o.Buildings} bld, {o.DefendedCount} defended) | {(o.IsPublic ? "PUBLIC" : "CLOSED")}");
                break;
            }
            case "wear":
                sb.AppendLine($"Worst player armour wear: {GrimdarkCombatFeature.LivePlayerMaxWear * 100f:0.0}% | Harsh biome exposure: {SurvivalFeature.PlayerInHarshBiome}");
                break;
            case "settings":
            {
                var s = KmmSettings.Instance;
                sb.AppendLine($"map_lines={s.ShowMapLines} map_markers={s.ShowMapMarkers} name_tags={s.ShowNameTags} town_intel={s.ShowTownIntel} med_meters={s.ShowMedicalMeters} tooltips={s.ShowItemTooltips}");
                sb.AppendLine($"dialogue={s.InteractiveDialogue} char_panel={s.ShowCharacterPanelIntel} tracers={s.FirearmTracers} ceramite_flash={s.CeramiteFlash} shot_vol={s.ShotSoundVolume:0.00}");
                sb.AppendLine($"durability={s.ItemArmourDurability} trauma={s.CombatTrauma} contracts={s.DynamicContracts} fatigue={s.ExpeditionFatigue} battles={s.BattleDebriefs} sanity={s.SanitySystem} harsh_weather={s.HarshWeatherHazards} regional_pockets={s.RegionalPockets}");
                break;
            }
            default:
                sb.AppendLine("Usage: kmm [status|features|pockets|contracts|pacts|trauma|sanity|standing|durability|battles|territory|caravans|intel|threats|fates|outposts|wear|settings]");
                break;
        }
        return sb.ToString().TrimEnd();
    }
}
