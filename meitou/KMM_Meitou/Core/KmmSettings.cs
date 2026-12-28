using Meitou.Modding;

namespace Kmm.Meitou;

/// <summary>
/// Player-facing Living World settings exposed on Meitou's native MOD SETTINGS page.
/// Covers both display/audio toggles and opt-in gameplay systems (durability, trauma, contracts, fatigue).
/// </summary>
public sealed class KmmSettings
{
    public static readonly KmmSettings Instance = new();

    volatile bool _showMapLines = true;
    volatile bool _showMapMarkers = true;
    volatile bool _showNameTags = true;
    volatile bool _showTownIntel = true;
    volatile bool _showMedicalMeters = true;
    volatile bool _showItemTooltips = true;
    volatile bool _interactiveDialogue = true;
    volatile bool _showCharacterPanelIntel = true;
    volatile bool _firearmTracers = true;
    volatile bool _ceramiteFlash = true;
    volatile bool _itemArmourDurability = true;
    volatile bool _combatTrauma = true;
    volatile bool _dynamicContracts = true;
    volatile bool _expeditionFatigue = false;
    volatile bool _battleDebriefs = true;
    volatile bool _sanitySystem = true;
    volatile bool _harshWeatherHazards = false;
    volatile bool _regionalPockets = true;
    float _shotSoundVolume = 1.0f;

    [Setting("Strategic Map Lines",
        Hint = "Draw live siege marches, hunter trails, and rival relic expedition routes on the world map.",
        SubGroup = "World Map & HUD")]
    public bool ShowMapLines
    {
        get => _showMapLines;
        set => _showMapLines = value;
    }

    [Setting("Living World Map Markers",
        Hint = "Show map markers for besieged towns, hunting Nemeses, gang extortion, rival expeditions, and market alerts.",
        SubGroup = "World Map & HUD")]
    public bool ShowMapMarkers
    {
        get => _showMapMarkers;
        set => _showMapMarkers = value;
    }

    [Setting("3D Overhead World Tags",
        Hint = "Highlight Nemeses, relic carriers, stalking hunters, and battered armour above characters in 3D view.",
        SubGroup = "World Map & HUD")]
    public bool ShowNameTags
    {
        get => _showNameTags;
        set => _showNameTags = value;
    }

    [Setting("Town Panel World Intel",
        Hint = "Show market status, active sieges, gang rackets, and outpost tier in the town panel.",
        SubGroup = "World Map & HUD")]
    public bool ShowTownIntel
    {
        get => _showTownIntel;
        set => _showTownIntel = value;
    }

    [Setting("Medical Panel Gauges",
        Hint = "Display Armour Integrity, Exposure, and optional Fatigue/Sanity gauges under Hunger on the medical panel.",
        SubGroup = "World Map & HUD")]
    public bool ShowMedicalMeters
    {
        get => _showMedicalMeters;
        set => _showMedicalMeters = value;
    }

    [Setting("Enhanced Item Tooltips",
        Hint = "Show player-forged resale origin and powered ceramite armour notes in item tooltips.",
        SubGroup = "World Map & HUD")]
    public bool ShowItemTooltips
    {
        get => _showItemTooltips;
        set => _showItemTooltips = value;
    }

    [Setting("Interactive Bar & Watch Dialogue",
        Hint = "Add live world-intel and Watch-bribery replies to NPC conversations.",
        SubGroup = "World Map & HUD")]
    public bool InteractiveDialogue
    {
        get => _interactiveDialogue;
        set => _interactiveDialogue = value;
    }

    [Setting("Character Panel Dossier",
        Hint = "Show armour integrity, faction leader status, and Living World threat lines in the character panel.",
        SubGroup = "World Map & HUD")]
    public bool ShowCharacterPanelIntel
    {
        get => _showCharacterPanelIntel;
        set => _showCharacterPanelIntel = value;
    }

    [Setting("Firearm Ballistic Tracers",
        Hint = "Draw glowing ballistic tracer streaks for firearms and gun turrets (excludes bows and crossbows).",
        SubGroup = "Combat Visuals")]
    public bool FirearmTracers
    {
        get => _firearmTracers;
        set => _firearmTracers = value;
    }

    [Setting("Ceramite Deflection Flash",
        Hint = "Brief metallic flash on powered ceramite armour when deflecting light cuts.",
        SubGroup = "Combat Visuals")]
    public bool CeramiteFlash
    {
        get => _ceramiteFlash;
        set => _ceramiteFlash = value;
    }

    [Setting("Per-Item Armour Durability",
        Hint = "Track 0-100% condition on every armour piece (players & NPCs), with faction spawn wear, tooltips, trade value, and smith repair.",
        SubGroup = "Gameplay & Survival")]
    public bool ItemArmourDurability
    {
        get => _itemArmourDurability;
        set => _itemArmourDurability = value;
    }

    [Setting("Post-Knockout Combat Trauma",
        Hint = "Severe knockouts inflict 1-3 day trauma penalties (Shaken/Concussed/Shattered Nerve) on players and NPCs. Rest in beds to heal rapidly.",
        SubGroup = "Gameplay & Survival")]
    public bool CombatTrauma
    {
        get => _combatTrauma;
        set => _combatTrauma = value;
    }

    [Setting("Dynamic Living World Contracts",
        Hint = "Generate live relief, bounty, siege contractor, and relic intercept contracts from real world crises.",
        SubGroup = "Gameplay & Survival")]
    public bool DynamicContracts
    {
        get => _dynamicContracts;
        set => _dynamicContracts = value;
    }

    [Setting("Expedition Fatigue",
        Hint = "Soft fatigue builds during encumbered marches or harsh biome travel; rest in beds, towns, or outposts to recover.",
        SubGroup = "Gameplay & Survival")]
    public bool ExpeditionFatigue
    {
        get => _expeditionFatigue;
        set => _expeditionFatigue = value;
    }

    [Setting("Battle After-Action Reports",
        Hint = "Record concise skirmish debriefs (damage dealt/taken, hits, armour wear) to the Chronicle WAR and DOSSIER tabs.",
        SubGroup = "World Map & HUD")]
    public bool BattleDebriefs
    {
        get => _battleDebriefs;
        set => _battleDebriefs = value;
    }

    [Setting("Sanity, Resolve & Cyberpsychosis",
        Hint = "Darkest Dungeon x Cyberpunk sanity (0-100%) for players & NPCs. Heavy chrome limits sanity cap; breaking triggers Resolve Checks (25% Iron Will / 75% Affliction).",
        SubGroup = "Gameplay & Survival")]
    public bool SanitySystem
    {
        get => _sanitySystem;
        set => _sanitySystem = value;
    }

    [Setting("Lethal Wasteland Weather & Prep",
        Hint = "All storms (including sandstorms and heavy rain) inflict attrition, fatigue, sanity stress, and speed penalties unless protected by regional climate gear.",
        SubGroup = "Gameplay & Survival")]
    public bool HarshWeatherHazards
    {
        get => _harshWeatherHazards;
        set => _harshWeatherHazards = value;
    }

    [Setting("Regional NPC Pockets",
        Hint = "Populate newly spawned non-unique NPCs with randomized regional and role-appropriate pocket items.",
        SubGroup = "Gameplay & Survival")]
    public bool RegionalPockets
    {
        get => _regionalPockets;
        set => _regionalPockets = value;
    }

    [Setting("Firearm Shot Volume",
        Hint = "Master volume multiplier for custom firearm and gun-turret gunshot audio (0 disables custom shots).",
        Min = 0.0,
        Max = 1.5,
        Step = 0.05,
        SubGroup = "Audio")]
    public float ShotSoundVolume
    {
        get => Volatile.Read(ref _shotSoundVolume);
        set => Volatile.Write(ref _shotSoundVolume, float.IsFinite(value) ? Math.Clamp(value, 0.0f, 1.5f) : 1.0f);
    }
}
