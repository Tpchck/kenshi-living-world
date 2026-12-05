-- KMM_Probe: a probe line was said (tools/streams/recruits.py, probes). KenshiLua runs this file in its own sandbox: the module is reached through _G.
local P = _G and _G.KMM_Probe
if P and P.emit then
  pcall(P.emit, "r12_recruiting", "said", "R12 line said: effect 45 CHOOSE_RECRUITING runs next (the window opens, a join shows in the save)")
  if P.flush then pcall(P.flush) end
end
