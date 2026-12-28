using Meitou.Data;
using Meitou.Data.Fcs;
using Meitou.Game.Ui;
using Meitou.Simulation.Items;

namespace Kmm.Meitou;

/// <summary>
/// Per-item armour durability (0..100%) persisted directly on each ItemInstance via Meitou item tags ("KMM_Dur").
/// Empty tag means 100% (Pristine), keeping vanilla/freshly crafted gear clean.
/// </summary>
internal static class ArmourDurability
{
    public const string TagKey = "KMM_Dur";

    static readonly UiItemTooltipLine[] CachedLines = BuildTooltipCache();

    static UiItemTooltipLine[] BuildTooltipCache()
    {
        var arr = new UiItemTooltipLine[101];
        for (int pct = 0; pct <= 100; pct++)
        {
            string tier = TierName(pct);
            int penPct = (int)MathF.Round((1f - DefenceMult(pct)) * 100f);
            string text = penPct > 0 ? $"{pct}% ({tier}, -{penPct}% def)" : $"{pct}% ({tier})";
            arr[pct] = new UiItemTooltipLine("Condition", text);
        }
        return arr;
    }

    public static bool IsArmourSection(string? section)
        => section is "head" or "armour" or "shirt" or "legs" or "boots" or "belt";

    public static bool IsArmourRecord(GameDatabase? db, string? recordId)
        => db != null && !string.IsNullOrEmpty(recordId) && db.Find(recordId)?.Type == FcsRecordType.Armour;

    public static bool IsEquippedArmour(ItemInstance item, GameDatabase? db)
        => IsArmourSection(item.Section) && IsArmourRecord(db, item.Record);

    public static int Get(ItemInstance? item)
    {
        if (item == null) return 100;
        string raw = item.TagOf(TagKey);
        if (string.IsNullOrEmpty(raw)) return 100;
        return int.TryParse(raw, out int v) ? Math.Clamp(v, 0, 100) : 100;
    }

    public static bool HasTag(ItemInstance? item)
        => item != null && !string.IsNullOrEmpty(item.TagOf(TagKey));

    public static bool HasTag(UiItemTooltipContext ctx)
        => !string.IsNullOrEmpty(ctx.TagOf(TagKey));

    public static int Get(UiItemTooltipContext ctx)
    {
        string raw = ctx.TagOf(TagKey);
        if (string.IsNullOrEmpty(raw)) return 100;
        return int.TryParse(raw, out int v) ? Math.Clamp(v, 0, 100) : 100;
    }

    /// <summary>Serial phases only — updates the item's persistent durability tag.</summary>
    public static void Set(ItemInstance item, int pct)
    {
        int clamped = Math.Clamp(pct, 0, 100);
        item.SetTag(TagKey, clamped >= 100 ? "" : clamped.ToString());
    }

    public static string TierName(int pct) => pct switch
    {
        >= 90 => "Pristine",
        >= 70 => "Scarred",
        >= 45 => "Battered",
        >= 20 => "Ruptured",
        _ => "Scrap",
    };

    public static float DefenceMult(int pct) => pct switch
    {
        >= 90 => 1.00f,
        >= 70 => 0.95f,
        >= 45 => 0.85f,
        >= 20 => 0.70f,
        _ => 0.55f,
    };

    public static float PriceMult(int pct) => pct switch
    {
        >= 90 => 1.00f,
        >= 70 => 0.85f,
        >= 45 => 0.65f,
        >= 20 => 0.45f,
        _ => 0.25f,
    };

    public static UiItemTooltipLine TooltipLine(int pct) => CachedLines[Math.Clamp(pct, 0, 100)];
}
