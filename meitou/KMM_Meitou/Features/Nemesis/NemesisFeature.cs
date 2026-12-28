using System.Numerics;
using Meitou.Data.Gameplay.Bodies;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Ai;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Combat;
using Meitou.Simulation.Dialogue;
using Meitou.Simulation.Factions;
using Meitou.Simulation.Population;

namespace Kmm.Meitou;

/// <summary>
/// nemesis (P4, docs/modules/meitou/nemesis.md): an enemy leader who beat the player's squad, or lost to it and lived, becomes a rival:
/// he stays in his own platoon (the engine keeps it), keeps his name, grows by every meeting and later is held and sent to the
/// player's character with escort platoons. Publishes KmmEvents "rival" (A = lasting id, Text birth/return/death).
/// </summary>
public sealed class NemesisFeature : IKmmFeature
{
    public string Id => "nemesis";
    internal static NemesisConfig Cfg = new();
    internal sealed record RivalDossierRow(string Name, int Rank, string Status, bool Hunting, float X = 0f, float Z = 0f, bool HasPos = false, int Meetings = 1, int Returns = 0, string Faction = "", string Region = "", string Epithet = "");
    static volatile RivalDossierRow[] _dossier = Array.Empty<RivalDossierRow>();
    internal static RivalDossierRow[] ReadDossier() => _dossier;
    internal static void PublishDossier(List<RivalDossierRow> rows) => _dossier = rows.ToArray();

    public void Register(ModContext c)
    {
        Cfg = Kmm.Config<NemesisConfig>("nemesis");
        if (!Cfg.enabled) { Kmm.Log("nemesis", "off by config"); return; }
        c.AddSystem("kmm.nemesis", ctx => new NemesisSystem(ctx.Find<PopulationSystem>()), SystemAnchor.End);
    }
}

sealed class NemesisConfig
{
    public bool enabled = true;
    public int step_hours = 1;
    public double p_beat = 0.5, p_spared = 0.35, p_fled = 0.2;
    public int fled_min_hits = 3;
    public double fled_settle_hours = 1.0;
    public double min_combat_score = 25;
    public int max_rivals = 6;
    public double birth_cooldown_hours = 6, meeting_cooldown_hours = 2;
    public double[] return_days = { 2, 5 };
    public double hunter_return_factor = 0.5, hunt_hours = 8, hunter_hunt_hours = 16, hunter_share = 0.25;
    public string[] hunter_factions = Array.Empty<string>();
    public string contract_package = "2957-gamedata.base";
    public float contract_hours = 6;
    public int rank_max = 6;
    public string[] grow_stats = { "Strength", "Toughness", "MeleeAttack", "MeleeDefence" };
    public float grow_xp = 6;
    public int escort_per_rank = 1, escort_max = 2;
    public float[] escort_ring = { 150, 400 };
    public float[] band_ring = { 1500, 2300 };
}

sealed class RivalRec
{
    public string Name = "";
    public string Epithet = "";
    public string Kind = "";          // beat | spared | fled
    public bool Hunter;
    public int Rank = 1, AppliedRank = 0, Meetings = 1;
    public double BornHours, LastMeet, ReturnAt, HuntUntil;
    public int Phase;                  // 0 away, 1 hunting
    public int Returns;
    public bool Dead;
    public string Tier = "roam";      // roam | wild | squad (the man's squad has no platoon)
    public string Template = "";
    public int FactionIdx = -1;
    public int Band = -1;              // tier squad: the platoon of his faction made for him to join
}

sealed class NemesisState
{
    public int RollCounter;
    public int LastDay = int.MinValue;
    public double LastBirth = -1e9;
    public Dictionary<string, RivalRec> Rivals = new();   // lasting id (hex) -> record
}

sealed class NemesisSystem : KmmStateSystem<NemesisState>, ITickSystem, IModSaveData, ICombatHitObserver, IKnockoutObserver, ICharacterDeathObserver, IWorldReady, IStateHashed
{
    const string TagPrefix = "rival:";
    static readonly StatsEnumerated[] ScoreStats = { StatsEnumerated.MeleeAttack, StatsEnumerated.MeleeDefence, StatsEnumerated.Toughness, StatsEnumerated.Strength };
    readonly NemesisConfig _cfg = NemesisFeature.Cfg;
    readonly PopulationSystem? _pop;
    readonly HashSet<string> _first = new();
    static string ModId => Kmm.Context.Id;
    /// <summary>The feature's own mark on platoons, beside the marks of the others: the director's patrol stays the director's.</summary>
    static string Mark => ModId + ".rival";

    // observer inboxes (serial callbacks; drained in Inputs)
    readonly List<(string Kind, CharacterId Who)> _inbox = new();
    readonly List<CharacterId> _meetings = new();
    readonly List<CharacterId> _riDied = new();
    readonly Dictionary<CharacterId, (int N, double Hours)> _hits = new();
    readonly Dictionary<CharacterId, long> _ko = new();
    readonly Dictionary<string, int> _platoonOf = new();
    int _lastHour = int.MinValue;
    bool _oldBands;   // after a load: the bands nobody had joined yet are still to be taken away

    // daily counters
    int _bands, _bornBeat, _bornSpared, _bornFled, _notEligible, _deniedCap, _deniedCooldown, _deniedChance, _meets, _returns, _escorts, _released, _deaths, _gone, _grown, _failed;

    public NemesisSystem(PopulationSystem? pop) { _pop = pop; }

    void FirstOk(string call, bool ok, string why = "")
    {
        if (!_first.Add(call + (ok ? " ok" : " failed"))) return;
        Kmm.Log("nemesis", ok ? $"first {call} ok" : $"first {call} failed: {why}");
    }

    static string Hex(LastingId id) => id.Value.ToString("x16");

    bool IsPlayerChar(World w, CharacterId id, out CharacterCold? cold)
    {
        cold = null;
        var t = w.Characters;
        if (!t.TryResolveNext(id, out int s) || t.Cold(s) is not { } c) return false;
        cold = c;
        return c.IsPlayer || (_pop != null && _pop.Data.IsPlayerFaction(w, c.Faction));
    }

    string? RivalKey(World w, CharacterId id)
    {
        var tag = w.CharacterTags.Get(id, ModId);
        if (tag == null || !tag.StartsWith(TagPrefix, StringComparison.Ordinal)) return null;
        return tag.Substring(TagPrefix.Length);
    }

    // ---- observers: read only, queue ----
    public void HitResolved(World world, in CombatHit hit)
    {
        try
        {
            bool a = IsPlayerChar(world, hit.Attacker, out _);
            bool v = IsPlayerChar(world, hit.Victim, out var vc);
            if (a == v || vc == null) return;
            var npc = a ? hit.Victim : hit.Attacker;
            if (RivalKey(world, npc) != null) { _meetings.Add(npc); return; }
            if (!a) return;   // an NPC's blow on the player is counted by the knockout / death
            if (_hits.Count > 512) _hits.Clear();
            _hits.TryGetValue(hit.Victim, out var h);
            _hits[hit.Victim] = (h.N + 1, world.GameHours);
        }
        catch (Exception e) { _failed++; Kmm.Log("nemesis", "hit observer: " + e.Message); }
    }

    public void KnockoutChanged(World world, in KnockoutChange change)
    {
        try
        {
            var t = world.Characters;
            if (!t.TryResolveNext(change.Character, out int s) || t.Cold(s) is not { } c) return;
            bool player = c.IsPlayer || (_pop != null && _pop.Data.IsPlayerFaction(world, c.Faction));
            if (change.Unconscious)
            {
                if (player)
                {
                    if (!c.DefeatedBy.IsNone && !IsPlayerChar(world, c.DefeatedBy, out _)) _inbox.Add(("beat", c.DefeatedBy));
                }
                else
                {
                    if (RivalKey(world, change.Character) != null) { if (!c.DefeatedBy.IsNone && IsPlayerChar(world, c.DefeatedBy, out _)) _meetings.Add(change.Character); }
                    else if (!c.DefeatedBy.IsNone && IsPlayerChar(world, c.DefeatedBy, out _)) _ko[change.Character] = world.Tick;
                }
            }
            else if (_ko.Remove(change.Character)) _inbox.Add(("spared", change.Character));
        }
        catch (Exception e) { _failed++; Kmm.Log("nemesis", "knockout observer: " + e.Message); }
    }

    public void Died(World world, in CharacterDeath death)
    {
        try
        {
            if (death.Victim.IsNone) return;
            _hits.Remove(death.Victim); _ko.Remove(death.Victim);
            if (RivalKey(world, death.Victim) != null) { _riDied.Add(death.Victim); return; }
            if (!death.Killer.IsNone && _pop != null && _pop.Data.IsPlayerFaction(world, death.Faction) && !IsPlayerChar(world, death.Killer, out _))
                _inbox.Add(("beat", death.Killer));
        }
        catch (Exception e) { _failed++; Kmm.Log("nemesis", "death observer: " + e.Message); }
    }

    public void Ready(World world, bool fromSave)
    {
        _inbox.Clear();
        _meetings.Clear();
        _riDied.Clear();
        _hits.Clear();
        _ko.Clear();
        _lastHour = int.MinValue;
        _bands = _bornBeat = _bornSpared = _bornFled = _notEligible = _deniedCap = _deniedCooldown = _deniedChance = _meets = _returns = _escorts = _released = _deaths = _gone = _grown = _failed = 0;
        _platoonOf.Clear();
        _oldBands = fromSave;
        int found = 0;
        foreach (var p in world.Platoons.All) if (p.ModTags.TryGetValue(Mark, out var t) && t.StartsWith(TagPrefix, StringComparison.Ordinal)) { _platoonOf[t.Substring(TagPrefix.Length)] = p.Id; found++; }
        Kmm.Log("nemesis", $"ready fromSave={fromSave} rivals={State.Rivals.Count} live={State.Rivals.Values.Count(r => !r.Dead)} platoons_tagged={found}");
        PublishSnapshot(world);
    }

    static readonly Vector4 ColNemesisName = new(1.0f, 0.30f, 0.24f, 1f);
    static readonly Vector4 ColNemesisHunt = new(1.0f, 0.22f, 0.18f, 1f);
    static readonly Vector4 ColNemesisIdle = new(0.96f, 0.68f, 0.26f, 1f);

    void PublishSnapshot(World world)
    {
        var list = new List<NemesisFeature.RivalDossierRow>();
        var tags = new Dictionary<CharacterId, KmmNameTags.CharacterTag>();
        var chars = world.Characters;
        foreach (var (key, r) in State.Rivals.OrderByDescending(x => x.Value.Phase).ThenByDescending(x => x.Value.Rank))
        {
            if (r.Dead) continue;
            string name = string.IsNullOrEmpty(r.Name) ? "Unknown Rival" : r.Name;
            bool hunting = r.Phase == 1;
            string st = hunting ? $"HUNTING YOU ({r.Kind})" : $"AT LARGE ({r.Kind}, met {r.Meetings}x)";
            float x = 0f, z = 0f;
            bool hasPos = false;

            if (ulong.TryParse(key, System.Globalization.NumberStyles.HexNumber, null, out var lv))
            {
                var cid = world.LastingIds.Find(new LastingId(lv));
                if (!cid.IsNone && chars.TryResolveNext(cid, out int slot) && chars.Cold(slot) is { Medical.Dead: false })
                {
                    var pos = chars.Previous[slot].Position;
                    if (float.IsFinite(pos.X) && float.IsFinite(pos.Z)) { x = pos.X; z = pos.Z; hasPos = true; }
                    string ep = string.IsNullOrEmpty(r.Epithet) ? "" : $" · {r.Epithet}";
                    tags[cid] = new KmmNameTags.CharacterTag(
                        ForceVisible: true,
                        NameColour: ColNemesisName,
                        Subtitle: hunting ? $"NEMESIS · RANK {r.Rank}{ep} · HUNTING" : $"NEMESIS · RANK {r.Rank}{ep}",
                        SubtitleColour: hunting ? ColNemesisHunt : ColNemesisIdle);
                }
            }

            if (!hasPos && hunting && _platoonOf.TryGetValue(key, out int pid) && world.Platoons.Find(pid) is { Dead: false } pl)
            {
                if (float.IsFinite(pl.Position.X) && float.IsFinite(pl.Position.Y))
                {
                    x = pl.Position.X; z = pl.Position.Y; hasPos = true;
                }
            }

            string facName = _pop != null && r.FactionIdx >= 0 && r.FactionIdx < _pop.Data.Factions.Count ? _pop.Data.FactionRecord(r.FactionIdx).Name : "Unknown";
            string region = "";
            if (hasPos && _pop?.Data.BiomeGroupAt(new Vector2(x, z)) is { } bid)
                region = _pop.Data.Db.Find(bid)?.Name ?? "";
            list.Add(new(name, r.Rank, st, hunting, x, z, hasPos, r.Meetings, r.Returns, facName, region, r.Epithet ?? ""));
        }
        NemesisFeature.PublishDossier(list);
        KmmNameTags.PublishNemesis(tags);
    }

    // ---- the loop ----
    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        if (_pop == null) return;
        try
        {
            if (_oldBands) _oldBands = !DropBands(world);
            Daily(world);
            Drain(world);
            int hour = (int)Math.Floor(world.GameHours);
            if (_lastHour != int.MinValue && hour - _lastHour < _cfg.step_hours) return;
            _lastHour = hour;
            Hourly(world);
            PublishSnapshot(world);
        }
        catch (Exception e) { _failed++; Kmm.Log("nemesis", "step failed: " + e.GetType().Name + " " + e.Message); }
    }

    // A load gives platoons new ids, and the engine lets nobody join a platoon that came from a save: a band made before the save and not joined
    // yet goes, and SquadTier makes a new one. False while one of them cannot be taken away yet.
    bool DropBands(World world)
    {
        bool all = true;
        foreach (var (key, r) in State.Rivals)
        {
            if (r.Tier != "squad" || r.Band < 0) continue;
            bool left = false;
            foreach (var p in world.Platoons.All.Where(p => !p.Dead && p.ModTags.TryGetValue(Mark, out var t) && t == TagPrefix + key).ToList())
            {
                if (!_pop!.DespawnPlatoon(world, p.Id)) { left = true; continue; }
                Kmm.Log("nemesis", $"acted DespawnPlatoon band {p.Id} of {r.Name} id {key}: made before the save, not joined");
            }
            if (left) { all = false; continue; }
            _platoonOf.Remove(key);
            r.Band = -1;
        }
        return all;
    }

    void Daily(World world)
    {
        int day = (int)Math.Floor(world.GameHours / 24.0);
        if (State.LastDay == int.MinValue) State.LastDay = day;
        if (day == State.LastDay) return;
        Kmm.Log("nemesis", $"day {State.LastDay}: born_beat={_bornBeat} born_spared={_bornSpared} born_fled={_bornFled} not_eligible={_notEligible} " +
            $"denied_cap={_deniedCap} bands={_bands} denied_cooldown={_deniedCooldown} denied_chance={_deniedChance} meetings={_meets} returns={_returns} escorts={_escorts} " +
            $"released={_released} deaths={_deaths} gone={_gone} grown={_grown} failed={_failed} live={State.Rivals.Values.Count(r => !r.Dead)}");
        _bands = _bornBeat = _bornSpared = _bornFled = _notEligible = _deniedCap = _deniedCooldown = _deniedChance = _meets = _returns = _escorts = _released = _deaths = _gone = _grown = _failed = 0;
        State.LastDay = day;
        if (State.Rivals.Count > 24)
        {
            foreach (var dk in State.Rivals.Where(kv => kv.Value.Dead).OrderBy(kv => kv.Value.BornHours).Take(State.Rivals.Count - 16).Select(kv => kv.Key).ToList())
                State.Rivals.Remove(dk);
        }
        // a rival the engine no longer keeps at all is gone for good
        if (State.Rivals.Values.Any(r => !r.Dead))
        {
            var kept = world.LastingIds.KeptIds();
            foreach (var (key, r) in State.Rivals.ToList())
            {
                if (r.Dead || !ulong.TryParse(key, System.Globalization.NumberStyles.HexNumber, null, out var v)) continue;
                if (kept.Contains(new LastingId(v))) continue;
                Bury(world, key, r, "gone");
                _gone++;
            }
        }
    }

    void Drain(World world)
    {
        if (_inbox.Count == 0 && _meetings.Count == 0 && _riDied.Count == 0) return;
        var inbox = _inbox.ToArray(); _inbox.Clear();
        var meet = _meetings.ToArray(); _meetings.Clear();
        var died = _riDied.ToArray(); _riDied.Clear();
        foreach (var (kind, who) in inbox) TryBirth(world, kind, who);
        foreach (var id in meet) Meeting(world, id);
        foreach (var id in died)
        {
            var key = RivalKey(world, id);
            if (key != null && State.Rivals.TryGetValue(key, out var r) && !r.Dead) { Bury(world, key, r, "death"); _deaths++; }
        }
    }

    bool Eligible(World world, CharacterId id, out CharacterCold? cold, out Platoon? platoon, out string tier)
    {
        cold = null; platoon = null; tier = "roam";
        var t = world.Characters;
        var data = _pop!.Data;
        if (!t.TryResolveNext(id, out int s) || t.Cold(s) is not { } c) return false;
        cold = c;
        if (c.IsPlayer || c.Animal != null || c.Medical is { Dead: true }) return false;
        if (data.IsPlayerFaction(world, c.Faction) || c.Faction < 0 || c.Faction == data.WildlifeFaction) return false;
        if (!data.Relations.IsHostile(c.Faction, data.PlayerFactionOf(world))) return false;
        var sq = world.Squads.Find(c.SquadId);
        if (sq == null || sq.Dead || sq.TownOwn) return false;
        Platoon? p = null;
        if (sq.PlatoonId >= 0)
        {
            p = world.Platoons.Find(sq.PlatoonId);
            if (p == null || p.Pinned || p.Dead || p.Campaign != null || p.Captive) return false;
            tier = p.Wild ? "wild" : "roam";
        }
        else tier = "squad";
        if (RivalKey(world, id) != null) return false;
        foreach (var m in sq.Members) if (RivalKey(world, m) != null) return false;   // one rival to a squad: the others are his men
        double score = 0; int n = 0;
        if (c.Stats is { } st)
            foreach (var k in ScoreStats)
            { float v = st[k]; if (!float.IsNaN(v)) { score += v; n++; } }
        if (n > 0) score /= n;
        if (sq.Leader != id && score < _cfg.min_combat_score) return false;
        platoon = p;
        return true;
    }

    void TryBirth(World world, string kind, CharacterId id)
    {
        double p = kind switch { "beat" => _cfg.p_beat, "spared" => _cfg.p_spared, _ => _cfg.p_fled };
        if (!Eligible(world, id, out var c, out var pl, out var tier) || c == null || (pl == null && tier != "squad")) { _notEligible++; return; }
        int live = State.Rivals.Values.Count(r => !r.Dead);
        if (live >= _cfg.max_rivals) { _deniedCap++; return; }
        if (world.GameHours - State.LastBirth < _cfg.birth_cooldown_hours) { _deniedCooldown++; return; }
        double roll = Kmm.Roll(world, (ulong)id.Slot + 1, (ulong)State.RollCounter++);
        if (roll >= p) { _deniedChance++; Kmm.Log("nemesis", $"rival_roll {kind} {c.Name} roll {roll:0.00} >= {p:0.00}: none"); return; }

        var lid = world.LastingIds.GetOrGive(id);
        var key = Hex(lid);
        bool ok = world.CharacterTags.Set(id, ModId, TagPrefix + key);
        FirstOk("CharacterTags.Set", ok, "character not in the world");
        if (!ok) { _failed++; return; }
        if (pl != null)
        {
            pl.ModTags[Mark] = TagPrefix + key;
            _platoonOf[key] = pl.Id;
        }
        bool hunter = _cfg.hunter_factions.Any(f => _pop!.Data.FactionIndex(f) == c.Faction)
            || Kmm.Roll(world, (ulong)id.Slot + 7, (ulong)State.RollCounter++) < _cfg.hunter_share;
        var sqd = world.Squads.Find(c.SquadId);
        var r = new RivalRec { Name = c.Name, Kind = kind, Hunter = hunter, BornHours = world.GameHours, LastMeet = world.GameHours, Tier = tier, Template = sqd?.TemplateId ?? pl?.TemplateId ?? "", FactionIdx = c.Faction };
        AssignEpithet(world, r, id.Slot);
        r.ReturnAt = world.GameHours + NextGap(world, r);
        State.Rivals[key] = r;
        State.LastBirth = world.GameHours;
        if (kind == "beat") _bornBeat++; else if (kind == "spared") _bornSpared++; else _bornFled++;
        Kmm.Log("nemesis", $"decision born {kind} rival {c.Name} {r.Epithet} id {key} tier {tier} platoon {pl?.Id ?? -1} hunter={hunter} score roll {roll:0.00}");
        Kmm.Log("nemesis", $"acted CharacterTags.Set+Platoon.ModTags rival {c.Name} stays in platoon {pl?.Id ?? -1} ({tier}), return in {(r.ReturnAt - world.GameHours) / 24:0.0} days");
        KmmEvents.Publish(world, "rival", (long)lid.Value, 0, 0, kind);
    }

    string AssignEpithet(World world, RivalRec r, int slot)
    {
        double roll = Kmm.Roll(world, (ulong)(slot >= 0 ? slot : 0) + 0x517CC1B7UL, (ulong)State.RollCounter++);
        string ep;
        if (r.Rank >= 4)
            ep = roll < 0.5 ? "the Dread" : "the Butcher";
        else if (r.Hunter)
            ep = "the Stalker";
        else
            ep = r.Kind switch
            {
                "beat" => roll < 0.5 ? "the Bloodied" : "the Unbroken",
                "spared" => roll < 0.5 ? "the Scarred" : "the Vengeful",
                "fled" => "the Relentless",
                _ => "the Unbroken",
            };
        r.Epithet = ep;
        return ep;
    }

    string BuildRematchBark(World world, RivalRec r, int slot)
    {
        string label = string.IsNullOrEmpty(r.Epithet) ? r.Name : $"{r.Name} {r.Epithet}";
        int pick = (int)(Kmm.Roll(world, (ulong)(slot >= 0 ? slot : 0) + 0xBADC0FFEUL, (ulong)State.RollCounter++) * 3) % 3;
        if (r.Rank >= 4)
        {
            return pick switch
            {
                0 => $"{r.Meetings} meetings and you still crawl in the dirt. {label} ends this today.",
                1 => $"You should have died the first time. Now you face {label}.",
                _ => $"Still breathing? Good. {label} wants to finish carving this lesson.",
            };
        }
        return (r.Kind, pick) switch
        {
            ("beat", 0) => "Back for another beating? I put you down before — I'll do it again.",
            ("beat", 1) => $"Your blood already knows my blade. Let's make it {r.Meetings} times.",
            ("beat", _) => $"You survived our last scrap. {label} doesn't leave work half-done.",
            ("spared", 0) => "You let me live — worst mistake you'll ever make.",
            ("spared", 1) => "Every scar you left taught me how to kill you. Time to repay it.",
            ("spared", _) => $"Remember leaving me in the dust? {label} remembers.",
            ("fled", 0) => "Thought you drove me off? I've been counting the days until this rematch.",
            ("fled", 1) => "You hit hard last time. Now I hit back harder.",
            ("fled", _) => $"No running this time. {label} finishes what we started.",
            _ => $"Still alive, drifter? {label} came to finish this.",
        };
    }

    double NextGap(World world, RivalRec r)
    {
        double lo = _cfg.return_days[0], hi = _cfg.return_days.Length > 1 ? _cfg.return_days[1] : lo;
        double d = lo + Kmm.Roll(world, 0x9E37UL + (ulong)r.Returns, (ulong)State.RollCounter++) * (hi - lo);
        if (r.Hunter) d *= _cfg.hunter_return_factor;
        return d * 24.0;
    }

    void Meeting(World world, CharacterId id)
    {
        var key = RivalKey(world, id);
        if (key == null || !State.Rivals.TryGetValue(key, out var r) || r.Dead) return;
        if (world.GameHours - r.LastMeet < _cfg.meeting_cooldown_hours) return;
        r.LastMeet = world.GameHours; r.Meetings++; _meets++;
        int prevRank = r.Rank;
        if (r.Rank < _cfg.rank_max) r.Rank++;
        if (r.Rank >= 4 && (string.IsNullOrEmpty(r.Epithet) || prevRank < 4)) AssignEpithet(world, r, id.Slot);
        if (world.Characters.TryResolveNext(id, out int ms) && world.Characters.Cold(ms) is { Medical.Dead: false })
        {
            var dlg = world.SystemOf<DialogueSystem>();
            if (dlg != null)
            {
                string bark = BuildRematchBark(world, r, ms);
                try
                {
                    bool said = dlg.Say(world, id, bark, new SpeechOptions { OnlyWhenFree = false, Logged = true });
                    FirstOk("DialogueSystem.Say", said, "refused");
                    if (said) Kmm.Log("nemesis", $"acted DialogueSystem.Say {r.Name} id {key}: {bark}");
                }
                catch (Exception e) { _failed++; FirstOk("DialogueSystem.Say", false, e.Message); }
            }
        }
        Kmm.Log("nemesis", $"decision meeting rival {r.Name} {r.Epithet} id {key} meetings {r.Meetings} rank {r.Rank}");
        if (r.Phase == 1) EndHunt(world, key, r, "met");
    }

    void Bury(World world, string key, RivalRec r, string how)
    {
        r.Dead = true;
        if (r.Phase == 1) EndHunt(world, key, r, how);
        Kmm.Log("nemesis", $"decision rival {r.Name} id {key} {how} after {r.Meetings} meetings rank {r.Rank}");
        KmmEvents.Publish(world, "rival", ulong.TryParse(key, System.Globalization.NumberStyles.HexNumber, null, out var v) ? (long)v : 0, 0, 0, "death");
    }

    Platoon? PlatoonOf(World world, string key)
    {
        if (_platoonOf.TryGetValue(key, out int pid) && world.Platoons.Find(pid) is { } p
            && p.ModTags.TryGetValue(Mark, out var t) && t == TagPrefix + key) return p;
        _platoonOf.Remove(key);
        foreach (var q in world.Platoons.All)
            if (q.ModTags.TryGetValue(Mark, out var qt) && qt == TagPrefix + key) { _platoonOf[key] = q.Id; return q; }
        return null;
    }

    CharacterId PlayerLeader(World world)
    {
        foreach (var s in world.Squads.All.OrderBy(x => x.Id))
            if (!s.Dead && _pop!.Data.IsPlayerFaction(world, s.Faction) && !s.Leader.IsNone && world.Characters.IsAlive(s.Leader)) return s.Leader;
        return CharacterId.None;
    }

    void Hourly(World world)
    {
        // fled: hit often by the player, alive and standing an hour later
        foreach (var (id, h) in _hits.ToList())
        {
            if (world.GameHours - h.Hours < _cfg.fled_settle_hours) continue;
            if (h.N < _cfg.fled_min_hits) { if (_hits.Count > 256) _hits.Remove(id); continue; }
            _hits.Remove(id);
            if (world.Characters.IsAlive(id)) TryBirth(world, "fled", id);
        }
        if (State.Rivals.Count == 0) return;
        var player = PlayerLeader(world);
        foreach (var (key, r) in State.Rivals.ToList())
        {
            if (r.Dead) continue;
            if (r.Tier == "squad") { SquadTier(world, key, r, player); continue; }
            var pl = PlatoonOf(world, key);
            if (pl == null) continue;
            Grow(world, key, r);
            if (r.Phase == 0)
            {
                if (world.GameHours >= r.ReturnAt && !player.IsNone) StartHunt(world, key, r, pl, player);
            }
            else
            {
                if (world.GameHours >= r.HuntUntil || player.IsNone) { EndHunt(world, key, r, "time"); continue; }
                // re-assert: the hold may have ended since (a load, another hunt of the same band)
                if (!pl.Held || pl.HoldOwner != ModId) PopulationSystem.HoldPlatoon(world, pl.Id, ModId, true);
                PopulationSystem.SendPlatoon(world, pl.Id, ModId, player);
                Escorts(world, key, r, pl, player, spawn: false);
            }
        }
    }

    void StartHunt(World world, string key, RivalRec r, Platoon pl, CharacterId player)
    {
        bool held = PopulationSystem.HoldPlatoon(world, pl.Id, ModId, true);
        FirstOk("HoldPlatoon", held, "refused (campaign, town's own or another mod's hold)");
        if (!held) { _failed++; r.ReturnAt = world.GameHours + 6; return; }
        bool sent = PopulationSystem.SendPlatoon(world, pl.Id, ModId, player);
        FirstOk("SendPlatoon", sent, "refused");
        if (!sent) { PopulationSystem.HoldPlatoon(world, pl.Id, ModId, false); _failed++; r.ReturnAt = world.GameHours + 6; return; }
        bool contract = false;
        if (pl.State == PlatoonState.Loaded && pl.SquadId >= 0)
        {
            world.Commands.Enqueue(new StartContract(pl.SquadId, _cfg.contract_package, _cfg.contract_hours, player) { AnyRange = true, Tick = world.Tick + 1 });
            contract = true; FirstOk("StartContract", true);
        }
        r.Phase = 1; r.Returns++; r.HuntUntil = world.GameHours + (r.Hunter ? _cfg.hunter_hunt_hours : _cfg.hunt_hours);
        _returns++;
        Escorts(world, key, r, pl, player, spawn: true);
        Kmm.Log("nemesis", $"decision return rival {r.Name} id {key} rank {r.Rank} hunter={r.Hunter} return {r.Returns}");
        Kmm.Log("nemesis", $"acted {(contract ? "SendPlatoon+StartContract" : "SendPlatoon")} rival platoon {pl.Id} follows the player's character");
        ulong.TryParse(key, System.Globalization.NumberStyles.HexNumber, null, out var lv);
        KmmEvents.Publish(world, "rival", (long)lv, 0, r.Rank, "return");
    }

    void EndHunt(World world, string key, RivalRec r, string why)
    {
        r.Phase = 0; r.ReturnAt = world.GameHours + NextGap(world, r);
        var pl = PlatoonOf(world, key);
        if (pl != null && pl.HoldOwner == ModId && PopulationSystem.HoldPlatoon(world, pl.Id, ModId, false)) _released++;
        foreach (var p in world.Platoons.All.ToList())
            if (p.ModTags.TryGetValue(Mark, out var t) && t == "escort:" + key && p.HoldOwner == ModId && PopulationSystem.HoldPlatoon(world, p.Id, ModId, false)) _released++;
        Kmm.Log("nemesis", $"acted HoldPlatoon release rival {r.Name} id {key} ({why}), next return in {(r.ReturnAt - world.GameHours) / 24:0.0} days");
    }

    void Escorts(World world, string key, RivalRec r, Platoon pl, CharacterId player, bool spawn)
    {
        var tag = "escort:" + key;
        int have = 0;
        foreach (var p in world.Platoons.All)
        {
            if (!p.ModTags.TryGetValue(Mark, out var t) || t != tag || p.Dead) continue;
            have++;
            if (p.HoldOwner != ModId) PopulationSystem.HoldPlatoon(world, p.Id, ModId, true);
            PopulationSystem.SendPlatoon(world, p.Id, ModId, player);
        }
        if (!spawn) return;
        int want = Math.Min(_cfg.escort_max, _cfg.escort_per_rank * r.Rank);
        for (; have < want; have++)
        {
            int id = _pop!.SpawnPlatoon(world, pl.Faction, pl.TemplateId, Math.Max(pl.Origin, 0), pl.Position, _cfg.escort_ring[0], _cfg.escort_ring[1], 0, 0);
            FirstOk("SpawnPlatoon", id >= 0, "no walkable point, unknown template or faction");
            if (id < 0) { _failed++; break; }
            var e = world.Platoons.Find(id);
            if (e == null) break;
            e.ModTags[Mark] = tag;
            if (PopulationSystem.HoldPlatoon(world, id, ModId, true)) PopulationSystem.SendPlatoon(world, id, ModId, player);
            _escorts++;
            Kmm.Log("nemesis", $"acted SpawnPlatoon escort platoon {id} ({pl.TemplateId}) for rival {r.Name} id {key}");
        }
    }

    void Grow(World world, string key, RivalRec r)
    {
        if (r.AppliedRank >= r.Rank) return;
        ulong.TryParse(key, System.Globalization.NumberStyles.HexNumber, null, out var v);
        var cid = world.LastingIds.Find(new LastingId(v));
        if (cid.IsNone || !world.Characters.TryResolveNext(cid, out int s) || world.Characters.Cold(s) is not { Stats: { } st }) return;   // not loaded: later
        int steps = r.Rank - r.AppliedRank;
        foreach (var name in _cfg.grow_stats)
        {
            if (!Enum.TryParse<StatsEnumerated>(name, out var stat)) continue;
            try { st.Gain(stat, _cfg.grow_xp * steps); }
            catch (Exception e) { _failed++; FirstOk("Stats.Gain", false, e.Message); return; }
        }
        FirstOk("Stats.Gain", true);
        r.AppliedRank = r.Rank; _grown++;
        Kmm.Log("nemesis", $"acted Stats.Gain rival {r.Name} id {key} rank {r.Rank} stats {string.Join(",", _cfg.grow_stats)} +{_cfg.grow_xp * steps} each");
    }

    // The man's squad has no platoon, so the engine would drop it with its sector. While he is loaded and on his feet a band of his own faction
    // and template, a platoon the engine keeps, is made near him, and the same man joins it: body, gear, wounds and skills stay his. From then on he is a
    // rival of the roam tier. If he unloads first, the sector keeps him where he stood (KeepWild) or he is gone for good; no copy is ever made.
    void SquadTier(World world, string key, RivalRec r, CharacterId player)
    {
        if (_oldBands) return;
        ulong.TryParse(key, System.Globalization.NumberStyles.HexNumber, null, out var v);
        var cid = world.LastingIds.Find(new LastingId(v));
        var t = world.Characters;
        if (cid.IsNone || !t.TryResolveNext(cid, out int s) || t.Cold(s) is not { } c) return;   // off screen: wait
        if (c.Medical is not { Dead: false, Incapacitated: false } || c.InCombat || !c.CarriedBy.IsNone || c.IsImprisoned) return;
        var band = r.Band >= 0 ? world.Platoons.Find(r.Band) : null;
        if (band == null || band.Dead)
        {
            var at = new Vector2(t.Next[s].Position.X, t.Next[s].Position.Z);
            int site = -1; float best = float.MaxValue;
            for (int i = 0; i < _pop!.Data.Sites.Count; i++)
            {
                var sp = _pop.Data.Sites[i].Position;
                float d = Vector2.DistanceSquared(new Vector2(sp.X, sp.Z), at);
                if (d < best) { best = d; site = i; }
            }
            int id = _pop.SpawnPlatoon(world, r.FactionIdx, r.Template, site, at, _cfg.band_ring[0], _cfg.band_ring[1], 0, 0);
            FirstOk("SpawnPlatoon(band)", id >= 0, "no walkable point, unknown template or faction");
            if (id < 0) { _failed++; return; }
            r.Band = id;
            if (world.Platoons.Find(id) is { } bandPl) bandPl.ModTags[Mark] = TagPrefix + key;
            Kmm.Log("nemesis", $"acted SpawnPlatoon band {id} ({r.Template}) for {r.Name} id {key}");
            return;
        }
        if (band.State != PlatoonState.Loaded || band.SquadId < 0 || world.Squads.Find(band.SquadId) is not { Dead: false }) return;
        // the engine moves a man between squads only together with a change of faction: out and back within one serial step
        int other = -1;
        for (int f = 0; f < _pop!.Data.Factions.Count && other < 0; f++)
            if (f != c.Faction && f != _pop.Data.WildlifeFaction && !_pop.Data.IsPlayerFaction(world, f)) other = f;
        int own = c.Faction;
        bool ok = other >= 0 && _pop.Defect(world, cid, other) && _pop.Defect(world, cid, own, band.SquadId);
        FirstOk("Defect(into his band)", ok, "refused");
        if (!ok) { if (c.Faction != own) _pop.Defect(world, cid, own); _failed++; return; }
        world.CharacterTags.Set(cid, ModId, TagPrefix + key);
        _platoonOf[key] = band.Id;
        r.Tier = "roam"; r.Band = -1; _bands++;
        Kmm.Log("nemesis", $"acted Defect {r.Name} id {key} joined band platoon {band.Id}");
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(State.RollCounter);
        h.Add(State.LastDay);
        h.Add(State.LastBirth);
        h.Add(State.Rivals.Count);
        foreach (var kv in State.Rivals.OrderBy(x => x.Key, StringComparer.Ordinal))
        {
            var r = kv.Value;
            h.Add(Kmm.Hash(kv.Key)); h.Add(Kmm.Hash(r.Name)); h.Add(Kmm.Hash(r.Epithet ?? "")); h.Add(Kmm.Hash(r.Kind)); h.Add(r.Hunter ? 1 : 0);
            h.Add(r.Rank); h.Add(r.AppliedRank); h.Add(r.Meetings);
            h.Add(r.BornHours); h.Add(r.LastMeet); h.Add(r.ReturnAt); h.Add(r.HuntUntil);
            h.Add(r.Phase); h.Add(r.Returns); h.Add(r.Dead ? 1 : 0);
            h.Add(Kmm.Hash(r.Tier)); h.Add(Kmm.Hash(r.Template)); h.Add(r.FactionIdx); h.Add(r.Band);
        }
    }
}
