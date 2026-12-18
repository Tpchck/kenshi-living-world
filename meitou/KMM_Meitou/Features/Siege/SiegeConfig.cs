namespace Kmm.Meitou.Features.Siege;

/// <summary>config/siege.json: tunables only (docs/modules/meitou/siege.md).</summary>
public sealed class SiegeConfig
{
    /// <summary>Attackers at the walls must be at least this many times the defenders for the town to fall.</summary>
    public double Ratio = 1.3;
    /// <summary>Game hours at the walls (campaign phase 1) before the verdict, unless the campaign ends first.</summary>
    public double SiegeHours = 8;
    /// <summary>Fewest attackers at the walls for a fall.</summary>
    public int MinAttackers = 6;
    /// <summary>Defenders counted at least (a town never loaded has no resident platoons off screen).</summary>
    public int DefenderFloor = 4;
    /// <summary>A campaign platoon counts as at the walls within town radius + this.</summary>
    public float ReachMargin = 800f;
    public int MaxActive = 4;
    /// <summary>A campaign that has not arrived after this many days is called off.</summary>
    public double MarchDays = 8;
    public double CooldownDays = 30;
    /// <summary>A requested campaign that has not started after this many hours is forgotten.</summary>
    public double RequestWaitHours = 72;
    /// <summary>A fallen town whose zone is active is tried again hourly this long.</summary>
    public double TakeRetryHours = 24;
    public float GateDamageFall = 1.0f, GateDamageFail = 0.4f;
    public int MaxGates = 2;
    public bool KeepResidents = false;
}

/// <summary>Saved with the game (KmmStateSystem).</summary>
public sealed class SiegeState
{
    public int Seq;
    public List<SiegeRec> Active = new();
    /// <summary>Town key to the game hour of its last verdict (cooldown).</summary>
    public Dictionary<string, double> Last = new();
}

public sealed class SiegeRec
{
    public int Id;
    public string Attacker = "";
    public string TownKey = "";
    public string Campaign = "";
    public double Since;
    public double Arrived = -1;
    /// <summary>Last hourly count at the walls.</summary>
    public int Att, Def;
    public bool Gate;
    /// <summary>The verdict is a fall and the town is waiting for its zone to unload.</summary>
    public bool Taking;
    public double TakingSince;
    public string Variant = "";
}
