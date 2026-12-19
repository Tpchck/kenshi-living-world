# Chronicle (`kmm.chronicle`)

Hooks: `MeitouUi.AddUtilityPill`, `MeitouUi.AddPanel`, `IWorldReady`, `IStateHashed`.

## Mechanics
- Adds a compact `CHRONICLE` utility pill above Meitou's native Command Dock (`UiMode.Meitou`, Vulkan GPU UI, no MyGUI XML).
- Toggles a draggable, Esc-closable `WORLD CHRONICLE` panel listing the last 40 living-world events from `KmmEvents` (wars, town captures, shortages, `Town Heat` crackdowns, bounties, faction standing, diplomatic shifts, boss deaths, and warband renown) with colour-coded severity and game-day stamps.
