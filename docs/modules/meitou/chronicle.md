# Chronicle (`kmm.chronicle`)

Native Vulkan HUD living-world ledger and custom UI theme (`meitou/KMM_Meitou/ui-theme.json`, `Grimdark Ash & Brass`).

- Adds a compact `CHRONICLE` utility pill above the Command Dock (`MeitouUi.AddUtilityPill`) toggling a draggable native panel (`MeitouUi.AddPanel`).
- Displays a live `WORLD PULSE` (`WARS`, `COALITIONS`, `OUTPOSTS`), live `WARBAND` standing & power, and an `ALERT: HARSH BIOME EXPOSURE` warning when unsheltered in edge biomes.
- Six interactive filter tabs: `ALL`, `WAR` (with live active wars & coalitions banner), `ECON`, `FAME` (with live `Trusted Hunter` / `Notorious Outlaw` standings), `OUTPOST` (with live player outpost roster), and `INTEL` (real-time town shortages and watch lockdowns).
- Observes `KmmEvents`, `IItemUseObserver` (blueprints unlocked and exploration maps read), `IItemCreatedObserver` (Masterwork crafting hall-of-fame), `ICharacterDeathObserver` (fallen player comrades), and `ILimbObserver` (player limb-loss saga).
