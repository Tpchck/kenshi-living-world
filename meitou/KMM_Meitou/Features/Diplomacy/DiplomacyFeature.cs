using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Aggro;

namespace Kmm.Meitou.Features.Diplomacy;

/// <summary>Tunables (config/diplomacy.json).</summary>
public sealed class DiploConfig
{
    public double Accept = 0.55, Counter = 0.32, CounterLargeGap = 0.12, Jitter = 0.04, PesterPenalty = 0.12;
    public int RefuseCooldownDays = 10, PlayerPowerPerChar = 4, RichPlayerCats = 20000, HostileRel = -40, PactDays = 7, PauseDays = 7, CensusHours = 1;
    public List<string> CounterKinds = new() { "nonaggression", "trade", "alliance" };
}

/// <summary>Saved state: refusal memory per (faction, kind) and the day of the last payment and pact per faction.</summary>
public sealed class DiploState
{
    public Dictionary<string, int> Cool = new();
    public Dictionary<string, int> Asked = new();
    public Dictionary<int, int> PaidDay = new();
    public Dictionary<int, int> PactUntil = new();
}

/// <summary>
/// The player's treaties, tribute and payments through dialogue (pillar P1, final.md B6). Reads: a dialogue condition (mod codes) asked on
/// an envoy's twin reply line; the paying line's effect. Acts: the answer of the faction (the line that matches is said, and its vanilla
/// effects move relations and money); a payment or pact opens the
/// data's truce with that faction for its term and is told to the other features as a KmmEvent. Codes: docs/modules/meitou/diplomacy.md.
/// </summary>
public sealed class DiplomacyFeature : IKmmFeature
{
    public string Id => "diplomacy";

    public const int CondDecision = 1100;   // + kind * 4 + tier
    public const int CondOwnerHostile = 1190;
    public const int EffPay = 1200, EffPact = 1201, EffAccepted = 1210, EffRefused = 1211;
    public static readonly string[] Kinds = { "nonaggression", "trade", "alliance", "tribute" };
    public static readonly string[] Tiers = { "accept", "counter_s", "counter_l", "refuse" };
    internal sealed record PactRow(string Faction, int DaysLeft, string Kind);
    static volatile PactRow[] _pacts = Array.Empty<PactRow>();
    internal static PactRow[] ReadPacts() => _pacts;
    internal static void PublishPacts(List<PactRow> rows) => _pacts = rows.Count > 0 ? rows.ToArray() : Array.Empty<PactRow>();

    public void Register(ModContext c)
    {
        var cfg = Kmm.Config<DiploConfig>(Id);
        Truces.Register(c);
        c.AddSystem("kmm.diplomacy", _ => new DiploSystem(cfg), SystemAnchor.End);
        for (int k = 0; k < Kinds.Length; k++)
            for (int t = 0; t < Tiers.Length; t++)
            {
                int kind = k, tier = t;
                c.AddDialogueCondition(CondDecision + k * 4 + t, chk => chk.Matches(DiploSystem.Of(chk.World)?.Decide(chk.World, chk.Speaker, kind, out _) == Tiers[tier]));
            }
        c.AddDialogueCondition(CondOwnerHostile, chk => chk.Matches(DiploSystem.Of(chk.World)?.OwnerHostile(chk.World, chk.Speaker) ?? false));
        c.AddDialogueEffect(EffPay, a => DiploSystem.Of(a.World)?.Paid(a.World, a.Speaker, a.Effect.Value, false));
        c.AddDialogueEffect(EffPact, a => DiploSystem.Of(a.World)?.Paid(a.World, a.Speaker, a.Effect.Value, true));
        c.AddDialogueEffect(EffAccepted, a => DiploSystem.Of(a.World)?.Outcome(a.World, a.Speaker, a.Effect.Value, true));
        c.AddDialogueEffect(EffRefused, a => DiploSystem.Of(a.World)?.Outcome(a.World, a.Speaker, a.Effect.Value, false));
        Kmm.Log(Id, "registered: conditions 1100-1115 (kind*4+tier), 1190; effects 1200 1201 1210 1211");
    }
}
