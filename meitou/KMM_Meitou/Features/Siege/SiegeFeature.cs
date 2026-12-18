using System.Numerics;
using Meitou.Data.Gameplay;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Siege;

/// <summary>
/// Siege (docs/modules/meitou/siege.md, design row "siege"): follows the director's "campaign" event against an NPC town, reads the
/// real campaign (phase, platoons) and the town's resident platoons, and at the verdict breaks the gate and puts the attacker's
/// own variant of the town in place (ApplyTownVersion). The owner change is published as "town_taken" by the director's census.
/// </summary>
sealed class SiegeFeature : IKmmFeature
{
    public string Id => "siege";
    public void Register(ModContext c) => c.AddSystem("kmm.siege", _ => new SiegeSystem(), SystemAnchor.End);
}

sealed class SiegeSystem : KmmStateSystem<SiegeState>, ITickSystem, IModSaveData, ITownSwitchObserver
{
    const string Id = "siege";
    readonly SiegeConfig _cfg = Kmm.Config<SiegeConfig>(Id);
    readonly HashSet<string> _first = new();
    long _cursor;
    int _lastHour = int.MinValue, _lastDay = int.MinValue;
    int _takingSite = -1;

    int _events, _tracked, _skipped, _arrived, _fell, _failed, _gates, _versionOk, _versionWait, _noVariant, _rehomed, _gone;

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
        }
        catch (Exception e) { Kmm.Log(Id, "tick failed: " + e); }
        int d = (int)Math.Floor(world.GameHours / 24.0);
        if (d != _lastDay)
        {
            if (_lastDay != int.MinValue)
                Kmm.Log(Id, $"day {_lastDay}: events={_events} tracked={_tracked} skipped={_skipped} open={State.Active.Count} arrived={_arrived} " +
                    $"fell={_fell} failed={_failed} gates={_gates} version_ok={_versionOk} version_wait={_versionWait} no_variant={_noVariant} rehomed={_rehomed} gone={_gone}" +
                    string.Concat(State.Active.Select(s => " | " + March(world, s))));
            _events = _tracked = _skipped = _arrived = _fell = _failed = _gates = _versionOk = _versionWait = _noVariant = _rehomed = _gone = 0;
            _lastDay = d;
        }
    }

    static string SiteKey(TownSite s) => !string.IsNullOrEmpty(s.InstanceId) ? s.InstanceId : (s.Record?.Id ?? s.Index.ToString());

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
            else if (State.Active.Count >= _cfg.MaxActive) why = "too many open";
            else if (State.Active.Any(x => x.TownKey == key)) why = "town already besieged";
            else if (State.Last.TryGetValue(key, out var last) && world.GameHours - last < (State.Held.Contains(key) ? _cfg.HeldCooldownDays : _cfg.CooldownDays) * 24) why = "cooldown";
            if (why.Length > 0) { _skipped++; Kmm.Log(Id, $"skip campaign {fid} -> {ts.Record?.Name}: {why}"); continue; }
            State.Seq++;
            State.Active.Add(new SiegeRec { Id = State.Seq, Attacker = fid, TownKey = key, Campaign = e.Text, Since = world.GameHours });
            _tracked++;
            Kmm.Log(Id, $"follow siege {State.Seq}: {fid} -> {ts.Record?.Name} campaign={e.Text}");
        }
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
        if (s.Arrived < 0) { s.Arrived = now; _arrived++; Kmm.Log(Id, $"siege {s.Id} at the walls: {s.Attacker} -> {ts.Record?.Name} phase={inst.Phase}"); }
        Count(world, pop, s, inst, site, owner);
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
            State.Wear[s.TownKey] = new TownWear { Men = WearNow(s.TownKey, world.GameHours) + s.Att * _cfg.WearShare, At = world.GameHours };
            DamageGates(world, pop, s, site, a, _cfg.GateDamageFail, 1);
            End(world, s, a, site, false);
            return;
        }
        string? variant = TownFacts.VariantOf(data, ts, s.Attacker);
        if (variant == null)
        {
            _noVariant++;
            Kmm.Log(Id, $"siege {s.Id}: {ts.Record?.Name} has no override town of {s.Attacker}; owner unchanged");
            End(world, s, a, site, false);
            return;
        }
        s.Variant = variant; s.Taking = true; s.TakingSince = world.GameHours;
        TryTake(world, pop, s, a, owner, site);
    }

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
        DamageGates(world, pop, s, site, a, _cfg.GateDamageFall, _cfg.MaxGates);
        End(world, s, a, site, true);
    }

    void DamageGates(World world, PopulationSystem pop, SiegeRec s, int site, int attacker, float amount, int max)
    {
        if (s.Gate) return;
        s.Gate = true;
        var gates = pop.Data.Sites[site].Buildings.Where(b => b.IsGate && !b.Destroyed).OrderBy(b => b.Key, StringComparer.Ordinal).ToList();
        if (gates.Count == 0) { Kmm.Log(Id, $"siege {s.Id}: no standing gate in the town data"); return; }
        int start = (int)(Kmm.Roll(world, 31, (ulong)s.Id) * gates.Count);
        for (int i = 0; i < Math.Min(max, gates.Count); i++)
        {
            var g = gates[(start + i) % gates.Count];
            bool ok = false;
            try
            {
                ok = world.Fixtures.DamageBuilding(world, g.Key, amount, attacker);
                if (_first.Add("gate")) Kmm.Log(Id, $"first DamageBuilding {(ok ? "ok" : "refused")} building={g.Key}");
            }
            catch (Exception e) { if (_first.Add("gatef")) Kmm.Log(Id, "first DamageBuilding failed: " + e.Message); }
            if (ok) { _gates++; Kmm.Log(Id, $"acted DamageBuilding gate={g.Key} amount={amount} town={pop.Data.Sites[site].Record?.Name}"); }
        }
    }

    // The campaign is over with the verdict: phase 2, the engine's own end (it frees the platoons 3 hours later and the faction may march again).
    static void Retire(CampaignInstance? inst, double now)
    {
        if (inst == null || inst.Phase >= 2) return;
        inst.Phase = 2;
        inst.PhaseStart = now;
    }

    void End(World world, SiegeRec s, int attacker, int site, bool fell)
    {
        if (world.SystemOf<PopulationSystem>() is { } pop) Retire(FindInstance(pop, attacker, site, s.Campaign), world.GameHours);
        State.Active.Remove(s);
        State.Last[s.TownKey] = world.GameHours;
        if (fell) { State.Held.Remove(s.TownKey); State.Wear.Remove(s.TownKey); } else State.Held.Add(s.TownKey);
        KmmEvents.Publish(world, "siege_end", attacker, site, fell ? 1 : 0, fell ? "fell" : "held");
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
}
