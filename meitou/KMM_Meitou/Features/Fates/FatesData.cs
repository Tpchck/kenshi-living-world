using System.Text.Json.Serialization;

namespace Kmm.Meitou.Fates;

/// <summary>config/fates.json: tunables only.</summary>
public sealed class FatesConfig
{
    public bool Enabled { get; set; } = true;
    public bool WorldStates { get; set; } = true;
    public bool Aftermath { get; set; } = true;
    public double SpawnDelayHours { get; set; } = 2;
    public int MaxSpawnsPerFall { get; set; } = 3;
    public float MinRadius { get; set; } = 300;
    public float MaxRadius { get; set; } = 1500;
    public long Money { get; set; } = 400;
    public int MaxMembers { get; set; }
    public double NeutralFood { get; set; } = 0.5;
    public double NeutralMoney { get; set; } = 0.5;
    public double TownlessFood { get; set; } = 0.3;
}

/// <summary>KMM_Conductor/gang_fates.json (stream gang_fates; ADR 0014/0015): who leads each faction and its reserved world states.</summary>
public sealed class GangFile
{
    [JsonPropertyName("enabled")] public bool Enabled { get; set; }
    [JsonPropertyName("gangs")] public Dictionary<string, Gang> Gangs { get; set; } = new();
    [JsonPropertyName("params")] public FateParams Params { get; set; } = new();
}

public sealed class Leader
{
    [JsonPropertyName("name")] public string Name { get; set; } = "";
    [JsonPropertyName("sid")] public string Sid { get; set; } = "";
    [JsonPropertyName("down")] public string Down { get; set; } = "";
    [JsonPropertyName("free")] public string Free { get; set; } = "";
}

public sealed class Heir
{
    [JsonPropertyName("name")] public string Name { get; set; } = "";
    [JsonPropertyName("down")] public string Down { get; set; } = "";
}

public sealed class Gang
{
    [JsonPropertyName("level")] public string Level { get; set; } = "gang";
    [JsonPropertyName("kind")] public string Kind { get; set; } = "";
    [JsonPropertyName("name")] public string Name { get; set; } = "";
    [JsonPropertyName("chief")] public string Chief { get; set; } = "";
    [JsonPropertyName("down")] public string Down { get; set; } = "";
    [JsonPropertyName("free")] public string Free { get; set; } = "";
    [JsonPropertyName("dead")] public string Dead { get; set; } = "";
    [JsonPropertyName("host")] public string Host { get; set; } = "";
    [JsonPropertyName("heirs")] public List<Heir> Heirs { get; set; } = new();
    [JsonPropertyName("leaders")] public List<Leader> Leaders { get; set; } = new();
    [JsonPropertyName("splinter_of")] public List<string> SplinterOf { get; set; } = new();
    [JsonPropertyName("slaughter_ok")] public bool SlaughterOk { get; set; }
    [JsonPropertyName("starving_ok")] public bool StarvingOk { get; set; }
    [JsonPropertyName("splinter_ok")] public bool SplinterOk { get; set; }
    [JsonPropertyName("thin_ok")] public bool ThinOk { get; set; }
    [JsonPropertyName("swell_ok")] public bool SwellOk { get; set; }
    // reserved world states (records of KMM_Fix); "" when the faction has none
    [JsonPropertyName("led")] public string Led { get; set; } = "";
    [JsonPropertyName("gone")] public string Gone { get; set; } = "";
    [JsonPropertyName("starving")] public string Starving { get; set; } = "";
    [JsonPropertyName("slaughtered")] public string Slaughtered { get; set; } = "";
    [JsonPropertyName("splinter")] public string Splinter { get; set; } = "";
    [JsonPropertyName("joined")] public string Joined { get; set; } = "";
    [JsonPropertyName("second")] public string Second { get; set; } = "";
    [JsonPropertyName("broken")] public string Broken { get; set; } = "";
    [JsonPropertyName("thin")] public string Thin { get; set; } = "";
    [JsonPropertyName("swell")] public string Swell { get; set; } = "";

    public string StateSid(string key) => key switch
    {
        "led" => Led, "gone" => Gone, "starving" => Starving, "slaughtered" => Slaughtered, "splinter" => Splinter,
        "joined" => Joined, "second" => Second, "broken" => Broken, "thin" => Thin, "swell" => Swell, _ => "",
    };
    public static readonly string[] StateKeys = { "led", "gone", "starving", "slaughtered", "splinter", "joined", "second", "broken", "thin", "swell" };
}

public sealed class LevelParams
{
    [JsonPropertyName("base")] public Dictionary<string, Dictionary<string, double>> Base { get; set; } = new();
    [JsonPropertyName("first_days")] public double[] FirstDays { get; set; } = { 3, 10 };
    [JsonPropertyName("roll_days")] public double[] RollDays { get; set; } = { 10, 30 };
}

public sealed class FateParams
{
    [JsonPropertyName("base")] public Dictionary<string, Dictionary<string, double>> Base { get; set; } = new();
    [JsonPropertyName("kinds")] public Dictionary<string, Dictionary<string, double>> Kinds { get; set; } = new();
    [JsonPropertyName("first_days")] public double[] FirstDays { get; set; } = { 3, 10 };
    [JsonPropertyName("roll_days")] public double[] RollDays { get; set; } = { 7, 20 };
    [JsonPropertyName("enemy_full")] public double EnemyFull { get; set; } = 6;
    [JsonPropertyName("state")] public LevelParams State { get; set; } = new();
    [JsonPropertyName("horde")] public LevelParams Horde { get; set; } = new() { FirstDays = new double[] { 2, 6 }, RollDays = new double[] { 14, 30 } };
}

/// <summary>One faction's fate record (saved).</summary>
public sealed class Rec
{
    public string St { get; set; } = "";
    public double Since { get; set; }
    public double Next { get; set; }
    public int Heir { get; set; }
    public int Regent { get; set; }
    public int Towns0 { get; set; } = -1;
}

/// <summary>An aftermath spawn waiting for its world state to reach the population's next refresh (saved).</summary>
public sealed class Pend
{
    public string Fid { get; set; } = "";
    public string Key { get; set; } = "";   // starving | splinter | slaughtered | joined | led
    public int Heir { get; set; }
    public double Due { get; set; }
}

public sealed class FState
{
    public Dictionary<string, Rec> G { get; set; } = new();
    public Dictionary<string, int> Used { get; set; } = new();
    public Dictionary<string, float[]> Where { get; set; } = new();   // x, z of the last fall of a faction's head
    /// <summary>Factions whose head sat in a cage before the game began (Yabuta in the Tengu's vault): their gang lives without him, no news and no fate.</summary>
    public List<string> Before { get; set; } = new();
    public List<string> Fallen { get; set; } = new();                 // faction ids whose boss_down was published
    public List<Pend> Pending { get; set; } = new();
    public Dictionary<string, int> Rolls { get; set; } = new();
}
