using Meitou.Simulation.Factions;

namespace Kmm.Meitou;

/// <summary>
/// The cats a town has in the world: its traders' purses and its people's. A town nobody has loaded has none yet. Shared by the racket
/// (protection) and the sieges (plunder): what is taken goes into the taker's own purse, no cats are made.
/// </summary>
internal sealed class TownPurses
{
    readonly List<Squad> _shops;
    readonly List<Platoon> _folk;
    public long Total { get; }
    public int Count => _shops.Count + _folk.Count;

    TownPurses(List<Squad> shops, List<Platoon> folk)
    {
        _shops = shops; _folk = folk;
        Total = shops.Sum(s => (long)s.Money) + folk.Sum(p => (long)p.Money);
    }

    public static TownPurses Of(World world, int site, int owner) => new(
        world.Squads.All.Where(s => s.Shop != null && s.Town == site && s.Money > 0 && world.Players.Of(s.Faction) == null).ToList(),
        world.Platoons.All.Where(p => p.Origin == site && p.Faction == owner && p.State != PlatoonState.Loaded && p.Money > 0 && !p.Dead).ToList());

    /// <summary>Takes about <paramref name="take"/> cats, from each purse by its share, into the platoon's purse; the sum really moved.</summary>
    public long MoveTo(World world, Platoon taker, long take)
    {
        if (Total <= 0 || take <= 0) return 0;
        long capped = Math.Min(take, Total);
        long moved = 0;
        foreach (var s in _shops)
        {
            if (s.Money <= 0) continue;
            long part = (long)(((Int128)capped * s.Money) / Total);
            part = Math.Clamp(part, 0L, s.Money);
            s.Money -= part;
            moved += part;
        }
        foreach (var p in _folk)
        {
            if (p.Money <= 0) continue;
            long part = (long)(((Int128)capped * p.Money) / Total);
            part = Math.Clamp(part, 0L, p.Money);
            p.Money -= part;
            moved += part;
        }
        if (taker.State == PlatoonState.Loaded && world.Squads.Find(taker.SquadId) is { } squad) squad.Money += moved; else taker.Money += moved;
        return moved;
    }
}
