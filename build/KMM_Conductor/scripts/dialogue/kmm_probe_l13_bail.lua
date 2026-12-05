-- KMM_Probe: a probe line was said (tools/streams/recruits.py, probes). KenshiLua runs this file in its own sandbox: the module is reached through _G.
local P = _G and _G.KMM_Probe
if P and P.emit then
  pcall(P.emit, "l13_bail", "said", "L13 line said: effect 43 CHOOSE_PRISONER_BAIL runs next at a slaver (the window lists a cage prisoner, a freed member shows in the save)")
  if P.flush then pcall(P.flush) end
end
