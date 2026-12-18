using System.Collections.Concurrent;
using Meitou.Data;
using Meitou.Data.Fcs;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Items;
using Meitou.Simulation.Population;
using Meitou.Simulation.Production;
using Meitou.Simulation.Trading;

namespace Kmm.Meitou.Features.Economy;

/// <summary>Tunables of the economy feature (config/economy.json); every field has the shipped default.</summary>
public sealed class EconomyConfig
{
    public Dictionary<string, double> NormUnits = new() { ["food"] = 120, ["weapons"] = 30, ["armour"] = 30 };
    public double RefResidents = 20, RecoverPerDay = 0.12, LevelMin = 0, LevelMax = 1.5;
    public double PriceShortGain = 1.2, PriceMax = 2.0, PriceGlutGain = 0.4, PriceMin = 0.7;
    public double ShortageBelow = 0.35, StarveBelow = 0.25, RecoverAbove = 0.40;
    public int StarveDays = 2;
    public double FoodBaseMin = 0.6, FoodBaseMax = 1.3, FoodMakersFull = 10, DefaultBase = 1.0;
    public double CampaignFoodDrain = 0.15;
    public double TraderRefillPerDay = 0.25, TraderWealthMin = 0.1, TraderWealthMax = 1.2;
    public long TraderBaseMax = 25000;
    public double UnfedShare = 0.5, UnfedLevel = -10;
}

/// <summary>A town's store levels (1 = the town's norm) for food, weapons, armour, as a decision input read from real trade.</summary>
public sealed class TownStore
{
    public float[] L = new float[3];
    public int Starve;
    public bool Starving;
    public bool[] Short = new bool[3];
}

public sealed class EconomyState
{
    public int LastDay = int.MinValue;
    public Dictionary<int, TownStore> Towns = new();
    public Dictionary<int, long> TraderBase = new();
}

/// <summary>
/// Economy (docs/modules/meitou/economy.md, pillar P1): a town's store level moves with real deals (ITradeObserver), prices follow it
/// (ITradePriceFilter), a starving town holds non-food production (IProductionHold), town traders' cash refills by the town's level
/// (Squad.Money) and residents of a starving town lose the free food floor (CharacterCold.FedTo). Publishes KmmEvents "shortage".
/// </summary>
sealed class EconomyFeature : IKmmFeature
{
    public string Id => "economy";
    public void Register(ModContext c) => c.AddSystem("kmm.economy", _ => new EconomySystem(Kmm.Config<EconomyConfig>("economy")), SystemAnchor.End);
}

sealed class EconomySystem : KmmStateSystem<EconomyState>, ITickSystem, IModSaveData, ITradeObserver, ITradePriceFilter, IProductionHold, IWorldReady, IStateHashed
{
    const int Food = 0, Weapons = 1, Armour = 2, Cats = 3;
    static readonly string[] CatName = { "food", "weapons", "armour" };
    const string Prefix = "townwork:";

    readonly EconomyConfig _c;
    readonly object _gate = new();
    readonly ConcurrentDictionary<string, int> _cat = new(StringComparer.Ordinal);
    readonly HashSet<CharacterId> _unfed = new();
    GameDatabase? _db;
    volatile Dictionary<string, int> _keyTown = new();
    volatile HashSet<int> _starving = new();
    float[]? _baseFood;
    Dictionary<string, float>? _foodByName;
    int _sites;
    long _cursor;
    bool _refeed;
    readonly int[] _first = new int[6];

    // daily counters (Interlocked: the hold is asked on any thread)
    long _trades, _units, _asks, _marked, _holdAsks, _held;
    int _shortages, _refills, _unfedSet, _unfedCleared;
    long _cash;

    public EconomySystem(EconomyConfig c) { _c = c; }

    void First(int i, string call, Func<string> detail)
    {
        if (Interlocked.Exchange(ref _first[i], 1) == 0) Kmm.Log("economy", $"first {call} ok: {detail()}");
    }

    // ---------- index (towns by name, building key -> town) ----------
    void EnsureIndex(World world, bool rebuildKeys)
    {
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null) return;
        var sites = pop.Data.Sites;
        _db = pop.Data.Db;
        if (_baseFood == null || _sites != sites.Count)
        {
            _sites = sites.Count;
            _foodByName ??= LoadFoodMakers();
            _baseFood = new float[sites.Count];
            for (int i = 0; i < sites.Count; i++)
            {
                double b = _c.DefaultBase;
                if (_foodByName.TryGetValue(sites[i].Record.Name.ToLowerInvariant(), out var n))
                    b = _c.FoodBaseMin + (_c.FoodBaseMax - _c.FoodBaseMin) * Math.Min(1.0, n / _c.FoodMakersFull);
                _baseFood[i] = (float)b;
            }
        }
        if (!rebuildKeys) return;
        var map = new Dictionary<string, int>(StringComparer.Ordinal);
        for (int s = 0; s < sites.Count; s++)
            foreach (var b in sites[s].Buildings) map[b.Key] = s;
        _keyTown = map;
    }

    /// <summary>town name (lower case) -> number of buildings making food, from the build's table when the stream wrote it.</summary>
    Dictionary<string, float> LoadFoodMakers()
    {
        var res = new Dictionary<string, float>();
        try
        {
            var p = Kmm.DataFile("town_production.json");
            if (p == null) { Kmm.Log("economy", "data/town_production.json absent: every town starts at defaultBase"); return res; }
            var d = Kmm.ReadJson<ProductionFile>(p);
            if (d?.Towns != null)
                foreach (var t in d.Towns.Values)
                    if (t.Makes != null && t.Makes.TryGetValue("food", out var n) && !string.IsNullOrEmpty(t.Name)) res[t.Name.ToLowerInvariant()] = n;
            Kmm.Log("economy", $"data town_production.json: {res.Count} towns with food makers");
        }
        catch (Exception e) { Kmm.Log("economy", "data town_production.json unreadable: " + e.Message); }
        return res;
    }

    sealed class ProductionFile { public Dictionary<string, ProdTown>? Towns { get; set; } }
    sealed class ProdTown { public string Name { get; set; } = ""; public Dictionary<string, float>? Makes { get; set; } }

    TownStore Store(int site)
    {
        if (!State.Towns.TryGetValue(site, out var s))
        {
            s = new TownStore();
            float b = _baseFood != null && site >= 0 && site < _baseFood.Length ? _baseFood[site] : (float)_c.DefaultBase;
            s.L[Food] = b; s.L[Weapons] = (float)_c.DefaultBase; s.L[Armour] = (float)_c.DefaultBase;
            State.Towns[site] = s;
        }
        return s;
    }

    float BaseOf(int site, int cat) => cat == Food && _baseFood != null && site >= 0 && site < _baseFood.Length ? _baseFood[site] : (float)_c.DefaultBase;

    // ---------- item category ----------
    int CatOf(string record)
    {
        if (_cat.TryGetValue(record, out var c)) return c;
        int r = -1;
        var db = _db;
        if (db == null) return -1;           // not cached: asked again once the index is there
        try
        {
            if (db.Find(record) is { } rec)
                r = rec.Type switch
                {
                    FcsRecordType.Weapon => Weapons,
                    FcsRecordType.Armour => Armour,
                    FcsRecordType.Item => ItemInfo.From(rec).IsFood ? Food : -1,
                    _ => -1,
                };
        }
        catch { r = -1; }
        _cat[record] = r;
        return r;
    }

    int TownOfSquad(World world, int squadId) => squadId >= 0 && world.Squads.Find(squadId) is { Town: >= 0 } s ? s.Town : -1;

    double NormOf(World world, int site, int cat)
    {
        double residents = world.SystemOf<PopulationSystem>()?.PoolsOf(site)?.Residents.Desired ?? _c.RefResidents;
        return _c.NormUnits[CatName[cat]] * Math.Max(0.5, residents / _c.RefResidents);
    }

    // ---------- ITradeObserver ----------
    public void Traded(World world, in TradeSale sale)
    {
        int cat = CatOf(sale.Record);
        if (cat < 0 || sale.Units <= 0) return;
        int site = TownOfSquad(world, sale.Seller.Squad);
        if (site < 0) site = TownOfSquad(world, sale.Buyer.Squad);
        if (site < 0) return;
        // stock leaves the town when the customer buys (window buy, shopper), enters when the player sells to the trader; a buy-back undoes
        double sign = sale.Kind == TradeSaleKind.WindowSell ? 1 : -1;
        if (sale.Buyback) sign = -sign;
        double d = sign * sale.Units / NormOf(world, site, cat);
        lock (_gate)
        {
            var s = Store(site);
            s.L[cat] = (float)Math.Clamp(s.L[cat] + d, _c.LevelMin, _c.LevelMax);
        }
        Interlocked.Increment(ref _trades);
        Interlocked.Add(ref _units, sale.Units);
        string what = $"{sale.Kind} {sale.Record} x{sale.Units} town {site} cat {CatName[cat]}";
        First(0, "ITradeObserver", () => what);
    }

    // ---------- ITradePriceFilter (pure read) ----------
    public long Price(World world, in TradeDeal deal, long price)
    {
        if (price <= 0) return price;
        int cat = CatOf(deal.Record);
        if (cat < 0) return price;
        int site = TownOfSquad(world, deal.ShopSquad);
        if (site < 0) return price;
        float level;
        lock (_gate)
        {
            if (!State.Towns.TryGetValue(site, out var s)) return price;
            level = s.L[cat];
        }
        double m = 1;
        if (level < 1) m = Math.Min(_c.PriceMax, 1 + (1 - level) * _c.PriceShortGain);
        else if (level > 1) m = Math.Max(_c.PriceMin, 1 - (level - 1) * _c.PriceGlutGain);
        Interlocked.Increment(ref _asks);
        if (m == 1) return price;
        Interlocked.Increment(ref _marked);
        First(1, "ITradePriceFilter", () => $"town {site} {CatName[cat]} level {level:0.00} x{m:0.00}");
        return (long)Math.Round(price * m);
    }

    // ---------- IProductionHold ----------
    public bool Holds(World world, in ProductionHoldAsk ask)
    {
        var starving = _starving;
        if (starving.Count == 0) return false;
        Interlocked.Increment(ref _holdAsks);
        if (!ask.Site.StartsWith(Prefix, StringComparison.Ordinal)) return false;
        if (!_keyTown.TryGetValue(ask.Site.Substring(Prefix.Length), out var site) || !starving.Contains(site)) return false;
        if (CatOf(ask.Item) == Food) return false;       // a starving town still grows and bakes; the other work stops
        Interlocked.Increment(ref _held);
        string what = $"town {site} holds {ask.Item}";
        First(2, "IProductionHold", () => what);
        return true;
    }

    // ---------- IWorldReady, hash ----------
    public void Ready(World world, bool fromSave)
    {
        EnsureIndex(world, true);
        _refeed = true;                                  // FedTo is not saved: hunger is set again at once, no extra day for the stores
        _starving = new HashSet<int>(State.Towns.Where(t => t.Value.Starving).Select(t => t.Key));
        Kmm.Log("economy", $"ready fromSave={fromSave} towns stored={State.Towns.Count} starving={_starving.Count}");
    }

    public void Hash(ref StateHasher h)
    {
        lock (_gate)
            foreach (var kv in State.Towns.OrderBy(k => k.Key))
            {
                h.Add(kv.Key);
                foreach (var l in kv.Value.L) h.Add(l);
                h.Add(kv.Value.Starve); h.Add(kv.Value.Starving);
            }
    }

    // ---------- daily pass ----------
    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int day = (int)Math.Floor(world.GameHours / 24.0);
        if (_refeed) { _refeed = false; if (day == State.LastDay) Hunger(world, day); }
        lock (_gate) { if (day == State.LastDay) return; State.LastDay = day; }
        EnsureIndex(world, true);
        ReadEvents(world);
        Recover(world);
        TraderCash(world);
        Hunger(world, day);
        Kmm.Log("economy", $"day {day}: trades={Interlocked.Exchange(ref _trades, 0)} units={Interlocked.Exchange(ref _units, 0)} " +
            $"price_asks={Interlocked.Exchange(ref _asks, 0)} price_marked={Interlocked.Exchange(ref _marked, 0)} " +
            $"hold_asks={Interlocked.Exchange(ref _holdAsks, 0)} held={Interlocked.Exchange(ref _held, 0)} " +
            $"towns={State.Towns.Count} starving={_starving.Count} shortages={Interlocked.Exchange(ref _shortages, 0)} " +
            $"trader_refills={Interlocked.Exchange(ref _refills, 0)} cash_added={Interlocked.Exchange(ref _cash, 0)} " +
            $"unfed_set={Interlocked.Exchange(ref _unfedSet, 0)} unfed_cleared={Interlocked.Exchange(ref _unfedCleared, 0)}");
    }

    void ReadEvents(World world)
    {
        foreach (var e in KmmEvents.Read(world, ref _cursor))
        {
            // director's "campaign": A attacker faction, B target town (read here as a town site index); a target is under pressure: food leaves
            if (e.Kind != "campaign" || e.B < 0 || e.B >= _sites) continue;
            lock (_gate) { var s = Store((int)e.B); s.L[Food] = (float)Math.Max(_c.LevelMin, s.L[Food] - _c.CampaignFoodDrain); }
            Kmm.Log("economy", $"acted campaign_drain town {e.B} food -{_c.CampaignFoodDrain}");
        }
    }

    void Recover(World world)
    {
        var sites = world.SystemOf<PopulationSystem>()?.Data.Sites;
        var now = new HashSet<int>();
        lock (_gate)
        {
            foreach (var kv in State.Towns)
            {
                var s = kv.Value;
                for (int c = 0; c < Cats; c++)
                {
                    s.L[c] += (BaseOf(kv.Key, c) - s.L[c]) * (float)_c.RecoverPerDay;
                    bool low = s.L[c] < _c.ShortageBelow;
                    if (low && !s.Short[c])
                    {
                        Interlocked.Increment(ref _shortages);
                        KmmEvents.Publish(world, "shortage", 0, kv.Key, s.L[c], CatName[c]);
                        Kmm.Log("economy", $"acted shortage town {kv.Key} {Name(sites, kv.Key)} {CatName[c]} level {s.L[c]:0.00}");
                    }
                    s.Short[c] = low;
                }
                bool wasStarving = s.Starving;
                if (s.L[Food] < _c.StarveBelow) s.Starve++; else if (s.L[Food] > _c.RecoverAbove) s.Starve = 0;
                s.Starving = s.Starve >= _c.StarveDays || (wasStarving && s.L[Food] <= _c.RecoverAbove);
                if (s.Starving) now.Add(kv.Key);
                if (s.Starving != wasStarving)
                    Kmm.Log("economy", $"acted production_hold town {kv.Key} {Name(sites, kv.Key)} {(s.Starving ? "on: non-food work held" : "off")} food {s.L[Food]:0.00}");
            }
        }
        _starving = now;
    }

    static string Name(IReadOnlyList<TownSite>? sites, int i) => sites != null && i >= 0 && i < sites.Count ? sites[i].Record.Name : "?";

    void TraderCash(World world)
    {
        foreach (var sq in world.Squads.All)
        {
            if (sq.Shop == null || sq.Town < 0) continue;
            if (world.Players.Of(sq.Faction) != null) continue;          // a squad of the player's faction keeps its own purse
            double avg;
            lock (_gate)
            {
                if (!State.Towns.TryGetValue(sq.Town, out var s)) continue;
                avg = (s.L[Food] + s.L[Weapons] + s.L[Armour]) / 3.0;
                if (!State.TraderBase.TryGetValue(sq.Id, out var b0)) State.TraderBase[sq.Id] = b0 = Math.Max(sq.Money, 1);
            }
            long baseCash = State.TraderBase[sq.Id];
            if (baseCash > _c.TraderBaseMax) continue;                  // legendary tills are not touched
            double wealth = Math.Clamp(avg, _c.TraderWealthMin, _c.TraderWealthMax);
            long target = (long)(baseCash * wealth);
            if (sq.Money >= target) continue;
            long add = Math.Min(target - sq.Money, Math.Max(1, (long)(baseCash * _c.TraderRefillPerDay * wealth)));
            sq.Money += add;
            Interlocked.Increment(ref _refills); Interlocked.Add(ref _cash, add);
            First(3, "Squad.Money", () => $"squad {sq.Id} town {sq.Town} +{add} to {sq.Money}");
        }
    }

    void Hunger(World world, int day)
    {
        var want = new HashSet<CharacterId>();
        var perTown = new Dictionary<int, int>();
        var starving = _starving;
        if (starving.Count > 0)
            foreach (var sq in world.Squads.All)
            {
                if (!sq.TownOwn || sq.Shop != null || !starving.Contains(sq.Town) || world.Players.Of(sq.Faction) != null) continue;
                if (Kmm.Roll(world, (ulong)sq.Id, (ulong)day) >= _c.UnfedShare) continue;
                foreach (var id in sq.Members)
                {
                    if (!world.Characters.TryResolveNext(id, out int slot) || world.Characters.Cold(slot) is not { } cold) continue;
                    cold.FedTo = (float)_c.UnfedLevel;
                    want.Add(id);
                    perTown[sq.Town] = perTown.GetValueOrDefault(sq.Town) + 1;
                }
            }
        foreach (var id in _unfed.ToList())
        {
            if (want.Contains(id)) continue;
            if (world.Characters.TryResolveNext(id, out int slot) && world.Characters.Cold(slot) is { } cold && cold.FedTo == (float)_c.UnfedLevel)
            { cold.FedTo = null; _unfedCleared++; }
        }
        _unfed.Clear();
        foreach (var id in want) _unfed.Add(id);
        _unfedSet += want.Count;
        if (want.Count > 0) First(4, "CharacterCold.FedTo", () => $"{want.Count} members in {perTown.Count} towns");
        var sites = world.SystemOf<PopulationSystem>()?.Data.Sites;
        foreach (var kv in perTown) Kmm.Log("economy", $"acted fed_to town {kv.Key} {Name(sites, kv.Key)} members {kv.Value} level {_c.UnfedLevel}");
    }
}
