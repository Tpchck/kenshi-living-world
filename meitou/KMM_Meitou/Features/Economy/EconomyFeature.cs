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
    public double ShortageBelow = 0.35;
    public double FoodBaseMin = 0.6, FoodBaseMax = 1.3, FoodMakersFull = 10, DefaultBase = 1.0;
    public double CampaignFoodDrain = 0.15, SackDrain = 0.8, TributeDrain = 0.3;
}

/// <summary>A town's store levels (1 = the town's norm) for food, weapons, armour, as a decision input read from real trade.</summary>
public sealed class TownStore
{
    public float[] L = new float[3];
    public bool[] Short = new bool[3];
}

public sealed class EconomyState
{
    public int LastDay = int.MinValue;
    public Dictionary<int, TownStore> Towns = new();
}

/// <summary>
/// Economy (docs/modules/meitou/economy.md, pillar P1): a town's store level moves with real deals (ITradeObserver), prices follow it
/// (ITradePriceFilter); a campaign on the way drains its food. The engine owns tills and restock. Publishes KmmEvents "shortage".
/// </summary>
sealed class EconomyFeature : IKmmFeature
{
    public string Id => "economy";
    public void Register(ModContext c) => c.AddSystem("kmm.economy", _ => new EconomySystem(Kmm.Config<EconomyConfig>("economy")), SystemAnchor.End);
}

sealed class EconomySystem : KmmStateSystem<EconomyState>, ITickSystem, IModSaveData, ITradeObserver, ITradePriceFilter, IWorldReady, IStateHashed
{
    const int Food = 0, Weapons = 1, Armour = 2, Cats = 3;
    static readonly string[] CatName = { "food", "weapons", "armour" };

    readonly EconomyConfig _c;
    readonly object _gate = new();
    readonly ConcurrentDictionary<string, int> _cat = new(StringComparer.Ordinal);
    GameDatabase? _db;
    float[]? _baseFood;
    Dictionary<string, float>? _foodByName;
    int _sites;
    long _cursor;
    readonly int[] _first = new int[6];

    // daily counters (Interlocked: prices are asked on any thread)
    long _trades, _units, _asks, _marked;
    int _shortages;

    public EconomySystem(EconomyConfig c) { _c = c; }

    void First(int i, string call, Func<string> detail)
    {
        if (Interlocked.Exchange(ref _first[i], 1) == 0) Kmm.Log("economy", $"first {call} ok: {detail()}");
    }

    // ---------- index (towns by name) ----------
    void EnsureIndex(World world)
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

    // ---------- IWorldReady, hash ----------
    public void Ready(World world, bool fromSave)
    {
        EnsureIndex(world);
        Kmm.Log("economy", $"ready fromSave={fromSave} towns stored={State.Towns.Count}");
    }

    public void Hash(ref StateHasher h)
    {
        lock (_gate)
            foreach (var kv in State.Towns.OrderBy(k => k.Key))
            {
                h.Add(kv.Key);
                foreach (var l in kv.Value.L) h.Add(l);
            }
    }

    // ---------- daily pass ----------
    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        int day = (int)Math.Floor(world.GameHours / 24.0);
        lock (_gate) { if (day == State.LastDay) return; State.LastDay = day; }
        EnsureIndex(world);
        ReadEvents(world);
        Recover(world);
        Kmm.Log("economy", $"day {day}: trades={Interlocked.Exchange(ref _trades, 0)} units={Interlocked.Exchange(ref _units, 0)} " +
            $"price_asks={Interlocked.Exchange(ref _asks, 0)} price_marked={Interlocked.Exchange(ref _marked, 0)} " +
            $"towns={State.Towns.Count} shortages={Interlocked.Exchange(ref _shortages, 0)}");
    }

    void ReadEvents(World world)
    {
        foreach (var e in KmmEvents.Read(world, ref _cursor))
        {
            // B is the town of each: a march on it keeps the food out, a gang paid in goods takes of everything, a plundered town is left with little
            if (e.B < 0 || e.B >= _sites) continue;
            double drain = e.Kind switch
            {
                "campaign" => _c.CampaignFoodDrain,
                "tribute" when e.Text == "goods" => _c.TributeDrain,
                "siege_end" when e.Text == "sacked" => _c.SackDrain,
                _ => 0,
            };
            if (drain <= 0) continue;
            int cats = e.Kind == "campaign" ? 1 : Cats;   // Food is the first
            string now;
            lock (_gate)
            {
                var s = Store((int)e.B);
                for (int c = 0; c < cats; c++) s.L[c] = (float)Math.Max(_c.LevelMin, s.L[c] - drain);
                now = string.Join("/", s.L.Select(l => l.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture)));
            }
            Kmm.Log("economy", $"acted {e.Kind}_drain town {e.B} {Name(world.SystemOf<PopulationSystem>()?.Data.Sites, (int)e.B)} -{drain} now {now}");
        }
    }

    void Recover(World world)
    {
        var sites = world.SystemOf<PopulationSystem>()?.Data.Sites;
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
            }
        }
    }

    static string Name(IReadOnlyList<TownSite>? sites, int i) => sites != null && i >= 0 && i < sites.Count ? sites[i].Record.Name : "?";
}
