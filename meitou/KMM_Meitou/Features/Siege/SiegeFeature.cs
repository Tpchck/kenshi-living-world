using System.Numerics;
using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Siege;

/// <summary>
/// Siege (docs/modules/meitou/siege.md, design row "siege"): follows the director's "campaign" event against an NPC town, reads the
/// real campaign (phase, platoons) and the town's resident platoons, and at the verdict puts the attacker's
/// own variant of the town in place (ApplyTownVersion). The owner change is published as "town_taken" by the director's census.
/// </summary>
sealed class SiegeFeature : IKmmFeature
{
    public string Id => "siege";
    internal sealed record SiegeLine(float FromX, float FromZ, float ToX, float ToZ, bool AtWalls);
    internal sealed record SiegeIntelRow(string Town, string Attacker, bool AtWalls, float TownX, float TownZ);
    static volatile SiegeLine[] _lines = Array.Empty<SiegeLine>();
    static volatile SiegeIntelRow[] _intel = Array.Empty<SiegeIntelRow>();
    internal static SiegeLine[] ReadLines() => _lines;
    internal static void PublishLines(SiegeLine[] lines) => _lines = lines;
    internal static SiegeIntelRow[] ReadIntel() => _intel;
    internal static void PublishIntel(SiegeIntelRow[] intel) => _intel = intel;
    public void Register(ModContext c)
    {
        c.AddSystem("kmm.siege", _ => new SiegeSystem(), SystemAnchor.End);
        Veterans.Register(c);
    }
}

sealed class SiegeSystem : KmmStateSystem<SiegeState>, ITickSystem, IModSaveData, ITownSwitchObserver, IWorldReady, IStateHashed
{
    const string Id = "siege";
    readonly SiegeConfig _cfg = Kmm.Config<SiegeConfig>(Id);
    readonly HashSet<string> _first = new();
    long _cursor;
    int _lastHour = int.MinValue, _lastDay = int.MinValue;
    int _takingSite = -1;

    int _events, _tracked, _skipped, _arrived, _fell, _failed, _versionOk, _versionWait, _sacked, _rehomed, _gone;

    public void Ready(World world, bool fromSave)
    {
        _cursor = 0;
        _lastHour = int.MinValue;
        _lastDay = int.MinValue;
        _events = _tracked = _skipped = _arrived = _fell = _failed = _versionOk = _versionWait = _sacked = _rehomed = _gone = 0;
        _first.Clear();
        Veterans.Reset();
        var pop = world.SystemOf<PopulationSystem>();
        if (pop != null) PublishMapLines(world, pop);
        else
        {
            SiegeFeature.PublishLines(Array.Empty<SiegeFeature.SiegeLine>());
            SiegeFeature.PublishIntel(Array.Empty<SiegeFeature.SiegeIntelRow>());
        }
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int hour = (int)Math.Floor(world.GameHours);
        if (hour == _lastHour) return;
        _lastHour = hour;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null) return;
        try
        {
            ReadEvents(world, pop);
            foreach (var s in State.Active.ToList()) Step(world, pop, s);
            PublishMapLines(world, pop);
            Veterans.Step(world, pop, key => WearNow(key, world.GameHours), State.VeteransDue);
        }
        catch (Exception e) { Kmm.Log(Id, "tick failed: " + e); }
        int d = (int)Math.Floor(world.GameHours / 24.0);
        if (d != _lastDay)
        {
            if (_lastDay != int.MinValue)
                Kmm.Log(Id, $"day {_lastDay}: events={_events} tracked={_tracked} skipped={_skipped} open={State.Active.Count} arrived={_arrived} " +
                    $"fell={_fell} failed={_failed} version_ok={_versionOk} version_wait={_versionWait} sacked={_sacked} rehomed={_rehomed} gone={_gone}" +
                    string.Concat(State.Active.Select(s => " | " + March(world, s))));
            _events = _tracked = _skipped = _arrived = _fell = _failed = _versionOk = _versionWait = _sacked = _rehomed = _gone = 0;
            _lastDay = d;
        }
    }

    internal static string SiteKey(TownSite s) => !string.IsNullOrEmpty(s.InstanceId) ? s.InstanceId : (s.Record?.Id ?? s.Index.ToString());

    static int FindSite(PopulationData d, string key)
    {
        for (int i = 0; i < d.Sites.Count; i++) if (SiteKey(d.Sites[i]) == key) return i;
        return -1;
    }

    void ReadEvents(World world, PopulationSystem pop)
    {
        var data = pop.Data;
        foreach (var e in KmmEvents.Read(world, ref _cursor))
        {
            if (e.Kind != "campaign") continue;
            _events++;
            string? fid = data.FactionId((int)e.A);
            int site = (int)e.B;
            if (fid == null || (uint)site >= (uint)data.Sites.Count) { _skipped++; continue; }
            var ts = data.Sites[site];
            string key = SiteKey(ts);
            int owner = data.FactionOfSite(site);
            string why = "";
            if (owner < 0 || data.IsPlayerFaction(world, owner)) why = "player or ownerless town";
            else if (owner == (int)e.A || data.Relations.IsAlly((int)e.A, owner)) why = "attacker is owner or ally";
            else if (State.Active.Count >= _cfg.MaxActive) why = "too many open";
            else if (State.Active.Any(x => x.TownKey == key)) why = "town already besieged";
            else if (State.Last.TryGetValue(key, out var last) && world.GameHours - last < (State.Held.Contains(key) ? _cfg.HeldCooldownDays : _cfg.CooldownDays) * 24) why = "cooldown";
            if (why.Length > 0) { _skipped++; Kmm.Log(Id, $"skip campaign {fid} -> {ts.Record?.Name}: {why}"); continue; }
            State.Seq++;
            State.Active.Add(new SiegeRec { Id = State.Seq, Attacker = fid, TownKey = key, Campaign = e.Text, Since = world.GameHours, StartedHostile = data.Relations.IsHostile((int)e.A, owner) });
            _tracked++;
            Kmm.Log(Id, $"follow siege {State.Seq}: {fid} -> {ts.Record?.Name} campaign={e.Text}");
        }
    }

    void PublishMapLines(World world, PopulationSystem pop)
    {
        if (State.Active.Count == 0)
        {
            if (SiegeFeature.ReadLines().Length != 0) SiegeFeature.PublishLines(Array.Empty<SiegeFeature.SiegeLine>());
            if (SiegeFeature.ReadIntel().Length != 0) SiegeFeature.PublishIntel(Array.Empty<SiegeFeature.SiegeIntelRow>());
            return;
        }
        var data = pop.Data;
        var list = new List<SiegeFeature.SiegeLine>(Math.Min(6, State.Active.Count));
        var intel = new List<SiegeFeature.SiegeIntelRow>(Math.Min(6, State.Active.Count));
        foreach (var s in State.Active)
        {
            if (intel.Count >= 6) break;
            int a = data.FactionIndex(s.Attacker), site = FindSite(data, s.TownKey);
            if (a < 0 || site < 0) continue;
            var to = data.Sites[site].Position;
            string townName = data.Sites[site].Record?.Name ?? s.TownKey;
            string atkName = a < data.Factions.Count ? data.FactionRecord(a).Name : s.Attacker;
            bool atWalls = s.Arrived >= 0;
            if (float.IsFinite(to.X) && float.IsFinite(to.Z))
                intel.Add(new SiegeFeature.SiegeIntelRow(townName, atkName, atWalls, to.X, to.Z));
            float fx = float.NaN, fz = float.NaN;
            var inst = FindInstance(pop, a, site, s.Campaign);
            var lead = inst != null ? world.Platoons.Find(inst.Leader) : null;
            if (lead != null) { fx = lead.Position.X; fz = lead.Position.Y; }
            else
            {
                for (int i = 0; i < data.Sites.Count; i++)
                    if (data.FactionOfSite(i) == a) { fx = data.Sites[i].Position.X; fz = data.Sites[i].Position.Z; break; }
            }
            if (!float.IsFinite(fx) || !float.IsFinite(fz) || !float.IsFinite(to.X) || !float.IsFinite(to.Z)) continue;
            list.Add(new SiegeFeature.SiegeLine(fx, fz, to.X, to.Z, atWalls));
        }
        SiegeFeature.PublishLines(list.Count > 0 ? list.ToArray() : Array.Empty<SiegeFeature.SiegeLine>());
        SiegeFeature.PublishIntel(intel.Count > 0 ? intel.ToArray() : Array.Empty<SiegeFeature.SiegeIntelRow>());
    }

    // where an open siege stands: the campaign's phase and the leader's distance to the town
    static string March(World world, SiegeRec s)
    {
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null) return s.TownKey;
        int a = pop.Data.FactionIndex(s.Attacker), site = FindSite(pop.Data, s.TownKey);
        var inst = site < 0 ? null : FindInstance(pop, a, site, s.Campaign);
        if (inst == null) return $"{s.Id}: no campaign";
        var c = pop.Data.Sites[site].Position;
        var lead = world.Platoons.Find(inst.Leader);
        return $"{s.Id}: phase={inst.Phase} men={inst.Men} platoons={inst.Platoons.Count} dist={(lead == null ? -1 : Vector2.Distance(lead.Position, new Vector2(c.X, c.Z))):0}";
    }

    static CampaignInstance? FindInstance(PopulationSystem pop, int faction, int site, string campaign)
    {
        foreach (var m in pop.Wars)
        {
            if (m.Faction != faction) continue;
            foreach (var c in m.Actives)
                if (c.Target.Site == site && c.CampaignId == campaign) return c;
        }
        return null;
    }

    static bool Queued(PopulationSystem pop, int faction, int site, string campaign)
    {
        foreach (var m in pop.Wars)
            if (m.Faction == faction)
                foreach (var r in m.Requests) if (r.Target.Site == site && r.CampaignId == campaign) return true;
        return false;
    }

    void Step(World world, PopulationSystem pop, SiegeRec s)
    {
        var data = pop.Data;
        int a = data.FactionIndex(s.Attacker), site = FindSite(data, s.TownKey);
        if (a < 0 || site < 0) { Drop(world, s, "faction or town gone"); return; }
        int owner = data.FactionOfSite(site);
        if (owner < 0 || data.IsPlayerFaction(world, owner)) { Drop(world, s, "player or ownerless town"); return; }
        if (owner == a) { Drop(world, s, "attacker already owns it"); return; }
        var ts = data.Sites[site];
        double now = world.GameHours;
        if (data.Relations.IsAlly(a, owner) || (s.StartedHostile && !data.Relations.IsHostile(a, owner)))
        {
            Retire(FindInstance(pop, a, site, s.Campaign), now);
            Drop(world, s, "truce or alliance halted march");
            KmmEvents.Publish(world, "siege_end", a, site, 0, "truce");
            Kmm.Log(Id, $"acted truce_halted_siege {s.Id}: {s.Attacker} -> {ts.Record?.Name}");
            return;
        }

        if (s.Taking)
        {
            if (now - s.TakingSince > _cfg.TakeRetryHours) { Drop(world, s, "zone stayed active, town not taken"); return; }
            TryTake(world, pop, s, a, owner, site);
            return;
        }

        var inst = FindInstance(pop, a, site, s.Campaign);
        if (inst == null)
        {
            if (s.Arrived >= 0) { Verdict(world, pop, s, a, owner, site); return; }
            if (Queued(pop, a, site, s.Campaign) && now - s.Since < _cfg.RequestWaitHours) return;
            _gone++;
            Drop(world, s, "campaign never reached the walls");
            return;
        }
        // at the walls: the engine's phase 1, or its arrival stamp. A campaign with an announcement waits in phase 0 until its leader has spoken,
        // and the leader of an unloaded platoon never does (PopulationCampaigns.cs UpdateArrival): off screen the stamp is the arrival.
        if (inst.Phase == 0 && inst.ArrivedAt < 0)
        {
            if (now - s.Since > _cfg.MarchDays * 24) { _gone++; Retire(inst, now); Drop(world, s, "the march took too long"); }
            return;
        }
        bool justArrived = s.Arrived < 0;
        if (justArrived) { s.Arrived = now; _arrived++; }
        Count(world, pop, s, inst, site, owner);
        if (justArrived)
        {
            string townName = ts.Record?.Name ?? s.TownKey;
            Kmm.Log(Id, $"siege {s.Id} at the walls: {s.Attacker} -> {townName} phase={inst.Phase}");
            KmmEvents.Publish(world, "siege_relief_needed", a, site, s.Att, townName);
            Kmm.Log(Id, $"acted siege_relief_needed {s.Id}: {s.Attacker} -> {townName} att={s.Att}");
        }
        if (inst.Phase >= 2 || now - s.Arrived >= _cfg.SiegeHours) Verdict(world, pop, s, a, owner, site);
    }

    // Real platoons: the campaign's own at the walls against the town's resident platoons of the owner.
    void Count(World world, PopulationSystem pop, SiegeRec s, CampaignInstance inst, int site, int owner)
    {
        var ts = pop.Data.Sites[site];
        var c = new Vector2(ts.Position.X, ts.Position.Z);
        float reach = (ts.Town?.Radius ?? 1500f) + _cfg.ReachMargin;
        int att = 0, def = 0;
        var ids = new HashSet<int>(inst.Platoons);
        if (inst.Leader >= 0) ids.Add(inst.Leader);
        foreach (int id in ids)
        {
            var p = world.Platoons.Find(id);
            if (p == null || p.Dead || p.Imprisoned) continue;
            if (Vector2.Distance(p.Position, c) <= reach) att += Math.Max(p.Size, 1);
        }
        foreach (var p in world.Platoons.All)
            if (p.Origin == site && !p.Dead && !p.Imprisoned && p.Campaign == null && p.Faction == owner) def += Math.Max(p.Size, 1);
        // a town nobody has loaded has no resident platoons: its garrison is the one the data would house, less what earlier sieges cost it
        s.Att = att; s.Def = def > 0 ? def : (int)Math.Max(0, TownFacts.Garrison(pop.Data, site) - WearNow(s.TownKey, world.GameHours));
    }

    double WearNow(string key, double now) =>
        State.Wear.TryGetValue(key, out var w) ? w.Men * Math.Max(0, 1 - (now - w.At) / (_cfg.WearMendDays * 24)) : 0;

    void Verdict(World world, PopulationSystem pop, SiegeRec s, int a, int owner, int site)
    {
        var data = pop.Data;
        var ts = data.Sites[site];
        double need = Math.Max(s.Def, _cfg.DefenderFloor) * _cfg.Ratio;
        bool fall = s.Att >= _cfg.MinAttackers && s.Att >= need;
        Kmm.Log(Id, $"verdict siege {s.Id}: {s.Attacker} -> {ts.Record?.Name} attackers={s.Att} defenders={s.Def} need={need:0.0} fall={fall}");
        if (!fall)
        {
            _failed++;
            Wear(world, s);
            End(world, s, a, site, "held");
            return;
        }
        string? variant = TownFacts.VariantOf(data, ts, s.Attacker);
        if (variant == null)
        {
            Sack(world, pop, s, a, owner, site);
            return;
        }
        s.Variant = variant; s.Taking = true; s.TakingSince = world.GameHours;
        TryTake(world, pop, s, a, owner, site);
    }

    // The data gives the attacker no version of the town to hold: he plunders it and leaves. The purses in the world go to his leader's platoon,
    // the shops run short (economy reads the event), the garrison is worn as after a siege it held.
    void Sack(World world, PopulationSystem pop, SiegeRec s, int a, int owner, int site)
    {
        var inst = FindInstance(pop, a, site, s.Campaign);
        long moved = 0;
        if (inst != null && world.Platoons.Find(inst.Leader) is { Dead: false } lead)
        {
            var purses = TownPurses.Of(world, site, owner);
            moved = purses.MoveTo(world, lead, (long)(purses.Total * _cfg.SackShare));
        }
        Wear(world, s);
        _sacked++;
        Kmm.Log(Id, $"acted sack siege {s.Id}: {pop.Data.Sites[site].Record?.Name} by {s.Attacker}, cats {moved} (the data has no version of the town for him; owner unchanged)");
        End(world, s, a, site, "sacked");
    }

    void Wear(World world, SiegeRec s) =>
        State.Wear[s.TownKey] = new TownWear { Men = WearNow(s.TownKey, world.GameHours) + s.Att * _cfg.WearShare, At = world.GameHours };

    void TryTake(World world, PopulationSystem pop, SiegeRec s, int a, int owner, int site)
    {
        var ts = pop.Data.Sites[site];
        bool ok = false;
        _takingSite = site;
        try
        {
            ok = pop.ApplyTownVersion(world, site, s.Variant, _cfg.KeepResidents);
            if (_first.Add("ver")) Kmm.Log(Id, $"first ApplyTownVersion {(ok ? "ok" : "refused")} town={ts.Record?.Name} version={s.Variant}");
        }
        catch (Exception e) { if (_first.Add("verf")) Kmm.Log(Id, "first ApplyTownVersion failed: " + e.Message); }
        finally { _takingSite = -1; }
        if (!ok) { _versionWait++; return; }
        _versionOk++; _fell++;
        Kmm.Log(Id, $"acted ApplyTownVersion {ts.Record?.Name} -> {s.Variant} (attacker {s.Attacker}, old owner {pop.Data.FactionId(owner)}) keepResidents={_cfg.KeepResidents}");
        End(world, s, a, site, "fell");
    }

    // The campaign is over with the verdict: phase 2, the engine's own end (it frees the platoons 3 hours later and the faction may march again).
    static void Retire(CampaignInstance? inst, double now)
    {
        if (inst == null || inst.Phase >= 2) return;
        inst.Phase = 2;
        inst.PhaseStart = now;
    }

    void End(World world, SiegeRec s, int attacker, int site, string how)
    {
        if (world.SystemOf<PopulationSystem>() is { } pop) Retire(FindInstance(pop, attacker, site, s.Campaign), world.GameHours);
        State.Active.Remove(s);
        State.Last[s.TownKey] = world.GameHours;
        if (how == "held") State.Held.Add(s.TownKey); else State.Held.Remove(s.TownKey);   // a held town is tried again sooner
        if (how == "fell") State.Wear.Remove(s.TownKey);
        KmmEvents.Publish(world, "siege_end", attacker, site, how == "held" ? 0 : 1, how);
    }

    void Drop(World world, SiegeRec s, string why)
    {
        State.Active.Remove(s);
        State.Last[s.TownKey] = world.GameHours;
        Kmm.Log(Id, $"drop siege {s.Id}: {why}");
    }

    // The old residents left homeless by our own change go to the nearest town of their faction (survivors), not despawned.
    public void TownSwitched(World world, in TownSwitch change)
    {
        if (change.Site != _takingSite || change.Homeless.Count == 0) return;
        try
        {
            var pop = world.SystemOf<PopulationSystem>();
            if (pop == null) return;
            var data = pop.Data;
            var from = data.Sites[change.Site];
            var fc = new Vector2(from.Position.X, from.Position.Z);
            foreach (int pid in change.Homeless)
            {
                var p = world.Platoons.Find(pid);
                if (p == null) continue;
                int best = -1; float bd = float.MaxValue;
                for (int i = 0; i < data.Sites.Count; i++)
                {
                    if (i == change.Site || data.FactionOfSite(i) != p.Faction || pop.StatusOf(i) != SiteStatus.Unloaded) continue;
                    float d = Vector2.Distance(fc, new Vector2(data.Sites[i].Position.X, data.Sites[i].Position.Z));
                    if (d < bd) { bd = d; best = i; }
                }
                if (best < 0) continue;
                bool ok = pop.RehomePlatoon(world, pid, best);
                if (_first.Add("rehome")) Kmm.Log(Id, $"first RehomePlatoon {(ok ? "ok" : "refused")}");
                if (ok) { _rehomed++; Kmm.Log(Id, $"acted RehomePlatoon platoon={pid} size={p.Size} to {data.Sites[best].Record?.Name}"); }
            }
        }
        catch (Exception e) { Kmm.Log(Id, "town switch observer failed: " + e.Message); }
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(State.Seq);
        h.Add(State.Active.Count);
        foreach (var s in State.Active.OrderBy(x => x.Id))
        {
            h.Add(s.Id); h.Add(Kmm.Hash(s.Attacker)); h.Add(Kmm.Hash(s.TownKey)); h.Add(Kmm.Hash(s.Campaign));
            h.Add(s.Since); h.Add(s.Arrived); h.Add(s.Att); h.Add(s.Def);
            h.Add(s.Taking ? 1 : 0); h.Add(s.TakingSince); h.Add(Kmm.Hash(s.Variant)); h.Add(s.StartedHostile ? 1 : 0);
        }
        h.Add(State.VeteransDue.Count);
        foreach (var v in State.VeteransDue.OrderBy(x => x, StringComparer.Ordinal)) h.Add(Kmm.Hash(v));
        h.Add(State.Last.Count);
        foreach (var kv in State.Last.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value); }
        h.Add(State.Held.Count);
        foreach (var k in State.Held.OrderBy(x => x, StringComparer.Ordinal)) h.Add(Kmm.Hash(k));
        h.Add(State.Wear.Count);
        foreach (var kv in State.Wear.OrderBy(x => x.Key, StringComparer.Ordinal)) { h.Add(Kmm.Hash(kv.Key)); h.Add(kv.Value.Men); h.Add(kv.Value.At); }
    }
}
