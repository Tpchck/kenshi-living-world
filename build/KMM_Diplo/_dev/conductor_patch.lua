-- KMM_Diplo -> the conductor patch (applied by the integrator). File: build/KMM_Conductor/scripts/init/KMM_Conductor.lua.
-- (1) Insert the block below INSIDE the `KMM_Conductor = {` table (for example, right after the line `KMM_Conductor = {   -- console ...`).
--     These are public wrappers over the local sign/break_treaty/add_rel/emit/power - the player's dialogue treaties go
--     through the same mechanics as the AI's treaties (bus, chronicle -> rumours, obligations, terms, trust).
-- (2) After the closing `}` of the table add the line `_G.KMM_Conductor = KMM_Conductor`.
--     Per the KenshiLua docs (DialogueScriptingBridge.md) every init script is its own sandbox: a plain global assignment
--     is not visible to other scripts. Without this line KMM_Traces/KMM_Self/KMM_Diplo do not find the conductor.
-- Without the patch KMM_Diplo works by a fallback path (writes the treaty straight into the conductor state, the event - into the journal and the chronicle,
-- but without the event bus). Check: build/KMM_Diplo/_dev/test_diplo.py compiles the conductor with this patch.
-- >>> BEGIN KMM_Diplo patch
  player_sign = function(fid, ttype, why, player_is_suzerain)   -- a treaty of faction fid with the player; vassal: the suzerain = fid, or the player
    local pf = CFG.player_faction
    if not (S and pf and S.F[fid] and S.F[pf]) then return nil end
    DAY = math.max(DAY, S.last_day or DAY)
    local ex = treaty_between(fid, pf, ttype)
    if ex then ex.term = DAY + (P.treaties.term_days[ttype] or 360); return ex end
    if ttype == "vassal" and player_is_suzerain then return sign(ttype, pf, fid, why) end
    return sign(ttype, fid, pf, why)
  end,
  player_break = function(fid, why, by_player)   -- break all treaties fid <-> player; by_player = the player's betrayal
    local pf = CFG.player_faction
    if not (S and pf) then return 0 end
    DAY = math.max(DAY, S.last_day or DAY)
    local n = 0
    for _, t in pairs(S.treaties) do
      if t.active and ((t.a == fid and t.b == pf) or (t.a == pf and t.b == fid)) then break_treaty(t, why, by_player and pf or nil); n = n + 1 end
    end
    return n
  end,
  add_rel = function(a, b, dv) if S and S.F[a] and S.F[b] then add_rel(a, b, dv) end end,
  add_trust_one = function(a, b, dv) if S and S.F[a] then S.F[a].trust[b] = clamp(trust(a, b) + dv, -100, 100) end end,
  emit = function(ev) if S then DAY = math.max(DAY, S.last_day or DAY); return emit(ev) end end,
  power = function(fid) return S and power(fid) or 0 end,
-- <<< END KMM_Diplo patch
