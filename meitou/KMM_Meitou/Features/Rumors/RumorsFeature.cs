using System.Numerics;
using Kmm.Meitou.Fates;
using Kmm.Meitou.Features.Director;
using Kmm.Meitou.Features.Economy;
using Kmm.Meitou.Features.Siege;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Dialogue;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// P3: people talk about what really happened nearby (docs/modules/meitou/rumors.md).
/// Reads: every KmmEvents kind, IRaidObserver, ICharacterDeathObserver (uniques). Acts: DialogueSystem.Say on a free NPC near the player.
/// </summary>
sealed class RumorsFeature : IKmmFeature
{
    public string Id => "rumors";
    public void Register(ModContext c) => c.AddSystem("kmm.rumors", ctx => new RumorsSystem(ctx.Data), SystemAnchor.End);

    sealed class Cfg
    {
        public double check_hours = 0.5, chance = 0.35, gap_hours = 3, talk_radius = 700, news_speed_per_day = 18000;
        public double max_delay_days = 7, unplaced_delay_days = 1, max_age_days = 20, form_cooldown_days = 4;
        public int max_per_day = 3, max_tellings = 2, keep_events = 40, keep_speakers = 512;
        public string player_name = "the Nameless";
        public Dictionary<string, double> weights = new();
        public Dictionary<string, string> cats = new();
        public Dictionary<string, List<string>> pools = new();
    }

    public sealed class Ev
    {
        public double Hour { get; set; }
        public string Kind { get; set; } = "";
        public string Pool { get; set; } = "";
        public string Att { get; set; } = "";
        public string Def { get; set; } = "";
        public string Town { get; set; } = "";
        public string Leader { get; set; } = "";
        public string Cat { get; set; } = "";
        public string Title { get; set; } = "";
        public string Sum { get; set; } = "";
        public bool Placed { get; set; }
        public float X { get; set; }
        public float Z { get; set; }
        public int Told { get; set; }
    }

    /// <summary>Saved: the recent events, the speakers that already spoke (lasting ids), the form ledger.</summary>
    public sealed class State
    {
        public List<Ev> Events { get; set; } = new();
        public List<ulong> Said { get; set; } = new();
        public Dictionary<string, double> Forms { get; set; } = new();
        public double LastTold { get; set; } = -1000;
        public int Day { get; set; } = int.MinValue;
        public int TodayTold { get; set; }
    }

    sealed class RumorsSystem(PopulationData data) : KmmStateSystem<State>, ITickSystem, IModSaveData, IRaidObserver, ICharacterDeathObserver, IWorldReady, IStateHashed
    {
        readonly Cfg _cfg = Kmm.Config<Cfg>("rumors");
        readonly object _gate = new();
        readonly List<(string Pool, int Att, int Def, int Site, string Leader, Vector2? Pos, string Kind)> _pending = new();
        long _cursor;
        double _lastCheck = double.MinValue;
        int _day = int.MinValue;
        long _noted, _told, _noSpeaker, _noLine, _unvoiced, _failed;
        uint _intelAsk;
        bool _firstSay, _firstRaid, _firstDeath, _firstIntelCmd;
        readonly List<(CharacterId Id, int Slot, double D2)> _cand = new();

        public void Ready(World world, bool fromSave)
        {
            _cursor = 0;
            _lastCheck = double.MinValue;
            _day = int.MinValue;
            _noted = _told = _noSpeaker = _noLine = _unvoiced = _failed = 0;
            _intelAsk = 0;
            _cand.Clear();
            lock (_gate) _pending.Clear();
        }

        public void Inputs(World world, IReadOnlyList<SimCommand> commands)
        {
            if (commands.Count == 0) return;
            DialogueSystem? dlg = null;
            for (int i = 0; i < commands.Count; i++)
            {
                if (commands[i] is not AskLocalIntelCommand cmd) continue;
                dlg ??= world.SystemOf<DialogueSystem>();
                if (dlg == null || !world.Characters.IsAlive(cmd.Npc)) continue;
                string line = BuildLocalIntelLine(world, cmd.Npc);
                try
                {
                    dlg.Say(world, cmd.Npc, line, new SpeechOptions { OnlyWhenFree = false, Logged = true });
                    if (!_firstIntelCmd) { _firstIntelCmd = true; Kmm.Log("rumors", "first AskLocalIntel ok"); }
                }
                catch (Exception e) { Kmm.Log("rumors", "AskLocalIntel failed: " + e.Message); }
            }
        }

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

        string PickIntelLine(World world, CharacterId npc, List<string> pool)
        {
            if (pool.Count == 1) return pool[0];
            ulong ent = world.Characters.TryResolveNext(npc, out int ns) && world.Characters.Cold(ns) is { LastingId.Value: > 0 } cold
                ? cold.LastingId.Value
                : (ulong)npc.Slot;
            ulong timeBucket = (ulong)Math.Max(0L, (long)Math.Floor(world.GameHours * 2.0));
            int baseIdx = (int)(Kmm.Roll(world, ent ^ 0x494E544CUL, timeBucket) * pool.Count) % pool.Count;
            int idx = (baseIdx + (int)(_intelAsk++ % (uint)pool.Count)) % pool.Count;
            return pool[idx];
        }

        string BuildLocalIntelLine(World world, CharacterId npc)
        {
            var crises = new List<string>(10);

            var sieges = SiegeFeature.ReadIntel();
            int added = 0;
            for (int i = 0; i < sieges.Length && added < 2; i++)
            {
                var sg = sieges[i];
                string br = BearingText(world, npc, sg.TownX, sg.TownZ, float.IsFinite(sg.TownX) && float.IsFinite(sg.TownZ));
                crises.Add(sg.AtWalls
                    ? $"Word is {sg.Attacker} forces are storming the gates of {sg.Town}{br} right now."
                    : $"Scouts report a {sg.Attacker} column marching on {sg.Town}{br}.");
                added++;
            }

            var nemeses = NemesisFeature.ReadDossier();
            added = 0;
            for (int i = 0; i < nemeses.Length && added < 2; i++)
            {
                var nem = nemeses[i];
                if (!nem.Hunting) continue;
                string br = BearingText(world, npc, nem.X, nem.Z, nem.HasPos);
                string ep = string.IsNullOrEmpty(nem.Epithet) ? "" : $" {nem.Epithet}";
                crises.Add($"Careful out there — {nem.Name}{ep} (Rank {nem.Rank}) has been asking after your squad{br}.");
                added++;
            }

            var rackets = RacketFeature.ReadIntel();
            added = 0;
            for (int i = 0; i < rackets.Length && added < 2; i++)
            {
                var rk = rackets[i];
                if (!rk.OnTheWay) continue;
                string br = BearingText(world, npc, rk.TownX, rk.TownZ, float.IsFinite(rk.TownX) && float.IsFinite(rk.TownZ));
                crises.Add($"Word from the road — {rk.Gang} enforcers are heading to {rk.Town}{br} to squeeze protection money.");
                added++;
            }

            var exps = RivalsFeature.ReadDossier();
            int champs = 0, expeditions = 0;
            for (int i = 0; i < exps.Length && (champs < 2 || expeditions < 2); i++)
            {
                var ex = exps[i];
                string br = BearingText(world, npc, ex.X, ex.Z, ex.HasPos);
                if (ex.IsChampion)
                {
                    if (champs >= 2) continue;
                    string relic = string.IsNullOrEmpty(ex.RelicName) ? "an ancient relic" : ex.RelicName;
                    crises.Add($"A {ex.Faction} champion is parading {relic} taken from {ex.Target}{br}.");
                    champs++;
                }
                else if (expeditions < 2)
                {
                    if (ex.ReturningWithRelic)
                    {
                        string relic = string.IsNullOrEmpty(ex.RelicName) ? "a relic" : ex.RelicName;
                        crises.Add($"A {ex.Faction} expedition just hauled {relic} out of {ex.Target}{br} — they're heading home.");
                    }
                    else
                    {
                        crises.Add($"{ex.Faction} sent raiders toward {ex.Target}{br} looking for ancient tech.");
                    }
                    expeditions++;
                }
            }

            if (crises.Count > 0)
                return PickIntelLine(world, npc, crises);

            var ambient = new List<string>(8);

            var intel = EconomyFeature.ReadIntel();
            bool addedHot = false, addedTrade = false;
            for (int i = 0; i < intel.Length && (!addedHot || !addedTrade); i++)
            {
                var m = intel[i];
                string br = BearingText(world, npc, m.X, m.Z, m.HasMapAlert);
                if (m.IsHot && !addedHot)
                {
                    ambient.Add($"Keep your pack shut near {m.Town}{br} — {m.Detail}.");
                    addedHot = true;
                }
                else if (!m.IsHot && !addedTrade)
                {
                    ambient.Add($"Traders say {m.Town}{br} is rough right now — {m.Detail}.");
                    addedTrade = true;
                }
            }

            var fates = FatesFeature.ReadFates();
            for (int i = 0; i < fates.Length && i < 2; i++)
                ambient.Add($"Things are shifting fast — word is {fates[i].Faction} is {fates[i].State}.");

            var wars = world.Players.Wars.All;
            added = 0;
            for (int i = 0; i < wars.Count && added < 2; i++)
            {
                var w = wars[i];
                string fa = FName(world, w.LeaderA), fb = FName(world, w.LeaderB);
                if (string.IsNullOrEmpty(fa) || string.IsNullOrEmpty(fb)) continue;
                ambient.Add($"Open war between {fa} and {fb} — stay off their patrol routes.");
                added++;
            }

            var caravans = DirectorFeature.ReadCaravans();
            for (int i = 0; i < caravans.Length && i < 2; i++)
            {
                var cv = caravans[i];
                string br = BearingText(world, npc, cv.X, cv.Z, float.IsFinite(cv.X) && float.IsFinite(cv.Z));
                string cargo = string.IsNullOrEmpty(cv.Cargo) ? "supplies" : (_cfg.cats.TryGetValue(cv.Cargo, out var ccat) ? ccat : cv.Cargo);
                string origin = string.IsNullOrEmpty(cv.OriginTown) || cv.OriginTown == "unknown" ? "" : cv.OriginTown;
                string route = !string.IsNullOrEmpty(origin) && !string.IsNullOrEmpty(cv.DestTown)
                    ? $" on the road from {origin} bound for {cv.DestTown}"
                    : !string.IsNullOrEmpty(cv.DestTown)
                        ? $" heading toward {cv.DestTown}"
                        : !string.IsNullOrEmpty(origin)
                            ? $" out of {origin}"
                            : " on the open road";
                ambient.Add($"A {cv.Faction} caravan hauling {cargo} was spotted{route}{br}.");
            }

            if (ambient.Count > 0)
                return PickIntelLine(world, npc, ambient);

            return "Roads are quiet enough today, drifter. Watch your flanks outside the walls.";
        }

        static bool IsNoFaction(string name) =>
            string.IsNullOrWhiteSpace(name) || string.Equals(name, "No Faction", StringComparison.OrdinalIgnoreCase);

        string FName(World w, int f) =>
            f < 0 ? "" : data.IsPlayerFaction(w, f) ? _cfg.player_name : data.FactionRecord(f).Name;

        Vector2? SitePos(int s) => s >= 0 && s < data.Sites.Count ? new Vector2(data.Sites[s].Position.X, data.Sites[s].Position.Z) : null;
        string SiteName(int s) => s >= 0 && s < data.Sites.Count ? data.Sites[s].Record?.Name ?? "" : "";

        // Observers: only read and queue; the list is made in SlowWorld.
        public void RaidEnded(World world, in RaidEnd raid)
        {
            if (!_firstRaid) { _firstRaid = true; Kmm.Log("rumors", "first IRaidObserver.RaidEnded reached"); }
            bool won = raid.Outcome is RaidOutcome.WonWithOpenDefences or RaidOutcome.Won;
            lock (_gate) _pending.Add((won ? "raid_won" : "raid_repelled", raid.Faction, -1, raid.Town.Site, "", null, "raid"));
        }

        public void Died(World world, in CharacterDeath death)
        {
            try
            {
                if (death.Record == "" || world.Uniques.RecordOf(death.Victim) == null) return;
                if (FatesFeature.HeadOf.ContainsKey(death.Record)) return;   // fates tells a gang head's fall as boss_down
                if (!_firstDeath) { _firstDeath = true; Kmm.Log("rumors", "first ICharacterDeathObserver.Died of a unique reached"); }
                var t = world.Characters;
                string name = t.NameOf(death.Victim);
                Vector2? pos = null;
                if (t.TryResolveNext(death.Victim, out int slot)) { var p = t.Previous[slot].Position; pos = new Vector2(p.X, p.Z); }
                lock (_gate) _pending.Add((death.KillerFaction >= 0 ? "unique_down" : "unique_down_alone", death.KillerFaction, -1, -1, name, pos, "unique_down"));
            }
            catch (Exception e) { Kmm.Log("rumors", "death note failed: " + e.Message); }
        }

        public void SlowWorld(World world)
        {
            double now = world.GameHours;
            int day = (int)Math.Floor(now / 24.0);
            if (day != _day)
            {
                if (_day != int.MinValue)
                {
                    Kmm.Log("rumors", $"day {_day}: noted={_noted} told={_told} no_speaker={_noSpeaker} no_line={_noLine} unvoiced={_unvoiced} failed={_failed} kept={State.Events.Count} said={State.Said.Count}");
                    double cut = now / 24.0 - _cfg.form_cooldown_days;
                    foreach (var fk in State.Forms.Where(kv => kv.Value < cut).Select(kv => kv.Key).ToList())
                        State.Forms.Remove(fk);
                }
                _day = day; _noted = _told = _noSpeaker = _noLine = _unvoiced = _failed = 0;
            }
            if (now - _lastCheck < _cfg.check_hours) return;
            _lastCheck = now;
            Collect(world, now);
            if (State.Events.Count == 0) return;
            TryTell(world, now, day);
        }

        void Collect(World world, double now)
        {
            foreach (var e in KmmEvents.Read(world, ref _cursor))
            {
                try { FromKmm(world, e, now); } catch (Exception ex) { _failed++; Kmm.Log("rumors", $"event {e.Kind} not read: {ex.Message}"); }
            }
            List<(string Pool, int Att, int Def, int Site, string Leader, Vector2? Pos, string Kind)> list;
            lock (_gate) { list = new(_pending); _pending.Clear(); }
            foreach (var p in list)
            {
                var pos = p.Pos ?? SitePos(p.Site);
                Add(new Ev { Hour = now, Kind = p.Kind, Pool = p.Pool, Att = FName(world, p.Att), Def = FName(world, p.Def), Town = SiteName(p.Site), Leader = p.Leader,
                    Placed = pos.HasValue, X = pos?.X ?? 0, Z = pos?.Y ?? 0 });
            }
        }

        void FromKmm(World world, KmmEvent e, double now)
        {
            var ev = new Ev { Hour = now, Kind = e.Kind };
            var pos = e.Kind is "campaign" or "town_taken" or "shortage" or "heat" or "bounty_paid" or "expedition" or "siege_end" or "tribute" or "racket_refused" or "caravan_arrived" or "caravan_lost" ? SitePos((int)e.B) : null;
            ev.Placed = pos.HasValue; ev.X = pos?.X ?? 0; ev.Z = pos?.Y ?? 0;
            switch (e.Kind)
            {
                case "campaign": ev.Pool = "campaign"; ev.Att = FName(world, (int)e.A); break;
                case "town_taken":
                    ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B);
                    ev.Pool = IsNoFaction(ev.Att) ? "town_abandoned" : "town_taken"; break;
                case "town_override":
                    ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B);
                    ev.Pool = IsNoFaction(ev.Att) ? "town_abandoned" : "town_override"; break;
                case "boss_down":
                    ev.Att = FName(world, (int)e.A);
                    if (e.Text is "chief" or "queen") { ev.Pool = "boss_down_title"; ev.Title = e.Text; } else { ev.Pool = "boss_down_named"; ev.Leader = e.Text; }
                    break;
                case "gang_fate":
                    ev.Att = FName(world, (int)e.A); ev.Title = "chief";
                    ev.Pool = e.Text switch
                    {
                        "headless" or "succession" => "fate_headless",
                        "restored" or "revived" => "fate_restored",
                        "extinct" or "slaughtered" => "fate_extinct",
                        "captive" => "fate_captive",
                        _ => "",
                    };
                    break;
                case "shortage":
                    ev.Pool = "shortage"; ev.Town = SiteName((int)e.B);
                    ev.Cat = _cfg.cats.TryGetValue(e.Text, out var c) ? c : e.Text; break;
                case "caravan_arrived":
                    ev.Pool = "caravan_arrived"; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B);
                    ev.Cat = _cfg.cats.TryGetValue(e.Text, out var c1) ? c1 : e.Text; break;
                case "caravan_lost":
                    ev.Pool = "caravan_lost"; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B);
                    ev.Cat = _cfg.cats.TryGetValue(e.Text, out var c2) ? c2 : e.Text; break;
                case "heat":
                    ev.Pool = "heat"; ev.Town = SiteName((int)e.B); break;
                case "bounty_paid":
                    ev.Pool = "bounty_paid"; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B);
                    ev.Leader = e.Text; ev.Sum = ((long)Math.Round(e.Value)).ToString("N0", System.Globalization.CultureInfo.InvariantCulture); break;
                case "rel_hostile":
                    ev.Pool = "rel_hostile"; ev.Att = FName(world, (int)e.A); break;
                case "rel_allied":
                    ev.Pool = "rel_allied"; ev.Att = FName(world, (int)e.A); break;
                case "warband_renown":
                    ev.Pool = "warband_" + e.Text; break;
                case "war_started":
                    ev.Pool = "war_started"; ev.Att = FName(world, (int)e.A); ev.Def = FName(world, (int)e.B); break;
                case "standing_trusted":
                    ev.Pool = "standing_trusted"; ev.Att = FName(world, (int)e.A); break;
                case "standing_outlaw":
                    ev.Pool = "standing_outlaw"; ev.Att = FName(world, (int)e.A); break;
                case "coalition_formed":
                    ev.Pool = "coalition_formed"; ev.Att = FName(world, (int)e.A); break;
                case "supply_cut":
                    ev.Pool = "supply_cut"; ev.Att = FName(world, (int)e.A); break;
                case "maimed":
                    ev.Pool = "maimed"; ev.Att = FName(world, (int)e.A); ev.Leader = e.Text; break;
                case "outpost_founded":
                    ev.Pool = "outpost_founded"; ev.Town = e.Text; break;
                case "outpost_public":
                    ev.Pool = "outpost_public"; ev.Town = e.Text; break;
                case "outpost_tier":
                    ev.Pool = "outpost_tier"; ev.Town = e.Text; break;
                case "outpost_lost":
                    ev.Pool = "outpost_lost"; ev.Town = e.Text; break;
                case "building_ruined":
                    ev.Pool = "building_ruined"; break;
                case "rival":   // A: the rival's lasting id; victory over the player or a return hunt is talk
                    ev.Pool = e.Text switch { "beat" => "rival", "return" => "rival_return", _ => "" };
                    var who = world.LastingIds.Find(new LastingId((ulong)e.A));
                    ev.Leader = who.IsNone ? "" : world.Characters.NameOf(who); break;
                case "siege_end":   // a fallen town is told by town_taken
                    ev.Pool = e.Text switch { "held" => "raid_repelled", "sacked" => "town_sacked", _ => "" }; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B); break;
                case "expedition": ev.Pool = "expedition_" + e.Text; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B); break;
                case "tribute": ev.Pool = "tribute"; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B); break;
                case "racket_refused": ev.Pool = "racket_refused"; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B); break;
                case "paid": ev.Pool = "paid"; ev.Att = FName(world, (int)e.A); break;
                case "pact": ev.Pool = "pact"; ev.Att = FName(world, (int)e.A); break;
                case "hunter_dispatched": ev.Pool = "hunter_dispatched"; ev.Att = FName(world, (int)e.A); ev.Leader = e.Text; break;
                case "power_armour_donned": ev.Pool = "power_armour_donned"; ev.Leader = e.Text; break;
                case "armour_shattered": ev.Pool = "armour_shattered"; ev.Leader = e.Text; break;
                default: return;
            }
            if (ev.Pool == "") { _unvoiced++; return; }
            Add(ev);
        }

        void Add(Ev ev)
        {
            State.Events.Add(ev); _noted++;
            if (State.Events.Count > _cfg.keep_events) State.Events.RemoveAt(0);
        }

        static string Fill(string form, Ev e, string player) => form.Replace("%ATT%", e.Att).Replace("%DEF%", e.Def).Replace("%TOWN%", e.Town)
            .Replace("%LEADER%", e.Leader).Replace("%CAT%", e.Cat).Replace("%TITLE%", e.Title).Replace("%SUM%", e.Sum).Replace("%PLAYER%", player);

        static bool Resolvable(string form, Ev e) =>
            (!form.Contains("%ATT%") || e.Att != "") && (!form.Contains("%DEF%") || e.Def != "") && (!form.Contains("%TOWN%") || e.Town != "") &&
            (!form.Contains("%LEADER%") || e.Leader != "") && (!form.Contains("%CAT%") || e.Cat != "") && (!form.Contains("%TITLE%") || e.Title != "") &&
            (!form.Contains("%SUM%") || e.Sum != "");

        void TryTell(World world, double now, int day)
        {
            if (State.Day != day) { State.Day = day; State.TodayTold = 0; }
            if (State.TodayTold >= _cfg.max_per_day || now - State.LastTold < _cfg.gap_hours) return;
            if (Kmm.Roll(world, 0x52554D, (ulong)(now * 2)) >= _cfg.chance) return;
            var dlg = world.SystemOf<DialogueSystem>();
            if (dlg == null) return;
            var t = world.Characters;
            // player position: the first live player character
            Vector2? pp = null;
            for (int i = 0; i < t.HighWater && pp == null; i++)
                if (t.Cold(i) is { IsPlayer: true, Medical.Dead: false }) { var p = t.Previous[i].Position; pp = new Vector2(p.X, p.Z); }
            if (pp == null) return;
            // speakers: free NPC near the player, the nearest first (a bar's staff and the road's walkers alike), once each
            _cand.Clear();
            double r2 = _cfg.talk_radius * _cfg.talk_radius;
            for (int i = 0; i < t.HighWater; i++)
            {
                if (t.Cold(i) is not { IsPlayer: false } c || c.Medical is not { Dead: false, Incapacitated: false } || c.InCombat || c.Fleeing || c.Fighter?.IsAnimal == true) continue;
                var p = t.Previous[i].Position;
                double d2 = Vector2.DistanceSquared(new Vector2(p.X, p.Z), pp.Value);
                if (d2 > r2) continue;
                _cand.Add((t.IdOf(i), i, d2));
            }
            if (_cand.Count == 0) { _noSpeaker++; return; }
            _cand.Sort((a, b) => a.D2 != b.D2 ? a.D2.CompareTo(b.D2) : a.Slot.CompareTo(b.Slot));
            foreach (var cand in _cand)
            {
                var cold = t.Cold(cand.Slot)!;
                ulong key = cold.LastingId.Value != 0 ? cold.LastingId.Value : (ulong)cold.SpawnedTick * 1000003UL + (ulong)cand.Slot;
                if (State.Said.Contains(key)) continue;
                var sp = t.Previous[cand.Slot].Position;
                var spos = new Vector2(sp.X, sp.Z);
                var pick = Best(world, now, spos);
                if (pick == null) { _noLine++; return; }
                var (ev, form) = pick.Value;
                string text = Fill(form, ev, _cfg.player_name);
                bool ok;
                try { ok = dlg.Say(world, cand.Id, text, new SpeechOptions { OnlyWhenFree = true, Logged = true }); }
                catch (Exception e) { if (!_firstSay) { _firstSay = true; Kmm.Log("rumors", "first DialogueSystem.Say failed: " + e.Message); } _failed++; return; }
                if (!ok) continue;
                if (!_firstSay) { _firstSay = true; Kmm.Log("rumors", "first DialogueSystem.Say ok"); }
                State.Said.Add(key);
                if (State.Said.Count > _cfg.keep_speakers) State.Said.RemoveAt(0);
                ev.Told++; State.LastTold = now; State.TodayTold++; _told++;
                State.Forms[ev.Pool + "#" + form + "@" + ev.Att] = now / 24.0;
                bool town = data.TownAt(new Vector3(spos.X, 0, spos.Y)) >= 0;
                Kmm.Log("rumors", $"acted Say {t.NameOf(cand.Id)} ({(town ? "town" : "road")}) kind={ev.Kind} age={(now - ev.Hour) / 24:0.0}d: {text}");
                return;
            }
            _noSpeaker++;
        }

        (Ev, string)? Best(World world, double now, Vector2 at)
        {
            Ev? best = null; double bestScore = 0; string? bestForm = null;
            foreach (var e in State.Events)
            {
                double ageD = (now - e.Hour) / 24.0;
                if (ageD > _cfg.max_age_days || e.Told >= _cfg.max_tellings) continue;
                double delay = e.Placed ? Math.Min(_cfg.max_delay_days, Vector2.Distance(at, new Vector2(e.X, e.Z)) / _cfg.news_speed_per_day) : _cfg.unplaced_delay_days;
                if (ageD < delay) continue;
                var pool = _cfg.pools.GetValueOrDefault(e.Pool);
                if (pool == null || pool.Count == 0) continue;
                var forms = pool.Where(f => Resolvable(f, e) &&
                    !(State.Forms.TryGetValue(e.Pool + "#" + f + "@" + e.Att, out double d) && now / 24.0 - d < _cfg.form_cooldown_days)).ToList();
                if (forms.Count == 0) continue;
                double w = _cfg.weights.GetValueOrDefault(e.Kind, 0.5) * (1.0 / (1 + ageD)) * (e.Told == 0 ? 1.5 : 1.0);
                if (w <= bestScore) continue;
                bestScore = w; best = e;
                bestForm = forms[(int)(Kmm.Roll(world, 0x4652, BitConverter.DoubleToUInt64Bits(e.Hour)) * forms.Count) % forms.Count];
            }
            return best == null ? null : (best, bestForm!);
        }

        public void Hash(ref StateHasher h)
        {
            lock (_gate)
            {
                h.Add(State.LastTold);
                h.Add(State.Day);
                h.Add(State.TodayTold);
                h.Add(State.Events.Count);
                foreach (var e in State.Events)
                {
                    h.Add(e.Hour); h.Add(Kmm.Hash(e.Kind)); h.Add(Kmm.Hash(e.Pool)); h.Add(Kmm.Hash(e.Town));
                    h.Add(e.Told); h.Add(e.Placed ? 1 : 0);
                }
                h.Add(State.Said.Count);
                foreach (var id in State.Said.OrderBy(x => x)) h.Add(id);
                h.Add(State.Forms.Count);
                foreach (var kv in State.Forms.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
            }
        }
    }
}
