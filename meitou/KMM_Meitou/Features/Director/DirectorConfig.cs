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
}
