namespace Kmm.Meitou.Features.Director;

/// <summary>config/director.json: tunables only (docs/modules/meitou/director.md).</summary>
public sealed class DirectorConfig
{
    public double FirstActionDay = 2.0, BaseDays = 4.0, JitterDays = 2.0;
    public double BuildupDays = 3.0, BuildupJitterDays = 1.0;
    public int Scouts = 2, ScoutMembers = 3;
    public long ScoutMoney = 0;
    public float RingMargin = 600f, RingWidth = 2000f;
    public int MinMembers = 8;
    public double MinRatio = 1.25, AssaultRatio = 2.0, TownWeight = 6.0, WealthDiv = 500.0, StrengthExp = 1.0;
    public double Range = 90000.0, DistScale = 20000.0;
    public float RelationDeltaTaken = -15f;
    public int MinTargetMen = 6;
    // the people on the roads: landed factions by strength, the best squads of the rich, the landless from the regions' spawn tables
    public bool Traffic = true;
    public int WorldCap = 75, FactionCap = 5, SeedPerHour = 6;
    public double CaravanShare = 0.3, RefillDays = 5.0, RefillJitterDays = 1.5;
    public long CaravanMoney = 500;
    public int RestHours = 5;
    public double EliteMinWealth = 1500, EliteRefillDays = 21;
    public int EliteTopTwo = 3;
    /// <summary>Faction to the squad template of its own elite; the others field one of their patrols.</summary>
    public Dictionary<string, string> EliteUnits = new();
    public int LandlessCap = 24, LandlessFactionCap = 3;
    /// <summary>Weight of a town the data lets the attacker hold (an `override town` of his), and the least weight left to one his campaign cannot storm.</summary>
    public double TakeableWeight = 5.0, HopelessWeight = 0.1;
    public double RatioKnee = 3.0, ForceFit = 0.6, RetryHours = 24.0;
    // Cross-system living-world synergy: hostile factions exploit starving/undersupplied towns and leaderless rivals
    public double ShortageTargetWeight = 1.8, ShortageWindowDays = 5.0;
    public double BossDownTargetWeight = 2.0, BossDownWindowDays = 10.0;
}

/// <summary>Saved with the game (KmmStateSystem): the next action day, the plans in build-up, the last seen owner of each town.</summary>
public sealed class DirectorState
{
    public double NextActionDay = -1;
    public int Seq;
    public List<DirectorPlan> Plans = new();
    public Dictionary<string, string> Owners = new();
    public Dictionary<string, int> RaidsWon = new();
    public Dictionary<string, int> RaidsLost = new();
    public Dictionary<string, string> LastCampaign = new();
    public Dictionary<string, string> Requested = new();
    public int TrafficSeq;
    public List<TrafficSquad> Squads = new();
    public List<TrafficLost> Lost = new();
    public Dictionary<string, int> Seeded = new();
    public Dictionary<int, double> ShortageUntil = new();
    public Dictionary<int, double> BossDownUntil = new();
}

/// <summary>A war in build-up: scouts stand near the target until DueDay, then the campaign is requested.</summary>
public sealed class DirectorPlan
{
    public int Id;
    public string Faction = "";
    public string TownKey = "";
    public string Campaign = "";
    public double DueDay;
    public string Tag = "";
    public int Tries;
    public double FirstDue;
}

/// <summary>A squad the director keeps in the world: its kind (pat, car, eli, wil), faction and home. The engine walks it.</summary>
public sealed class TrafficSquad
{
    public string Tag = "", Kind = "", Faction = "", Home = "";
    public int Missing, Rest;
    public int DestSite = -1;
    public string Cargo = "";
}

/// <summary>A lost squad: replaced after ReadyDay while its home stands.</summary>
public sealed class TrafficLost
{
    public string Kind = "", Faction = "", Home = "";
    public double ReadyDay;
}
