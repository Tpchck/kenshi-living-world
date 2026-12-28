using System.Numerics;
using Kmm.Meitou.Features.Chronicle;
using Meitou.Data.Gameplay.Bodies;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Combat;
using Meitou.Simulation.Dialogue;
using Meitou.Simulation.Locks;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Sanity;

public sealed record TavernRespiteCommand(CharacterId Character) : SimCommand;

public enum ResolveState
{
    Steady = 0,
    Broken = 1,
    ChromeFrenzy = 2,
    WastelandDread = 3,
    IronWill = 4,
}

public sealed class SanityRec
{
    public float Score { get; set; } = 75f;
    public int Resolve { get; set; }
    public float ResolveHoursLeft { get; set; }
}

public sealed class SanityState
{
    public Dictionary<ulong, SanityRec> Minds { get; set; } = new();
    public int LastHour { get; set; } = int.MinValue;
    public int LastDay { get; set; } = int.MinValue;
}

/// <summary>
/// Sanity, Resolve &amp; Cyberpsychosis (Feature #22, ModMeters slot 4/4 — Darkest Dungeon x Cyberpunk x Mad Max):
/// applies symmetrically to BOTH players and non-robot NPCs. Severe shock (knockouts, limb loss, starvation,
/// harsh biomes, comrade losses, and heavy chrome load) pushes Sanity toward a Resolve Check:
/// 25% Iron Will (+8% speed, +12% XP), 75% Affliction (Shattered Mind, Chrome Frenzy, or Wasteland Dread).
/// </summary>
sealed class SanityFeature : IKmmFeature
{
    public string Id => "sanity";
    internal readonly record struct SanityView(float Score, int Resolve, int CyberLimbs);

    internal static StatusEffect? IronWillEffect;
    internal static StatusEffect? BrokenEffect;
    internal static StatusEffect? ChromeFrenzyEffect;
    internal static StatusEffect? DreadEffect;
    internal static ModMeter? SanityMeter;

    static readonly Dictionary<CharacterId, SanityView> EmptyMap = new();
    static volatile Dictionary<CharacterId, SanityView> _live = EmptyMap;
    static volatile float _avgPlayerSanity = 75f;
    static volatile int _afflictedCount;

    internal static bool TryGet(CharacterId id, out SanityView view) => _live.TryGetValue(id, out view);
    internal static float AveragePlayerSanity => _avgPlayerSanity;
    internal static int AfflictedCount => _afflictedCount;

    internal static string ResolveLabel(int r) => (ResolveState)r switch
    {
        ResolveState.Broken => "Shattered Mind",
        ResolveState.ChromeFrenzy => "Chrome Frenzy",
        ResolveState.WastelandDread => "Wasteland Dread",
        ResolveState.IronWill => "Iron Will",
        _ => "Steady",
    };

    internal static void Publish(Dictionary<CharacterId, SanityView> map, float avgPlayer, int afflicted)
    {
        _live = map.Count > 0 ? map : EmptyMap;
        _avgPlayerSanity = avgPlayer;
        _afflictedCount = afflicted;
    }

    public void Register(ModContext c)
    {
        IronWillEffect = c.AddStatusEffect(new StatusEffect("kmm.iron_will", "Iron Will")
        {
            Description = "Forged in the abyss: +8% combat speed, +12% combat XP, immune to breaking.",
            Tone = StatusEffectTone.Good,
            Tags = ["derived"],
        });
        BrokenEffect = c.AddStatusEffect(new StatusEffect("kmm.mind_broken", "Shattered Mind")
        {
            Description = "Terror and shock sap your will (-12% combat speed, -10% limb resilience). Rest in safety.",
            Tone = StatusEffectTone.Bad,
            Tags = ["injury"],
        });
        ChromeFrenzyEffect = c.AddStatusEffect(new StatusEffect("kmm.chrome_frenzy", "Chrome Frenzy")
        {
            Description = "Cyberpsychotic bloodlust: +12% attack speed, -20% block speed.",
            Tone = StatusEffectTone.Bad,
            Tags = ["injury"],
        });
        DreadEffect = c.AddStatusEffect(new StatusEffect("kmm.wasteland_dread", "Wasteland Dread")
        {
            Description = "Paranoia and despair in the wastes (-8% combat speed).",
            Tone = StatusEffectTone.Bad,
            Tags = ["injury"],
        });
        SanityMeter = c.AddMedicalMeter("Sanity");
        c.AddSystem("kmm.sanity", _ => new SanitySystem(), SystemAnchor.End);
    }
}

sealed class SanitySystem : KmmStateSystem<SanityState>, ITickSystem, IModSaveData, IKnockoutObserver, ILimbObserver, ICharacterDeathObserver, ICombatSpeedFilter, IPartMaxFilter, IExperienceFilter, IWorldReady, IStateHashed
{
    const float DefaultSanity = 75f;
    static readonly Vector4 ColShattered = new(0.95f, 0.24f, 0.24f, 1f);
    static readonly Vector4 ColChrome = new(0.98f, 0.36f, 0.72f, 1f);
    static readonly Vector4 ColDread = new(0.95f, 0.68f, 0.20f, 1f);
    static readonly Vector4 ColIron = new(0.98f, 0.86f, 0.32f, 1f);

    readonly object _gate = new();
    long _evCursor;
    int _firstSpeed, _firstPart, _firstXp;
    bool _firstMeter, _firstResolve, _firstCatharsis, _refreshAfterLoad;
    int _refreshTicks;
    int _breaksDay, _virtuesDay;

    static ulong KeyOf(CharacterCold cold, int slot)
        => cold.LastingId.Value != 0 ? cold.LastingId.Value : (ulong)cold.SpawnedTick * 1000003UL + (ulong)slot;

    static bool IsEligibleMind(CharacterCold? c)
        => c is { Medical.Dead: false } && c.Fighter?.IsAnimal != true && c.Race is not { IsRobot: true };

    static int CountCyberLimbs(CharacterCold c)
    {
        if (c.Medical is not { } med) return 0;
        int n = 0;
        for (int i = 0; i < 4; i++)
            if (med.LimbPart(i)?.Limb == LimbState.Replaced) n++;
        return n;
    }

    static float CapForChrome(int cyberLimbs) => Math.Clamp(100f - cyberLimbs * 7f, 68f, 100f);

    public void Ready(World world, bool fromSave)
    {
        _evCursor = 0;
        _breaksDay = _virtuesDay = 0;
        _firstSpeed = _firstPart = _firstXp = 0;
        _firstMeter = _firstResolve = _firstCatharsis = false;
        lock (_gate)
        {
            SyncLiveAndMetersLocked(world);
            _refreshAfterLoad = fromSave && State.Minds.Count > 0;
            _refreshTicks = 0;
        }
        Kmm.Log("sanity", $"ready fromSave={fromSave} stored={State.Minds.Count} avg={SanityFeature.AveragePlayerSanity:0.0}% afflicted={SanityFeature.AfflictedCount}");
    }

    SanityRec GetOrCreateLocked(ulong key, float cap)
    {
        if (!State.Minds.TryGetValue(key, out var rec))
        {
            rec = new SanityRec { Score = Math.Min(cap, DefaultSanity) };
            State.Minds[key] = rec;
        }
        return rec;
    }

    void ApplyShockLocked(World world, ulong key, CharacterId cid, CharacterCold c, float delta)
    {
        int chrome = CountCyberLimbs(c);
        float cap = CapForChrome(chrome);
        var rec = GetOrCreateLocked(key, cap);
        rec.Score = Math.Clamp(rec.Score + delta, 0f, cap);
        if (rec.Score <= 20f && rec.Resolve == 0)
            TriggerResolveCheckLocked(world, key, cid, c, rec, chrome, cap);
    }

    void AdjustAllPlayerLocked(World world, float delta)
    {
        var t = world.Characters;
        for (int i = 0; i < t.HighWater; i++)
        {
            if (t.Cold(i) is not { IsPlayer: true } c || !IsEligibleMind(c)) continue;
            ApplyShockLocked(world, KeyOf(c, i), t.IdOf(i), c, delta);
        }
    }

    void TriggerResolveCheckLocked(World world, ulong key, CharacterId cid, CharacterCold c, SanityRec rec, int cyberLimbs, float cap)
    {
        double r = Kmm.Roll(world, key ^ 0x53414E49UL, (ulong)Math.Max(1, world.Tick));
        if (r < 0.25)
        {
            rec.Resolve = (int)ResolveState.IronWill;
            rec.Score = Math.Min(cap, 85f);
            rec.ResolveHoursLeft = 24f;
            _virtuesDay++;
        }
        else
        {
            if (cyberLimbs >= 2 && r < 0.78) rec.Resolve = (int)ResolveState.ChromeFrenzy;
            else if (r < 0.55) rec.Resolve = (int)ResolveState.Broken;
            else if (r < 0.80) rec.Resolve = (int)ResolveState.ChromeFrenzy;
            else rec.Resolve = (int)ResolveState.WastelandDread;
            rec.ResolveHoursLeft = 24f;
            _breaksDay++;
        }
        if (!_firstResolve)
        {
            _firstResolve = true;
            Kmm.Log("sanity", $"first resolve_tested ok: {world.Characters.NameOf(cid)} -> {SanityFeature.ResolveLabel(rec.Resolve)} (player={c.IsPlayer} chrome={cyberLimbs})");
        }
        if (c.IsPlayer)
            KmmEvents.Publish(world, "resolve_tested", rec.Resolve, -1, rec.Score, world.Characters.NameOf(cid));
    }

    public void KnockoutChanged(World world, in KnockoutChange change)
    {
        if (!change.Unconscious || !KmmSettings.Instance.SanitySystem) return;
        var t = world.Characters;
        if (!t.TryResolveNext(change.Character, out int s) || t.Cold(s) is not { } c || !IsEligibleMind(c)) return;
        float delta = c.IsPlayer ? -18f : -22f;
        lock (_gate)
        {
            ApplyShockLocked(world, KeyOf(c, s), change.Character, c, delta);
            SyncLiveAndMetersLocked(world);
        }
    }

    public void LimbChanged(World world, in LimbChange change)
    {
        if (!change.Lost || !KmmSettings.Instance.SanitySystem) return;
        var t = world.Characters;
        if (!t.TryResolveNext(change.Character, out int s) || t.Cold(s) is not { } c || !IsEligibleMind(c)) return;
        lock (_gate)
        {
            ApplyShockLocked(world, KeyOf(c, s), change.Character, c, -32f);
            SyncLiveAndMetersLocked(world);
        }
    }

    public void Died(World world, in CharacterDeath death)
    {
        if (!KmmSettings.Instance.SanitySystem) return;
        var t = world.Characters;
        if (!t.TryResolveNext(death.Victim, out int s) || t.Cold(s) is not { IsPlayer: true }) return;
        lock (_gate)
        {
            AdjustAllPlayerLocked(world, -22f);
            SyncLiveAndMetersLocked(world);
        }
    }

    public float Rate(World world, in CombatSpeedAsk ask)
    {
        if (!KmmSettings.Instance.SanitySystem || ask.Rate <= 0f) return ask.Rate;
        if (ask.Kind is not (CombatSpeedKind.Attack or CombatSpeedKind.Block)) return ask.Rate;
        if (!SanityFeature.TryGet(ask.Character, out var view)) return ask.Rate;
        float mult = (ResolveState)view.Resolve switch
        {
            ResolveState.IronWill => 1.08f,
            ResolveState.Broken => 0.88f,
            ResolveState.ChromeFrenzy => ask.Kind == CombatSpeedKind.Attack ? 1.12f : 0.80f,
            ResolveState.WastelandDread => 0.92f,
            _ => view.Score >= 88f ? 1.08f : view.Score <= 25f ? 0.92f : 1.0f,
        };
        // Chrome Reflexes (Cyberpunk upside, symmetrical for players & NPCs): heavy chrome boosts combat speed at the cost of lower sanity cap
        if (view.CyberLimbs >= 2)
            mult *= view.CyberLimbs >= 3 ? 1.06f : 1.04f;
        if (mult == 1.0f) return ask.Rate;
        float next = ask.Rate * mult;
        if (!float.IsFinite(next) || next <= 0f) return ask.Rate;
        if (Interlocked.Exchange(ref _firstSpeed, 1) == 0)
            Kmm.Log("sanity", $"first ICombatSpeedFilter ok: state={SanityFeature.ResolveLabel(view.Resolve)} kind={ask.Kind} mult={mult:0.00}");
        return next;
    }

    public float Max(World world, in PartMaxAsk ask)
    {
        if (!KmmSettings.Instance.SanitySystem || ask.Max <= 0f) return ask.Max;
        if (!SanityFeature.TryGet(ask.Character, out var view) || (ResolveState)view.Resolve != ResolveState.Broken) return ask.Max;
        float next = ask.Max * 0.90f;
        if (!float.IsFinite(next) || next <= 1f) return ask.Max;
        if (Interlocked.Exchange(ref _firstPart, 1) == 0)
            Kmm.Log("sanity", "first IPartMaxFilter ok: Shattered Mind mult=0.90");
        return next;
    }

    public float Gain(World world, in ExperienceGain gain)
    {
        if (!KmmSettings.Instance.SanitySystem || gain.Amount <= 0f) return gain.Amount;
        if (!SanityFeature.TryGet(gain.Character, out var view)) return gain.Amount;
        if ((ResolveState)view.Resolve != ResolveState.IronWill && view.Score < 88f) return gain.Amount;
        float next = gain.Amount * 1.12f;
        if (!float.IsFinite(next) || next <= 0f) return gain.Amount;
        if (Interlocked.Exchange(ref _firstXp, 1) == 0)
            Kmm.Log("sanity", "first IExperienceFilter ok: Iron Will mult=1.12");
        return next;
    }

    void HandleTavernRespite(World world, IReadOnlyList<SimCommand> commands)
    {
        if (!KmmSettings.Instance.SanitySystem || commands.Count == 0) return;
        var pop = world.SystemOf<PopulationSystem>();
        var dlg = world.SystemOf<DialogueSystem>();
        var t = world.Characters;
        for (int ci = 0; ci < commands.Count; ci++)
        {
            if (commands[ci] is not TavernRespiteCommand cmd) continue;
            if (!t.TryResolveNext(cmd.Character, out int s) || t.Cold(s) is not { IsPlayer: true } c || !IsEligibleMind(c)) continue;
            bool inTown = false, inOutpost = false;
            if (pop != null)
            {
                var pos = t.Previous[s].Position;
                inTown = pop.Data.TownAt(pos) >= 0;
                if (!inTown)
                {
                    foreach (var pt in world.Buildings.Towns)
                    {
                        if (pt.Twin || !pop.Data.IsPlayerFaction(world, pt.Owner)) continue;
                        float dx = pt.Position.X - pos.X, dz = pt.Position.Z - pos.Z;
                        if (dx * dx + dz * dz <= pt.Radius * pt.Radius) { inOutpost = true; break; }
                    }
                }
            }
            if (!inTown && !inOutpost)
            {
                dlg?.Say(world, cmd.Character, "Need a town bar or outpost bunk to steady my nerves.", new SpeechOptions { OnlyWhenFree = false, Logged = false });
                continue;
            }
            long cost = inOutpost ? 250L : 450L;
            if (world.Player.Money < cost)
            {
                dlg?.Say(world, cmd.Character, $"Need {cost} cats for a proper drink and quiet bunk.", new SpeechOptions { OnlyWhenFree = false, Logged = false });
                continue;
            }
            world.Player.Money -= cost;
            ulong k = KeyOf(c, s);
            int chrome = CountCyberLimbs(c);
            float cap = CapForChrome(chrome);
            float after;
            lock (_gate)
            {
                var rec = GetOrCreateLocked(k, cap);
                if (rec.Resolve == (int)ResolveState.ChromeFrenzy)
                {
                    rec.Score = Math.Min(cap, rec.Score + 20f);
                    rec.ResolveHoursLeft *= 0.5f;
                    if (rec.ResolveHoursLeft < 2f) { rec.Resolve = 0; rec.ResolveHoursLeft = 0f; }
                }
                else
                {
                    rec.Score = Math.Min(cap, rec.Score + 35f);
                    if (rec.Resolve is (int)ResolveState.WastelandDread or (int)ResolveState.Broken)
                    {
                        rec.Resolve = 0;
                        rec.ResolveHoursLeft = 0f;
                    }
                }
                after = rec.Score;
                SyncLiveAndMetersLocked(world);
            }
            dlg?.Say(world, cmd.Character, "Strong grog and a warm fire — the wasteland whispers fade for now.", new SpeechOptions { OnlyWhenFree = false, Logged = false });
            Kmm.Log("sanity", $"acted tavern_respite {t.NameOf(cmd.Character)} outpost={inOutpost} cost={cost} sanity={after:0}%");
        }
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        if (commands.Count > 0) HandleTavernRespite(world, commands);
        if (_refreshAfterLoad && world.Characters.HighWater > 0)
        {
            bool done = false;
            int stored, aff;
            lock (_gate)
            {
                SyncLiveAndMetersLocked(world);
                _refreshTicks++;
                stored = State.Minds.Count;
                aff = SanityFeature.AfflictedCount;
                if (_refreshTicks >= 10 || SanityFeature.AveragePlayerSanity != DefaultSanity || aff > 0)
                {
                    _refreshAfterLoad = false;
                    done = true;
                }
            }
            if (done) Kmm.Log("sanity", $"reload sanity restored ok: stored={stored} afflicted={aff}");
        }

        float evDelta = 0f;
        bool catharsis = false;
        foreach (var e in KmmEvents.Read(world, ref _evCursor))
        {
            if (e.Kind == "boss_down" || (e.Kind == "rival" && e.Text == "death"))
            {
                catharsis = true;
                evDelta += 22f;
                continue;
            }
            evDelta += e.Kind switch
            {
                "battle_summary" => e.Value >= 0 ? 14f : -12f,
                "contract_completed" => 15f,
                "bounty_paid" => 10f,
                "warband_renown" => 15f,
                "trauma_suffered" => e.A >= 3 ? -16f : -10f,
                "dark_surgery" => -8f,
                _ => 0f,
            };
        }
        if ((evDelta != 0f || catharsis) && KmmSettings.Instance.SanitySystem)
        {
            lock (_gate)
            {
                if (catharsis)
                {
                    var ct = world.Characters;
                    for (int i = 0; i < ct.HighWater; i++)
                    {
                        if (ct.Cold(i) is not { IsPlayer: true } cc || !IsEligibleMind(cc)) continue;
                        ulong ck = KeyOf(cc, i);
                        var rec = GetOrCreateLocked(ck, CapForChrome(CountCyberLimbs(cc)));
                        if (rec.Resolve == (int)ResolveState.WastelandDread)
                        {
                            rec.Resolve = 0;
                            rec.ResolveHoursLeft = 0f;
                        }
                        else if (rec.Resolve is (int)ResolveState.Broken or (int)ResolveState.ChromeFrenzy)
                        {
                            rec.ResolveHoursLeft -= 10f;
                            if (rec.ResolveHoursLeft <= 0.1f) { rec.Resolve = 0; rec.ResolveHoursLeft = 0f; }
                        }
                    }
                    if (!_firstCatharsis)
                    {
                        _firstCatharsis = true;
                        Kmm.Log("sanity", "first catharsis stress relief ok (+22 sanity, -10h affliction)");
                    }
                }
                if (evDelta != 0f) AdjustAllPlayerLocked(world, evDelta);
                SyncLiveAndMetersLocked(world);
            }
        }

        int hour = (int)Math.Floor(world.GameHours);
        if (hour == State.LastHour) return;
        State.LastHour = hour;

        if (!KmmSettings.Instance.SanitySystem)
        {
            lock (_gate) SyncLiveAndMetersLocked(world);
            return;
        }

        var pop = world.SystemOf<PopulationSystem>();
        lock (_gate)
        {
            var t = world.Characters;
            var liveKeys = new HashSet<ulong>();
            for (int i = 0; i < t.HighWater; i++)
            {
                if (t.Cold(i) is not { } c || !IsEligibleMind(c)) continue;
                ulong k = KeyOf(c, i);
                if (c.IsPlayer) liveKeys.Add(k);
                int chrome = CountCyberLimbs(c);
                float cap = CapForChrome(chrome);
                if (!c.IsPlayer && !State.Minds.ContainsKey(k)) continue;
                var rec = GetOrCreateLocked(k, cap);
                bool inBed = c.InWhat != null && c.InSomething == HeldState.Bed;

                if (rec.Resolve != 0)
                {
                    rec.ResolveHoursLeft -= inBed ? 3f : 1f;
                    if (rec.ResolveHoursLeft <= 0.1f)
                    {
                        rec.Resolve = 0;
                        rec.ResolveHoursLeft = 0f;
                        if (rec.Score < 35f) rec.Score = 35f;
                    }
                }

                if (c.IsPlayer)
                {
                    float d = 0f;
                    if (inBed)
                    {
                        d += 7f;
                        if (pop != null)
                        {
                            var pos = t.Previous[i].Position;
                            foreach (var pt in world.Buildings.Towns)
                            {
                                if (pt.Twin || !pop.Data.IsPlayerFaction(world, pt.Owner)) continue;
                                float dx = pt.Position.X - pos.X, dz = pt.Position.Z - pos.Z;
                                if (dx * dx + dz * dz <= pt.Radius * pt.Radius) { d += 5f; break; }
                            }
                        }
                    }
                    else
                    {
                        if (c.Medical is { } med && med.Hunger < 0.20f) d -= 5f;
                        if (SurvivalFeature.PlayerInHarshBiome) d -= 3f;
                        if (KmmSettings.Instance.HarshWeatherHazards && SurvivalFeature.TryGetWeatherHazard(t.IdOf(i), out var wh))
                        {
                            d -= wh.Kind switch
                            {
                                global::Meitou.Data.World.WeatherAffecting.Acid
                                or global::Meitou.Data.World.WeatherAffecting.Burning
                                or global::Meitou.Data.World.WeatherAffecting.Gas => 5f,
                                global::Meitou.Data.World.WeatherAffecting.DustStorm => 3f,
                                global::Meitou.Data.World.WeatherAffecting.Rain => 2f,
                                _ => 0f,
                            };
                        }
                        if (SurvivalFeature.FatigueOf(t.IdOf(i)) >= 75f) d -= 2f;
                        if (chrome >= 2) d -= 0.5f * (chrome - 1);
                        if (d == 0f)
                        {
                            bool inTown = pop != null && pop.Data.TownAt(t.Previous[i].Position) >= 0;
                            float target = Math.Min(cap, 70f);
                            if (rec.Score < target - 1f) d = inTown ? 1.5f : 0.5f;
                            else if (rec.Score > target + 1f) d = -0.5f;
                        }
                    }
                    rec.Score = Math.Clamp(rec.Score + d, 0f, cap);
                    if (rec.Score <= 20f && rec.Resolve == 0)
                        TriggerResolveCheckLocked(world, k, t.IdOf(i), c, rec, chrome, cap);
                }
                else
                {
                    float drift = inBed ? 4f : 0.5f;
                    if (rec.Score < 70f) rec.Score = Math.Min(cap, rec.Score + drift);
                    if (rec.Score >= 65f && rec.Resolve == 0)
                        State.Minds.Remove(k);
                }
            }

            if (State.Minds.Count > 512)
            {
                var drop = State.Minds
                    .Where(kv => !liveKeys.Contains(kv.Key) && kv.Value.Resolve == 0)
                    .OrderByDescending(kv => kv.Value.Score)
                    .Take(96)
                    .Select(kv => kv.Key)
                    .ToList();
                foreach (var key in drop) State.Minds.Remove(key);
            }
            SyncLiveAndMetersLocked(world);
        }

        int day = hour / 24;
        if (day != State.LastDay)
        {
            if (State.LastDay != int.MinValue)
                Kmm.Log("sanity", $"day {State.LastDay}: avg_player={SanityFeature.AveragePlayerSanity:0.0}% afflicted={SanityFeature.AfflictedCount} breaks={_breaksDay} virtues={_virtuesDay} tracked={State.Minds.Count}");
            _breaksDay = _virtuesDay = 0;
            State.LastDay = day;
        }
    }

    void ClearEffects(World world, CharacterId cid)
    {
        SanityFeature.IronWillEffect?.Remove(world, cid);
        SanityFeature.BrokenEffect?.Remove(world, cid);
        SanityFeature.ChromeFrenzyEffect?.Remove(world, cid);
        SanityFeature.DreadEffect?.Remove(world, cid);
    }

    void SyncLiveAndMetersLocked(World world)
    {
        var meter = SanityFeature.SanityMeter;
        bool on = KmmSettings.Instance.SanitySystem;
        bool showMeter = KmmSettings.Instance.ShowMedicalMeters && on;
        var map = new Dictionary<CharacterId, SanityFeature.SanityView>();
        var tags = new Dictionary<CharacterId, KmmNameTags.CharacterTag>();
        float sumP = 0f;
        int cntP = 0, aff = 0;
        var t = world.Characters;
        for (int i = 0; i < t.HighWater; i++)
        {
            if (t.Cold(i) is not { } c || !IsEligibleMind(c)) continue;
            var cid = t.IdOf(i);
            ulong k = KeyOf(c, i);
            int chrome = CountCyberLimbs(c);
            bool hasRec = State.Minds.TryGetValue(k, out var rec);
            if (!c.IsPlayer && !hasRec) continue;

            float score = on && hasRec ? rec!.Score : Math.Min(CapForChrome(chrome), DefaultSanity);
            int resolve = on && hasRec ? rec!.Resolve : 0;
            if (on && resolve is >= 1 and <= 3) aff++;
            map[cid] = new SanityFeature.SanityView(score, resolve, chrome);
            if (c.IsPlayer) { sumP += score; cntP++; }

            if (!on)
            {
                ClearEffects(world, cid);
                if (c.IsPlayer && meter != null) meter.Clear(c);
                continue;
            }

            // Status effects (Iron Will / Afflictions)
            var rs = (ResolveState)resolve;
            if (rs == ResolveState.IronWill)
            {
                SanityFeature.IronWillEffect?.Apply(world, cid, 90f);
                SanityFeature.BrokenEffect?.Remove(world, cid);
                SanityFeature.ChromeFrenzyEffect?.Remove(world, cid);
                SanityFeature.DreadEffect?.Remove(world, cid);
            }
            else if (rs == ResolveState.Broken)
            {
                SanityFeature.BrokenEffect?.Apply(world, cid, 90f);
                SanityFeature.IronWillEffect?.Remove(world, cid);
                SanityFeature.ChromeFrenzyEffect?.Remove(world, cid);
                SanityFeature.DreadEffect?.Remove(world, cid);
            }
            else if (rs == ResolveState.ChromeFrenzy)
            {
                SanityFeature.ChromeFrenzyEffect?.Apply(world, cid, 90f);
                SanityFeature.IronWillEffect?.Remove(world, cid);
                SanityFeature.BrokenEffect?.Remove(world, cid);
                SanityFeature.DreadEffect?.Remove(world, cid);
            }
            else if (rs == ResolveState.WastelandDread)
            {
                SanityFeature.DreadEffect?.Apply(world, cid, 90f);
                SanityFeature.IronWillEffect?.Remove(world, cid);
                SanityFeature.BrokenEffect?.Remove(world, cid);
                SanityFeature.ChromeFrenzyEffect?.Remove(world, cid);
            }
            else
            {
                ClearEffects(world, cid);
            }

            // 3D overhead tags for afflicted/virtuous minds (players AND NPCs)
            if (rs != ResolveState.Steady)
            {
                var (sub, col) = rs switch
                {
                    ResolveState.Broken => ("[SHATTERED]", ColShattered),
                    ResolveState.ChromeFrenzy => ("[CHROME FRENZY]", ColChrome),
                    ResolveState.WastelandDread => ("[DREAD]", ColDread),
                    _ => ("[IRON WILL]", ColIron),
                };
                tags[cid] = new KmmNameTags.CharacterTag(false, null, sub, col);
            }

            // Medical panel gauge (players only, slot 4/4)
            if (c.IsPlayer && meter != null)
            {
                if (!showMeter || (score > 45f && score < 85f && rs == ResolveState.Steady))
                {
                    meter.Clear(c);
                }
                else
                {
                    bool virtue = rs == ResolveState.IronWill || score >= 85f;
                    bool bad = rs is ResolveState.Broken or ResolveState.ChromeFrenzy or ResolveState.WastelandDread || score <= 25f;
                    meter.Set(c, new MeterReading(Math.Clamp(score / 100f, 0f, 1f), $"{score:0}%")
                    {
                        Green = virtue ? 1f : 0f,
                        Red = bad ? 1f : 0f,
                        Yellow = !virtue && !bad ? 1f : 0f,
                        Tooltip = rs != ResolveState.Steady
                            ? $"{SanityFeature.ResolveLabel(resolve)} ({rec!.ResolveHoursLeft:0}h) — rest in a safe bed to recover."
                            : chrome >= 2
                                ? $"Chrome Strain ({chrome} limbs, cap {CapForChrome(chrome):0}%). Rest in safety to steady your mind."
                                : "Sanity — severe shock triggers a Resolve Check (25% Iron Will / 75% Affliction).",
                    });
                    if (!_firstMeter) { _firstMeter = true; Kmm.Log("sanity", $"first ModMeter(Sanity) update ok: {score:0}%"); }
                }
            }
        }
        SanityFeature.Publish(map, cntP > 0 ? sumP / cntP : DefaultSanity, aff);
        KmmNameTags.PublishSanity(tags);
    }

    public void Hash(ref StateHasher h)
    {
        lock (_gate)
        {
            h.Add(State.Minds.Count);
            foreach (var kv in State.Minds.OrderBy(x => x.Key))
            {
                h.Add(kv.Key);
                h.Add(kv.Value.Score);
                h.Add(kv.Value.Resolve);
                h.Add(kv.Value.ResolveHoursLeft);
            }
        }
    }
}
