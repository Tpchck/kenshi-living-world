// KMM_Native 2.4: context-menu "Salvage Parts" (downed skeletons) / "Butcher" (downed animals).
// Shared between kmm_native.cpp (minimal declarations, owns the log) and salvage.cpp (full KenshiLib + MyGUI headers).
// Only plain C types cross this boundary, so the two translation units never see each other's class declarations.
#pragma once

// defined in kmm_native.cpp: "KMM_Native: <msg>" into RE_Kenshi_log.txt (ErrorLog when isError)
void KmmLog(bool isError, const char* fmt, ...);

// defined in kmm_native.cpp: hang watchdog heartbeat, called once per main-loop frame by the salvage.cpp detour
void Kmm_FrameBeat();

// defined in salvage.cpp. Parses the rules file now (game data is resolved lazily on the first menu),
// installs the ContextMenu::showContextMenu and GameWorld::_NV_mainLoop_GPUSensitiveStuff hooks.
// Never throws; on any failure the menu items stay off and the reason is logged.
void Salvage_Install(const char* rulesPath, const char* offPath);

// Limb verb (player amputation). The plugin has no amputate address: the menu click queues a request, KMM_Cut (Lua) takes it
// with kmm_native.limb_take and makes the cut through the call it already runs under the cut_amputate probe.
struct KmmLimbReq
{
    unsigned seq;
    int limb;              // 0 left arm, 1 right arm, 2 left leg, 3 right leg
    float vx, vz;          // the body at the click
    float ox, oz;          // the selected player character at the click
};
// Lua publishes whether dismemberment is allowed: the limb entries show only while it is 1 (default 0)
void Salvage_LimbMenu(int on);
// pops the oldest request: 1 and *out filled, 0 = none
int Salvage_LimbTake(KmmLimbReq* out);

// drops menu target, orderer, pending orders and limb requests (a reload makes the held handles stale)
void Salvage_ClearMarks();
