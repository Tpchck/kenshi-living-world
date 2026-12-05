-- KMM_Conductor: a paying line was said (tools/streams/payscript.py). KenshiLua runs this file in its own sandbox: the module is reached through _G.
local C = _G and _G.KMM_Conductor
if C and C.pay_script then
  pcall(C.pay_script, "faction", "defaultEmpireFactionSID", 20000)
end
