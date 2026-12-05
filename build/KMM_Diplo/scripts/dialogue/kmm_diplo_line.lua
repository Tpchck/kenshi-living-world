-- KMM_Diplo: KenshiLua dialogue bridge ("run lua script" on the KMM Diplomacy lines) -> scripts/init/kmm_diplo.lua.
-- The script runs in its own sandbox: the module is visible only through the shared _G. All work and error handling are in KMM_Diplo.on_line.
local D = _G and _G.KMM_Diplo
if D and D.on_line and currentDialogue and currentDialogueLine then
  D.on_line(currentDialogue, currentDialogueLine)
end
