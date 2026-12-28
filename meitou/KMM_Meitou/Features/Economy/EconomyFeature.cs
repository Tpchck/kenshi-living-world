using System.Collections.Concurrent;
using Kmm.Meitou.Features.Reputation;
using Meitou.Data;
using Meitou.Data.Fcs;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Ai;
using Meitou.Simulation.Bodies;
using Meitou.Simulation.Crime;
using Meitou.Simulation.Dialogue;
using Meitou.Simulation.Items;
using Meitou.Simulation.Population;
using Meitou.Simulation.Production;
using Meitou.Simulation.Trading;

namespace Kmm.Meitou.Features.Economy;

/// <summary>Tunables of the economy feature (config/economy.json); every field has the shipped default.</summary>
public sealed class EconomyConfig
{
    public Dictionary<string, double> NormUnits = new() { ["food"] = 120, ["weapons"] = 30, ["armour"] = 30, ["contraband"] = 40 };
    public double RefResidents = 20, RecoverPerDay = 0.12, LevelMin = 0, LevelMax = 1.5;
    public double PriceShortGain = 1.2, PriceMax = 2.0, PriceGlutGain = 0.7, PriceMin = 0.45;
    public double ShortageBelow = 0.35;
    public double FoodBaseMin = 0.6, FoodBaseMax = 1.3, FoodMakersFull = 10, DefaultBase = 1.0;
    public double CampaignFoodDrain = 0.15, SackDrain = 0.8, TributeDrain = 0.3;
    public double HeatDecayPerDay = 0.35, HeatStolenPenalty = 0.55, HeatSellPenalty = 0.25;
    public double UsedGearSellMult = 0.55;
}

/// <summary>A town's store levels (1 = the town's norm) for food, weapons, armour, contraband/meds, plus black-market crime heat (0..1).</summary>
public sealed class TownStore
{
    public float[] L = new float[4];
    public bool[] Short = new bool[4];
    public float Heat;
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
    internal static StatusEffect? MarkedByWatchEffect;
    internal sealed record MarketIntelRow(string Town, string Detail, bool IsHot, float X = 0f, float Z = 0f, bool HasMapAlert = false);
    static volatile MarketIntelRow[] _intel = Array.Empty<MarketIntelRow>();
    internal static volatile bool HasAnyHotTown;
    internal static MarketIntelRow[] ReadIntel() => _intel;
    internal static void PublishIntel(List<MarketIntelRow> rows)
    {
        var arr = rows.ToArray();
        _intel = arr;
        HasAnyHotTown = arr.Any(r => r.IsHot);
    }

    public void Register(ModContext c)
    {
        MarkedByWatchEffect = c.AddStatusEffect(new StatusEffect("kmm.marked_by_watch", "Marked by the Watch")
        {
            Description = "This town is under a watch crackdown. Merchants slash buyback prices for stolen and scavenged goods.",
            Tone = StatusEffectTone.Bad,
            Tags = ["derived"],
        });
        c.AddSystem("kmm.economy", _ => new EconomySystem(Kmm.Config<EconomyConfig>("economy")), SystemAnchor.End);
    }
}

sealed class EconomySystem : KmmStateSystem<EconomyState>, ITickSystem, IModSaveData, ITradeObserver, ITradePriceFilter, IStockFillFilter, ICrimeObserver, IGoodsTakenObserver, IJobScoreFilter, IWorldReady, IStateHashed
{
    const int Food = 0, Weapons = 1, Armour = 2, Contraband = 3, Cats = 4;
    static readonly string[] CatName = { "food", "weapons", "armour", "contraband" };
    static readonly string[] ContrabandWords = { "hashish", "grog", "sake", "rum", "first aid", "medkit", "splint", "repair kit", "bloodrum" };
    static readonly string[] OutlawFenceWords = { "shinobi", "swamp", "hound", "blackshifter", "grayflayer", "smuggl", "thie" };

    readonly EconomyConfig _c;
    readonly object _gate = new();
    readonly ConcurrentDictionary<string, int> _cat = new(StringComparer.Ordinal);
    readonly ConcurrentDictionary<string, byte> _jobCat = new(StringComparer.Ordinal); // 1=food, 2=arms, 3=both
    GameDatabase? _db;
    float[]? _baseFood;
    Dictionary<string, float>? _foodByName;
    volatile HashSet<int>? _outlawFences;
    int _sites;
    long _cursor;
    readonly int[] _first = new int[6];

    // daily counters (Interlocked: prices are asked on any thread)
    long _trades, _units, _asks, _marked, _heatHits, _stockTrimmed;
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
            var fences = new HashSet<int>();
            for (int f = 0; f < pop.Data.Factions.Count; f++)
            {
                string fname = pop.Data.FactionRecord(f).Name ?? "";
                foreach (var w in OutlawFenceWords)
                    if (fname.Contains(w, StringComparison.OrdinalIgnoreCase)) { fences.Add(f); break; }
            }
            _outlawFences = fences;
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
            s.L[Food] = b; s.L[Weapons] = (float)_c.DefaultBase; s.L[Armour] = (float)_c.DefaultBase; s.L[Contraband] = (float)_c.DefaultBase;
            State.Towns[site] = s;
        }
        else if (s.L.Length < Cats)
        {
            var nl = new float[Cats]; Array.Copy(s.L, nl, s.L.Length);
            for (int i = s.L.Length; i < Cats; i++) nl[i] = (float)_c.DefaultBase;
            s.L = nl;
            var ns = new bool[Cats]; Array.Copy(s.Short, ns, Math.Min(s.Short.Length, Cats));
            s.Short = ns;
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
                    FcsRecordType.Item => ClassifyItem(rec),
                    _ => -1,
                };
        }
        catch { r = -1; }
        _cat[record] = r;
        return r;
    }

    static int ClassifyItem(GameRecord rec)
    {
        if (ItemInfo.From(rec).IsFood) return Food;
        var nm = rec.Name;
        if (!string.IsNullOrEmpty(nm))
            foreach (var w in ContrabandWords)
                if (nm.Contains(w, StringComparison.OrdinalIgnoreCase)) return Contraband;
        return -1;
    }

    int TownOfSquad(World world, int squadId) => squadId >= 0 && world.Squads.Find(squadId) is { Town: >= 0 } s ? s.Town : -1;

    double NormOf(World world, int site, int cat)
    {
        double residents = world.SystemOf<PopulationSystem>()?.PoolsOf(site)?.Residents.Desired ?? _c.RefResidents;
        double baseNorm = _c.NormUnits.TryGetValue(CatName[cat], out var nv) ? nv : 40;
        return baseNorm * Math.Max(0.5, residents / _c.RefResidents);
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
        if (!sale.Buyback && sale.Price >= 10000 && sale.Kind is TradeSaleKind.WindowBuy or TradeSaleKind.WindowSell)
        {
            string itemName = _db?.Find(sale.Record)?.Name ?? sale.Record;
            KmmEvents.Publish(world, "big_trade", sale.Kind == TradeSaleKind.WindowSell ? 1 : 0, site, sale.Price, itemName);
        }
    }

    // ---------- ICrimeObserver (black-market town heat) ----------
    public void CrimeNoted(World world, in CrimeEvent crime)
    {
        if (crime.Kind != CrimeEventKind.Witnessed && crime.Kind != CrimeEventKind.Booked) return;
        if (crime.Culprit.IsNone || !world.Characters.IsAlive(crime.Culprit)) return;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null) return;
        var cold = world.Characters.Cold(crime.Culprit.Slot);
        if (cold == null || (!cold.IsPlayer && !pop.Data.IsPlayerFaction(world, cold.Faction))) return;
        int site = pop.Data.TownAt(world.Characters.Previous[crime.Culprit.Slot].Position);
        if (site < 0 && !crime.Witness.IsNone && world.Characters.IsAlive(crime.Witness))
            site = TownOfSquad(world, world.Characters.Cold(crime.Witness.Slot)?.SquadId ?? -1);
        if (site < 0) return;
        float add = crime.Code switch
        {
            CrimeCode.Smuggling or CrimeCode.Fencing or CrimeCode.Theft or CrimeCode.Burglary => 0.45f,
            CrimeCode.Murder or CrimeCode.Treason or CrimeCode.Terrorism or CrimeCode.Terrorism2 or CrimeCode.Kidnapping => 0.60f,
            CrimeCode.Assault or CrimeCode.UniformTheft or CrimeCode.EscapingPrison => 0.30f,
            CrimeCode.Trespassing or CrimeCode.CropTheft => 0.15f,
            _ => 0f,
        };
        if (add <= 0f) return;
        float prev, now;
        lock (_gate)
        {
            var s = Store(site);
            prev = s.Heat;
            s.Heat = Math.Min(1f, s.Heat + add);
            now = s.Heat;
            if (now >= 0.45f) PublishIntelLocked(pop.Data.Sites);
        }
        Interlocked.Increment(ref _heatHits);
        string nm = Name(pop.Data.Sites, site);
        var code = crime.Code;
        First(2, "ICrimeObserver", () => $"town {site} {nm} {code} heat={now:0.00}");
        Kmm.Log("economy", $"acted heat town {site} {nm} {code} +{add:0.00} now {now:0.00}");
        if (prev < 0.45f && now >= 0.45f)
            KmmEvents.Publish(world, "heat", 0, site, now, nm);
    }

    // ---------- IGoodsTakenObserver: unseen town thefts gently raise merchant caution ----------
    public void GoodsTaken(World world, in GoodsTaken take)
    {
        if (take.Caught || take.Units <= 0 || take.OwnerFaction < 0 || take.Taker.IsNone) return;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null || pop.Data.IsPlayerFaction(world, take.OwnerFaction)) return;
        if (!world.Characters.TryResolveNext(take.Taker, out int slot)) return;
        int site = pop.Data.TownAt(world.Characters.Previous[slot].Position);
        if (site < 0) return;
        float prev, now;
        lock (_gate)
        {
            var s = Store(site);
            prev = s.Heat;
            // Unseen theft adds a small fraction of caught crime heat, capped below full lockdown unless repeated
            s.Heat = Math.Min(0.65f, s.Heat + 0.08f);
            now = s.Heat;
            if (now >= 0.45f) PublishIntelLocked(pop.Data.Sites);
        }
        string nm = Name(pop.Data.Sites, site);
        int units = take.Units;
        First(3, "IGoodsTakenObserver", () => $"town {site} {nm} unseen theft x{units} heat={now:0.00}");
        if (prev < 0.45f && now >= 0.45f)
            KmmEvents.Publish(world, "heat", 0, site, now, nm);
    }

    // ---------- ITradePriceFilter (pure read) ----------
    public long Price(World world, in TradeDeal deal, long price)
    {
        if (price <= 0) return price;
        int site = TownOfSquad(world, deal.ShopSquad);
        if (site < 0) return price;
        int cat = CatOf(deal.Record);
        float level = 1f, heat = 0f;
        bool hasCat = false;
        lock (_gate)
        {
            if (!State.Towns.TryGetValue(site, out var s)) return price;
            heat = s.Heat;
            if (cat >= 0 && cat < s.L.Length) { level = s.L[cat]; hasCat = true; }
        }
        double m = 1;
        if (hasCat)
        {
            if (level < 1) m = Math.Min(_c.PriceMax, 1 + (1 - level) * _c.PriceShortGain);
            else if (level > 1) m = Math.Max(_c.PriceMin, 1 - (level - 1) * _c.PriceGlutGain);
        }
        // Battlefield/second-hand weapons and armour sell for scrap value; freshly crafted gear keeps wholesale value.
        // Looted tagged armour stacks scrap discount with per-item durability multiplier so pristine loot still respects UsedGearSellMult.
        bool crafted = !string.IsNullOrEmpty(deal.Item?.Crafter) || deal.Item?.TagOf("KMM_Meitou") == "forged";
        if (KmmSettings.Instance.ItemArmourDurability && cat == Armour && ArmourDurability.HasTag(deal.Item))
        {
            int cond = ArmourDurability.Get(deal.Item);
            double durMult = ArmourDurability.PriceMult(cond);
            if (deal.Sell && !crafted && _c.UsedGearSellMult > 0 && _c.UsedGearSellMult < 1.0)
                m *= Math.Clamp(_c.UsedGearSellMult * durMult, 0.15, 1.0);
            else if (cond < 100)
                m *= durMult;
        }
        else if (deal.Sell && !crafted && (cat == Weapons || cat == Armour) && _c.UsedGearSellMult > 0 && _c.UsedGearSellMult < 1.0)
        {
            m *= _c.UsedGearSellMult;
        }
        int shopFac = world.Squads.Find(deal.ShopSquad)?.Faction ?? -1;
        bool outlawFence = false;
        if (shopFac >= 0)
        {
            if (_outlawFences is { } fences) outlawFence = fences.Contains(shopFac);
            var rep = world.SystemOf<ReputationSystem>();
            if (rep != null)
            {
                if (!deal.Sell && rep.IsTrustedHunter(shopFac)) m *= 0.90;
                else if (rep.IsNotoriousOutlaw(shopFac) && !outlawFence) m *= deal.Sell ? 0.50 : 1.35;
            }
        }
        // Underworld risk premium (no same-merchant buy/sell exploit: buy surcharge 1.35x always exceeds sell bonus 1.25x)
        if (cat == Contraband && outlawFence && (heat >= 0.65f || (hasCat && level < _c.ShortageBelow)))
        {
            m *= deal.Sell ? 1.25 : 1.35;
        }
        else if (deal.Sell && heat > 0.001f)
        {
            bool hotGoods = (deal.Item is { StolenFrom: >= 0 }) || cat == Contraband;
            double pen = hotGoods ? _c.HeatStolenPenalty : _c.HeatSellPenalty;
            m *= Math.Max(0.25, 1.0 - heat * pen);
        }
        Interlocked.Increment(ref _asks);
        if (!double.IsFinite(m) || m <= 0.0) return price;
        if (Math.Abs(m - 1.0) < 1e-6) return price;
        m = Math.Clamp(m, 0.05, 5.0);
        Interlocked.Increment(ref _marked);
        First(1, "ITradePriceFilter", () => $"town {site} {(hasCat ? CatName[cat] : "item")} level {level:0.00} heat {heat:0.00} x{m:0.00}");
        double scaled = Math.Round(price * m);
        if (!double.IsFinite(scaled)) return price;
        return Math.Max(1, (long)Math.Min(scaled, (double)long.MaxValue));
    }

    // ---------- IStockFillFilter (v0.49+, serial): real shortage shelves trim shop restocks ----------
    public void Filter(World world, in StockFill fill, List<ItemInstance> units)
    {
        if (fill.Home || fill.Town < 0 || units.Count == 0) return;
        float[]? levels = null;
        bool[]? shorts = null;
        lock (_gate)
        {
            if (!State.Towns.TryGetValue(fill.Town, out var st)) return;
            bool anyLow = false;
            for (int c = 0; c < st.L.Length; c++)
                if ((c < st.Short.Length && st.Short[c]) || st.L[c] < 0.65f) { anyLow = true; break; }
            if (!anyLow) return;
            levels = (float[])st.L.Clone();
            shorts = (bool[])st.Short.Clone();
        }
        int removed = 0;
        for (int i = units.Count - 1; i >= 0 && units.Count > 1; i--)
        {
            int cat = CatOf(units[i].Record);
            if (cat < 0 || cat >= levels.Length) continue;
            bool low = (cat < shorts.Length && shorts[cat]) || levels[cat] < 0.65f;
            if (!low) continue;
            float keepFrac = Math.Clamp(levels[cat], 0.25f, 0.85f);
            if (Kmm.Roll(world, (ulong)(fill.Town * 31 + cat * 7 + 17), (ulong)(fill.Tick + i)) > keepFrac)
            {
                units.RemoveAt(i);
                removed++;
            }
        }
        if (removed > 0)
        {
            int town = fill.Town;
            Interlocked.Add(ref _stockTrimmed, removed);
            First(5, "IStockFillFilter", () => $"town {town} trimmed {removed} shortage stock unit(s)");
        }
    }

    // ---------- IJobScoreFilter (v5.0, parallel pure read): towns mobilize farmers in famine & smiths in arms shortage ----------
    public float Score(World world, in JobScoreAsk ask)
    {
        if (ask.Score <= 0f || ask.Kind != JobCandidateKind.Workplace || string.IsNullOrEmpty(ask.Record)) return ask.Score;
        var t = world.Characters;
        if (!t.TryResolveNext(ask.Character, out int s) || t.Cold(s) is not { } c || c.IsPlayer || c.SquadId < 0) return ask.Score;
        if (world.Squads.Find(c.SquadId) is not { Town: >= 0 } sq) return ask.Score;
        bool foodShort = false, armsShort = false;
        lock (_gate)
        {
            if (!State.Towns.TryGetValue(sq.Town, out var st)) return ask.Score;
            foodShort = st.Short.Length > Food && st.Short[Food];
            armsShort = (st.Short.Length > Weapons && st.Short[Weapons]) || (st.Short.Length > Armour && st.Short[Armour]);
        }
        if (!foodShort && !armsShort) return ask.Score;
        string rec = ask.Record;
        byte jc = JobCatOf(rec);
        if (foodShort && (jc & 1) != 0)
        {
            float next = ask.Score * 1.35f;
            if (!float.IsFinite(next)) return ask.Score;
            First(4, "IJobScoreFilter", () => $"town {sq.Town} famine boosted {_db?.Find(rec)?.Name ?? rec} x1.35");
            return next;
        }
        if (armsShort && (jc & 2) != 0)
        {
            float next = ask.Score * 1.35f;
            if (!float.IsFinite(next)) return ask.Score;
            First(4, "IJobScoreFilter", () => $"town {sq.Town} arms shortage boosted {_db?.Find(rec)?.Name ?? rec} x1.35");
            return next;
        }
        return ask.Score;
    }

    byte JobCatOf(string record)
    {
        if (_jobCat.TryGetValue(record, out byte cached)) return cached;
        var db = _db;
        if (db == null) return 0;
        var nm = db.Find(record)?.Name ?? "";
        byte jc = 0;
        if (nm.Contains("Farm", StringComparison.OrdinalIgnoreCase) || nm.Contains("Cook", StringComparison.OrdinalIgnoreCase) || nm.Contains("Grain", StringComparison.OrdinalIgnoreCase) || nm.Contains("Bread", StringComparison.OrdinalIgnoreCase))
            jc |= 1;
        if (nm.Contains("Weapon", StringComparison.OrdinalIgnoreCase) || nm.Contains("Armour", StringComparison.OrdinalIgnoreCase) || nm.Contains("Smith", StringComparison.OrdinalIgnoreCase) || nm.Contains("Plate", StringComparison.OrdinalIgnoreCase))
            jc |= 2;
        _jobCat[record] = jc;
        return jc;
    }

    // ---------- IWorldReady, hash ----------
    public void Ready(World world, bool fromSave)
    {
        _cursor = 0;
        EnsureIndex(world);
        lock (_gate) PublishIntelLocked(world.SystemOf<PopulationSystem>()?.Data.Sites);
        Kmm.Log("economy", $"ready fromSave={fromSave} towns stored={State.Towns.Count}");
    }

    public void Hash(ref StateHasher h)
    {
        lock (_gate)
        {
            h.Add(State.LastDay);
            h.Add(State.Towns.Count);
            foreach (var kv in State.Towns.OrderBy(k => k.Key))
            {
                h.Add(kv.Key);
                foreach (var l in kv.Value.L) h.Add(l);
                foreach (var sh in kv.Value.Short) h.Add(sh ? 1 : 0);
                h.Add(kv.Value.Heat);
            }
        }
    }

    // ---------- daily pass ----------
    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        if (commands.Count > 0) HandleWatchBribes(world, commands);
        int day = (int)Math.Floor(world.GameHours / 24.0);
        lock (_gate) { if (day == State.LastDay) return; State.LastDay = day; }
        EnsureIndex(world);
        ReadEvents(world);
        Recover(world);
        UpdateWatchStatus(world);
        Kmm.Log("economy", $"day {day}: trades={Interlocked.Exchange(ref _trades, 0)} units={Interlocked.Exchange(ref _units, 0)} " +
            $"price_asks={Interlocked.Exchange(ref _asks, 0)} price_marked={Interlocked.Exchange(ref _marked, 0)} " +
            $"heat_hits={Interlocked.Exchange(ref _heatHits, 0)} stock_trimmed={Interlocked.Exchange(ref _stockTrimmed, 0)} " +
            $"towns={State.Towns.Count} shortages={Interlocked.Exchange(ref _shortages, 0)}");
    }

    static int CatIdxOfName(string? text) => text?.ToLowerInvariant() switch
    {
        "weapons" => Weapons,
        "armour" => Armour,
        "contraband" => Contraband,
        _ => Food,
    };

    void ReadEvents(World world)
    {
        foreach (var e in KmmEvents.Read(world, ref _cursor))
        {
            if (e.Kind == "caravan_arrived" && e.B >= 0 && e.B < _sites)
            {
                var pop = world.SystemOf<PopulationSystem>();
                int cat = CatIdxOfName(e.Text);
                float after;
                lock (_gate)
                {
                    var s = Store((int)e.B);
                    s.L[cat] = (float)Math.Clamp(s.L[cat] + 0.25f, _c.LevelMin, _c.LevelMax);
                    if (cat < s.Short.Length && s.L[cat] >= _c.ShortageBelow) s.Short[cat] = false;
                    after = s.L[cat];
                    PublishIntelLocked(pop?.Data.Sites);
                }
                Kmm.Log("economy", $"acted caravan_relief town {e.B} {Name(pop?.Data.Sites, (int)e.B)} {CatName[cat]} +0.25 now {after:0.00}");
                continue;
            }
            if (e.Kind == "caravan_lost" && e.B >= 0 && e.B < _sites)
            {
                var pop = world.SystemOf<PopulationSystem>();
                int cat = CatIdxOfName(e.Text);
                float after;
                lock (_gate)
                {
                    var s = Store((int)e.B);
                    s.L[cat] = (float)Math.Clamp(s.L[cat] - 0.18f, _c.LevelMin, _c.LevelMax);
                    after = s.L[cat];
                }
                Kmm.Log("economy", $"acted caravan_loss_drain town {e.B} {Name(pop?.Data.Sites, (int)e.B)} {CatName[cat]} -0.18 now {after:0.00}");
                continue;
            }
            if (e.Kind == "bounty_paid" && e.B >= 0 && e.B < _sites)
            {
                float after;
                lock (_gate)
                {
                    var s = Store((int)e.B);
                    if (s.Heat <= 0f) continue;
                    s.Heat = Math.Max(0f, s.Heat - 0.35f);
                    after = s.Heat;
                }
                Kmm.Log("economy", $"acted heat_relief town {e.B} {Name(world.SystemOf<PopulationSystem>()?.Data.Sites, (int)e.B)} via bounty now {after:0.00}");
                continue;
            }
            if (e.Kind == "dark_surgery" && e.B >= 0 && e.B < _sites)
            {
                var pop = world.SystemOf<PopulationSystem>();
                lock (_gate)
                {
                    var s = Store((int)e.B);
                    s.Heat = Math.Min(1f, s.Heat + 0.12f);
                    PublishIntelLocked(pop?.Data.Sites);
                }
                Kmm.Log("economy", $"acted dark_surgery heat town {e.B} +0.12");
                continue;
            }
            if (e.Kind == "watch_bribed" && e.B >= 0 && e.B < _sites)
            {
                if (e.Value >= 1000) continue; // dialogue bribe or amnesty already cooled town heat immediately
                var pop = world.SystemOf<PopulationSystem>();
                string ownerSid = pop != null ? (pop.Data.FactionId(pop.Data.FactionOfSite((int)e.B)) ?? "") : "";
                // Faction identity: United Cities watch is notoriously corruptible (-0.50); Holy Nation zealots resist bribery (-0.15)
                float cool = ownerSid switch
                {
                    "defaultEmpireFactionSID" => 0.50f,
                    "1083-gamedata.base" => 0.15f,
                    _ => 0.35f,
                };
                float after;
                lock (_gate)
                {
                    var s = Store((int)e.B);
                    s.Heat = Math.Max(0f, s.Heat - cool);
                    after = s.Heat;
                    PublishIntelLocked(pop?.Data.Sites);
                }
                Kmm.Log("economy", $"acted heat_relief town {e.B} {Name(pop?.Data.Sites, (int)e.B)} via bribe (-{cool:0.00}) now {after:0.00}");
                continue;
            }
            if (e.Kind == "war_started")
            {
                var pop = world.SystemOf<PopulationSystem>();
                if (pop != null)
                {
                    int drained = 0;
                    lock (_gate)
                    {
                        for (int i = 0; i < pop.Data.Sites.Count; i++)
                        {
                            int owner = pop.Data.FactionOfSite(i);
                            if (owner != e.A && owner != e.B) continue;
                            var s = Store(i);
                            s.L[Weapons] = (float)Math.Max(_c.LevelMin, s.L[Weapons] - 0.20);
                            s.L[Armour] = (float)Math.Max(_c.LevelMin, s.L[Armour] - 0.20);
                            drained++;
                        }
                    }
                    if (drained > 0) Kmm.Log("economy", $"acted war_mobilization factions {e.A}/{e.B} arms_drain -0.20 across {drained} towns");
                }
                continue;
            }
            // B is the town of each: a march on it keeps the food out, a gang paid in goods takes of everything, a plundered town is left with little
            if (e.B < 0 || e.B >= _sites) continue;
            double drain = e.Kind switch
            {
                "campaign" => _c.CampaignFoodDrain,
                "tribute" when e.Text == "goods" => _c.TributeDrain,
                "siege_end" when e.Text == "sacked" => _c.SackDrain,
                "siege_end" => _c.CampaignFoodDrain,
                "town_override" => 0.25,
                _ => 0,
            };
            if (drain <= 0) continue;
            string now;
            lock (_gate)
            {
                var s = Store((int)e.B);
                if (e.Kind == "campaign" || (e.Kind == "siege_end" && e.Text != "sacked"))
                {
                    s.L[Food] = (float)Math.Max(_c.LevelMin, s.L[Food] - drain);
                    s.L[Contraband] = (float)Math.Max(_c.LevelMin, s.L[Contraband] - drain);
                }
                else
                {
                    int ln = Math.Min(Cats, s.L.Length);
                    for (int c = 0; c < ln; c++) s.L[c] = (float)Math.Max(_c.LevelMin, s.L[c] - drain);
                }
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
                int n = Math.Min(Cats, s.L.Length);
                for (int c = 0; c < n; c++)
                {
                    s.L[c] = (float)Math.Clamp(s.L[c] + (BaseOf(kv.Key, c) - s.L[c]) * (float)_c.RecoverPerDay, _c.LevelMin, _c.LevelMax);
                    bool low = s.L[c] < _c.ShortageBelow;
                    if (low && !s.Short[c])
                    {
                        Interlocked.Increment(ref _shortages);
                        KmmEvents.Publish(world, "shortage", 0, kv.Key, s.L[c], CatName[c]);
                        Kmm.Log("economy", $"acted shortage town {kv.Key} {Name(sites, kv.Key)} {CatName[c]} level {s.L[c]:0.00}");
                    }
                    s.Short[c] = low;
                }
                if (s.Heat > 0f) s.Heat = Math.Max(0f, s.Heat - (float)_c.HeatDecayPerDay);
            }
            PublishIntelLocked(sites);
        }
    }

    void PublishIntelLocked(IReadOnlyList<TownSite>? sites)
    {
        var intel = new List<EconomyFeature.MarketIntelRow>();
        var listed = new HashSet<int>();
        foreach (var kv in State.Towns)
        {
            var st = kv.Value;
            string tname = Name(sites, kv.Key);
            float tx = 0f, tz = 0f;
            bool validPos = false;
            if (sites != null && kv.Key >= 0 && kv.Key < sites.Count)
            {
                var pos = sites[kv.Key].Position;
                if (float.IsFinite(pos.X) && float.IsFinite(pos.Z))
                {
                    tx = pos.X;
                    tz = pos.Z;
                    validPos = true;
                }
            }
            if (st.Heat >= 0.45f)
            {
                intel.Add(new(tname, $"WATCH LOCKDOWN ({st.Heat * 100f:0}% heat)", true, tx, tz, validPos));
                listed.Add(kv.Key);
            }
            else if (st.Heat >= 0.20f)
            {
                intel.Add(new(tname, $"WATCH ALERT ({st.Heat * 100f:0}% heat)", true));
                listed.Add(kv.Key);
            }
            int sn = Math.Min(Cats, Math.Min(st.Short.Length, st.L.Length));
            for (int c = 0; c < sn; c++)
                if (st.Short[c])
                {
                    intel.Add(new(tname, $"SHORTAGE: {CatName[c]} ({st.L[c] * 100f:0}% stock)", false, tx, tz, validPos));
                    listed.Add(kv.Key);
                }
        }
        if (sites != null && _baseFood != null && intel.Count < 10)
        {
            var leads = new List<(float Base, string Name)>();
            for (int i = 0; i < sites.Count && i < _baseFood.Length; i++)
            {
                if (listed.Contains(i)) continue;
                float bf = _baseFood[i];
                if (bf <= 0.72f)
                {
                    string nm = sites[i].Record?.Name ?? "";
                    if (!string.IsNullOrEmpty(nm) && !nm.Contains("Uninhabited", StringComparison.OrdinalIgnoreCase) && !nm.Contains("Ruins", StringComparison.OrdinalIgnoreCase))
                        leads.Add((bf, nm));
                }
            }
            leads.Sort((a, b) => a.Base.CompareTo(b.Base));
            int added = 0;
            foreach (var l in leads)
            {
                if (intel.Count >= 12 || added >= 8) break;
                int bonusPct = (int)Math.Round((1.0f - l.Base) * _c.PriceShortGain * 100.0);
                if (bonusPct < 15) continue;
                intel.Add(new(l.Name, $"FOOD DEMAND (+{bonusPct}% est. markup)", false));
                added++;
            }
        }
        EconomyFeature.PublishIntel(intel);
    }

    void UpdateWatchStatus(World world)
    {
        if (EconomyFeature.MarkedByWatchEffect is not { } eff) return;
        var pop = world.SystemOf<PopulationSystem>();
        if (pop == null) return;
        var t = world.Characters;
        foreach (var sq in world.Squads.All)
        {
            if (sq.Dead || !pop.Data.IsPlayerFaction(world, sq.Faction)) continue;
            foreach (var m in sq.Members)
            {
                if (!t.TryResolveNext(m, out int slot)) continue;
                int site = pop.Data.TownAt(t.Previous[slot].Position);
                bool hot = false;
                if (site >= 0) lock (_gate) hot = State.Towns.TryGetValue(site, out var st) && st.Heat >= 0.45f;
                if (hot) eff.Apply(world, m, 26.0);
                else eff.Remove(world, m);
            }
        }
    }

    void HandleWatchBribes(World world, IReadOnlyList<SimCommand> commands)
    {
        PopulationSystem? pop = null;
        DialogueSystem? dlg = null;
        for (int i = 0; i < commands.Count; i++)
        {
            if (commands[i] is AskTradeTipCommand tip)
            {
                EnsureIndex(world);
                pop ??= world.SystemOf<PopulationSystem>();
                dlg ??= world.SystemOf<DialogueSystem>();
                if (dlg == null || !world.Characters.IsAlive(tip.Npc)) continue;
                var intel = EconomyFeature.ReadIntel();
                EconomyFeature.MarketIntelRow? best = null;
                for (int k = 0; k < intel.Length; k++)
                    if (!intel[k].IsHot) { best = intel[k]; break; }
                string line;
                if (best != null)
                {
                    string br = "";
                    if (pop != null && world.Characters.TryResolveNext(tip.Npc, out int tipNs))
                    {
                        float tx = best.X, tz = best.Z;
                        bool hp = best.HasMapAlert;
                        if (!hp)
                        {
                            for (int si = 0; si < pop.Data.Sites.Count; si++)
                                if (string.Equals(pop.Data.Sites[si].Record?.Name, best.Town, StringComparison.OrdinalIgnoreCase))
                                { tx = pop.Data.Sites[si].Position.X; tz = pop.Data.Sites[si].Position.Z; hp = true; break; }
                        }
                        if (hp)
                        {
                            var np = world.Characters.Previous[tipNs].Position;
                            float dx = tx - np.X, dz = tz - np.Z;
                            double ang = Math.Atan2(dx, -dz) * (180.0 / Math.PI);
                            if (ang < 0) ang += 360.0;
                            string dir = ang switch
                            {
                                < 22.5 or >= 337.5 => "north",
                                < 67.5 => "northeast",
                                < 112.5 => "east",
                                < 157.5 => "southeast",
                                < 202.5 => "south",
                                < 247.5 => "southwest",
                                < 292.5 => "west",
                                _ => "northwest",
                            };
                            br = $" ({dir})";
                        }
                    }
                    line = $"Caravans swear {best.Town}{br} is paying premium: {best.Detail}.";
                }
                else
                {
                    line = "Markets look steady across the region — no standout shortages right now.";
                }
                dlg.Say(world, tip.Npc, line, new SpeechOptions { OnlyWhenFree = false, Logged = true });
                continue;
            }
            if (commands[i] is not CoolWatchHeatCommand cmd) continue;
            EnsureIndex(world);
            pop ??= world.SystemOf<PopulationSystem>();
            dlg ??= world.SystemOf<DialogueSystem>();
            if (pop == null) continue;
            int site = -1;
            var t = world.Characters;
            if (t.TryResolveNext(cmd.Player, out int ps))
                site = pop.Data.TownAt(t.Previous[ps].Position);
            if (site < 0 && t.TryResolveNext(cmd.Npc, out int ns))
                site = pop.Data.TownAt(t.Previous[ns].Position);

            bool hasHeat = false;
            if (site >= 0) lock (_gate) hasHeat = State.Towns.TryGetValue(site, out var st) && st.Heat >= 0.15f;
            if (!hasHeat)
            {
                dlg?.Say(world, cmd.Npc, "The Watch isn't hunting you here — keep your cats.", new SpeechOptions { OnlyWhenFree = false, Logged = true });
                continue;
            }
            int ownerFac = site >= 0 ? pop.Data.FactionOfSite(site) : -1;
            var rep = world.SystemOf<ReputationSystem>();
            bool isTrusted = rep != null && ownerFac >= 0 && rep.IsTrustedHunter(ownerFac);
            bool isOutlaw = !isTrusted && rep != null && ownerFac >= 0 && rep.IsNotoriousOutlaw(ownerFac);
            long bribeCost = isTrusted ? 1000 : isOutlaw ? 2500 : 1500;
            float coolAmount = isTrusted ? 0.65f : isOutlaw ? 0.40f : 0.55f;
            string costText = bribeCost.ToString("N0", System.Globalization.CultureInfo.InvariantCulture);
            if (world.Player.Money < bribeCost)
            {
                string refuse = isTrusted
                    ? $"For a trusted hunter I can do it cheap — {costText} cats. Come back with the coin."
                    : isOutlaw
                        ? $"You're marked an outlaw here — fixing the ledger takes {costText} cats. Bring the full purse."
                        : $"{costText} cats, drifter. Come back when your purse isn't empty.";
                dlg?.Say(world, cmd.Npc, refuse, new SpeechOptions { OnlyWhenFree = false, Logged = true });
                continue;
            }
            world.Player.Money -= bribeCost;
            float after;
            lock (_gate)
            {
                var st = Store(site);
                st.Heat = Math.Max(0f, st.Heat - coolAmount);
                after = st.Heat;
                PublishIntelLocked(pop.Data.Sites);
            }
            if (after < 0.35f) UpdateWatchStatus(world);
            KmmEvents.Publish(world, "watch_bribed", ownerFac, site, bribeCost, t.NameOf(cmd.Npc));
            string accept = isTrusted
                ? $"Your name carries weight with the Watch. {costText} cats and the ledger's mostly clean — keep walking tall."
                : isOutlaw
                    ? $"Took {costText} cats to buy a few quiet guards for an outlaw like you. Don't push your luck."
                    : $"{costText} cats received — consider the Watch's ledger smudged. Keep your head down.";
            dlg?.Say(world, cmd.Npc, accept, new SpeechOptions { OnlyWhenFree = false, Logged = true });
            string standing = isTrusted ? "trusted" : isOutlaw ? "outlaw" : "neutral";
            Kmm.Log("economy", $"acted watch_bribed_dialogue town {site} {Name(pop.Data.Sites, site)} standing={standing} cost={bribeCost} cool={coolAmount:0.00} heat->{after:0.00}");
        }
    }

    static string Name(IReadOnlyList<TownSite>? sites, int i) => sites != null && i >= 0 && i < sites.Count ? sites[i].Record.Name : "?";
}
