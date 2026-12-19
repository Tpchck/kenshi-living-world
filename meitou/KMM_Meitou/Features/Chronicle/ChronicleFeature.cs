using Meitou.Data.Ui;
using Meitou.Game.Ui;
using Meitou.Game.Ui.Kit;
using Meitou.Modding;
using Meitou.Simulation;
using Meitou.Simulation.Population;

namespace Kmm.Meitou.Features.Chronicle;

public sealed class ChronicleEntry
{
    public int Day { get; set; }
    public string Kind { get; set; } = "";
    public string Line { get; set; } = "";
}

public sealed class ChronicleState
{
    public List<ChronicleEntry> Entries { get; set; } = new();
    public int MaxEntries { get; set; } = 40;
}

/// <summary>
/// Native Vulkan HUD World Chronicle (v4.0): adds a compact CHRONICLE utility pill above the Command Dock that toggles a
/// draggable native panel displaying living-world events (wars, shortages, town heat, bounties, warband renown, town captures).
/// </summary>
sealed class ChronicleFeature : IKmmFeature
{
    public string Id => "chronicle";
    static readonly object SnapGate = new();
    static ChronicleEntry[] _snapshot = Array.Empty<ChronicleEntry>();

    internal static void PublishSnapshot(List<ChronicleEntry> entries)
    {
        var copy = entries.ToArray();
        lock (SnapGate) _snapshot = copy;
    }

    static ChronicleEntry[] ReadSnapshot()
    {
        lock (SnapGate) return _snapshot;
    }

    public void Register(ModContext c)
    {
        c.AddSystem("kmm.chronicle", ctx => new ChronicleSystem(ctx.Data), SystemAnchor.End);
        c.MeitouUi.AddUtilityPill("chronicle", 20, (hud, canvas, rect) =>
        {
            bool open = c.Interface.IsWindowOpen("chronicle");
            if (canvas.Button("btn_chronicle", rect, "CHRONICLE", selected: open, tooltip: "Open Living World Chronicle"))
            {
                if (open) c.Interface.CloseWindow("chronicle");
                else c.Interface.OpenWindow("chronicle");
            }
        });
        c.MeitouUi.AddPanel("chronicle", new MeitouPanelOptions("WORLD CHRONICLE", 460f, 360f, Draggable: true, Closable: true, HoldPause: false),
            (hud, canvas, rect) =>
            {
                var items = ReadSnapshot();
                float s = canvas.Scale;
                float pad = 10f * s;
                float x = rect.X + pad;
                float w = rect.Width - pad * 2f;
                float y = rect.Y + pad;

                canvas.KeyValue(new UiRect(x, y, w, 20f * s), "RECORDED EVENTS", items.Length.ToString(), canvas.Tokens.BrassLight, 12f * s);
                y += 24f * s;
                canvas.Rule(x, y, w, soft: true);
                y += 8f * s;

                float listH = Math.Max(40f * s, rect.Y + rect.Height - y - pad);
                float rowH = 22f * s;
                float contentH = Math.Max(listH, items.Length * rowH + 8f * s);
                float scroll = canvas.BeginScrollWell("chronicle_scroll", new UiRect(x, y, w, listH), contentH);

                if (items.Length == 0)
                {
                    canvas.Text("No major world events recorded yet.", x + 6f * s, y + 6f * s, 12f * s, canvas.Tokens.Paper);
                }
                else
                {
                    float ry = y + 4f * s - scroll;
                    for (int i = items.Length - 1; i >= 0; i--)
                    {
                        var e = items[i];
                        if (ry + rowH >= y && ry <= y + listH)
                        {
                            var col = e.Kind switch
                            {
                                "war_started" or "town_taken" or "heat" => canvas.Tokens.BadBright,
                                "bounty_paid" or "standing_trusted" or "warband_renown" => canvas.Tokens.Good,
                                "shortage" => canvas.Tokens.BrassLight,
                                _ => canvas.Tokens.Main,
                            };
                            canvas.Text($"[D{e.Day}] {e.Line}", x + 6f * s, ry, 11.5f * s, col);
                        }
                        ry += rowH;
                    }
                }
                canvas.EndScrollWell();
            });
    }
}

sealed class ChronicleSystem(PopulationData data) : KmmStateSystem<ChronicleState>, ITickSystem, IModSaveData, IWorldReady, IStateHashed
{
    long _cursor;

    string FName(World w, int f) => f < 0 || f >= data.Factions.Count ? "Unknown" : data.IsPlayerFaction(w, f) ? "The Nameless" : data.FactionRecord(f).Name;
    string TName(int s) => s >= 0 && s < data.Sites.Count ? (data.Sites[s].Record?.Name ?? "Unknown") : "the wastes";

    public void Ready(World world, bool fromSave)
    {
        ChronicleFeature.PublishSnapshot(State.Entries);
    }

    public void Inputs(World world, IReadOnlyList<SimCommand> commands)
    {
        bool dirty = false;
        int day = Math.Max(1, (int)Math.Floor(world.GameHours / 24.0) + 1);
        foreach (var e in KmmEvents.Read(world, ref _cursor))
        {
            string? line = e.Kind switch
            {
                "war_started" => $"War broke out: {FName(world, (int)e.A)} vs {FName(world, (int)e.B)}",
                "town_taken" => $"{TName((int)e.B)} fell to {FName(world, (int)e.A)}",
                "shortage" => $"{TName((int)e.B)} faces a {e.Text} shortage",
                "heat" => $"Watch crackdown in {TName((int)e.B)} (hot market)",
                "bounty_paid" => $"Bounty collected on {e.Text} ({e.Value:0} cats)",
                "standing_trusted" => $"Trusted Hunter standing earned with {FName(world, (int)e.A)}",
                "rel_hostile" => $"{FName(world, (int)e.A)} declared open hostility",
                "rel_allied" => $"Alliance forged with {FName(world, (int)e.A)}",
                "warband_renown" => $"Warband renown reached tier: {e.Text}",
                "boss_down" => $"Leader fallen: {e.Text} ({FName(world, (int)e.A)})",
                _ => null,
            };
            if (line == null) continue;
            State.Entries.Add(new ChronicleEntry { Day = day, Kind = e.Kind, Line = line });
            while (State.Entries.Count > Math.Max(10, State.MaxEntries)) State.Entries.RemoveAt(0);
            dirty = true;
        }
        if (dirty) ChronicleFeature.PublishSnapshot(State.Entries);
    }

    public void Hash(ref StateHasher h)
    {
        h.Add(State.Entries.Count);
        foreach (var e in State.Entries) { h.Add(e.Day); h.Add(Kmm.Hash(e.Kind)); h.Add(Kmm.Hash(e.Line)); }
    }
}
