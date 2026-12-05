-- KMM_Conductor: the paying line of the holy pact offer was said (record in KMM_Fix.mod, tools/streams/base_raids.py).
-- KenshiLua runs this file in its own sandbox: the module is reached through _G.
local C = _G and _G.KMM_Conductor
if C and C.pact_sign then
  pcall(C.pact_sign, "holy")
end
