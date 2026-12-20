using System.Numerics;
using Kmm.Meitou.Fates;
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

    sealed class RumorsSystem(PopulationData data) : KmmStateSystem<State>, ITickSystem, IModSaveData, IRaidObserver, ICharacterDeathObserver
    {
        readonly Cfg _cfg = Kmm.Config<Cfg>("rumors");
        readonly object _gate = new();
        readonly List<(string Pool, int Att, int Def, int Site, string Leader, Vector2? Pos, string Kind)> _pending = new();
        long _cursor;
        double _lastCheck = double.MinValue;
        int _day = int.MinValue;
        long _noted, _told, _noSpeaker, _noLine, _unvoiced, _failed;
        bool _firstSay, _firstRaid, _firstDeath;
        readonly List<(CharacterId Id, int Slot, double D2)> _cand = new();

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
                    Kmm.Log("rumors", $"day {_day}: noted={_noted} told={_told} no_speaker={_noSpeaker} no_line={_noLine} unvoiced={_unvoiced} failed={_failed} kept={State.Events.Count} said={State.Said.Count}");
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
            var pos = e.Kind is "campaign" or "town_taken" ? SitePos((int)e.B) : e.Kind is "shortage" or "heat" or "bounty_paid" or "expedition" or "siege_end" or "tribute" ? SitePos((int)e.B) : null;
            ev.Placed = pos.HasValue; ev.X = pos?.X ?? 0; ev.Z = pos?.Y ?? 0;
            switch (e.Kind)
            {
                case "campaign": ev.Pool = "campaign"; ev.Att = FName(world, (int)e.A); break;
                case "town_taken": ev.Pool = "town_taken"; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B); break;
                case "town_override": ev.Pool = "town_override"; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B); break;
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
                case "rival":   // A: the rival's lasting id; only a victory over the player is talk
                    ev.Pool = e.Text == "beat" ? "rival" : "";
                    var who = world.LastingIds.Find(new LastingId((ulong)e.A));
                    ev.Leader = who.IsNone ? "" : world.Characters.NameOf(who); break;
                case "siege_end":   // a fallen town is told by town_taken
                    ev.Pool = e.Text switch { "held" => "raid_repelled", "sacked" => "town_sacked", _ => "" }; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B); break;
                case "expedition": ev.Pool = "expedition_" + e.Text; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B); break;
                case "tribute": ev.Pool = "tribute"; ev.Att = FName(world, (int)e.A); ev.Town = SiteName((int)e.B); break;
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

        static string CharName(World w, long slot)
        {
            var t = w.Characters;
            return slot >= 0 && slot < t.HighWater ? t.NameOf(t.IdOf((int)slot)) : "";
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
                if (pool == null) continue;
                var forms = pool.Where(f => Resolvable(f, e) &&
                    !(State.Forms.TryGetValue(e.Pool + "#" + f + "@" + e.Att, out double d) && now / 24.0 - d < _cfg.form_cooldown_days)).ToList();
                if (forms.Count == 0) continue;
                double w = _cfg.weights.GetValueOrDefault(e.Kind, 0.5) * (1.0 / (1 + ageD)) * (e.Told == 0 ? 1.5 : 1.0);
                if (w <= bestScore) continue;
                bestScore = w; best = e;
                bestForm = forms[(int)(Kmm.Roll(world, 0x4652, (ulong)e.Hour.GetHashCode()) * forms.Count) % forms.Count];
            }
            return best == null ? null : (best, bestForm!);
        }
    }
}
