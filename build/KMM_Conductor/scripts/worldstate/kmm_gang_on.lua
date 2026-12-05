-- KMM_GangFate: a gang world state became true, or already is after a load (record in KMM_Fix.mod, tools/streams/gang_fates.py).
-- KenshiLua runs this file in its own sandbox: the module is reached through _G.
local G = _G and _G.KMM_GangFate
if G and G.on_ws and currentWorldEventState then
  pcall(function() G.on_ws(currentWorldEventState.stringID, true) end)
end
