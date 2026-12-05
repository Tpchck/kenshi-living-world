"""Offline test of the covered-face rule of KMM_Outlaws (engine stubs only; nothing here says the engine calls work in game):
worn headgear read from equipped items only, closed head and lower face graded, the justice roll of a masked outlaw cut
(fewer slips caught), raised under a manhunt, the switch `face` off restores the plain roll, face_cover.json is well formed.
python -I -X utf8 tools/test/test_face_cover.py -> OK, exit code 1 on failure."""
import glob
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.append(HERE)
import lua_harness as _lh  # noqa: E402

B = os.path.join(ROOT, "build", "KMM_Conductor", "scripts", "init")
TMP = tempfile.mkdtemp(prefix="kmm_face_").replace("\\", "/")

TEST = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, M = KMM_Conductor, KMM_Outlaws._M
C.reset(); C.state()
M.FC = { ["h_closed"] = 2, ["h_lower"] = 1 }
local function char(items)
  local list = {}
  for _, it in ipairs(items) do list[#list + 1] = { isEquipped = it[2], getGameData = function() return { stringID = it[1] } end } end
  return { getInventory = function() return { getAllItems = function() return list end } end }
end
check(M.face_grade(C, char({})) == 0, "bare head")
check(M.face_grade(C, char({ { "h_closed", false } })) == 0, "a carried helmet does not cover")
check(M.face_grade(C, char({ { "h_lower", true } })) == 1, "lower face cover worn")
check(M.face_grade(C, char({ { "h_lower", true }, { "h_closed", true } })) == 2, "the best worn cover counts")
check(M.face_grade(C, { getInventory = function() error("x") end }) == nil, "an unreadable inventory is nil")
check(KMM_Outlaws.face_cover(char({ { "h_closed", true } })) == 2, "public reader")
local cfg = M.cfg()
local o = { i = 1, n = "Ana", t = 0, b = 20000, r = "R" }
check(M.face_mult(o, false) == 1, "bare face, plain roll")
o.fc = 2; check(M.face_mult(o, false) == 0.5, "closed head halves the roll")
o.fc = 1; check(M.face_mult(o, false) == 0.75, "lower face cuts a quarter")
o.fc = 2; check(M.face_mult(o, true) > 1, "a masked stranger under manhunt is searched")
local lv = { named = true }
M.face_note(C, o, lv, char({ { "h_lower", true } }))
check(o.fc == 1 and (M.stats.face_masked or 0) >= 1, "face_note stores the grade and counts")
-- justice: count caught outcomes over many rolls
local D, O = {}, { L = {}, hl = {} }
M.hunted = function() return false end
M.die = function() end; M.emit = function() end; M.release = function() end; M.b1_npc_caught = function() end
local function caught(fc)
  local n = 0
  math.randomseed(77)
  for i = 1, 4000 do local oo = { i = 1, n = "A", t = 0, b = 60000, r = "R", fc = fc, st = "a" }; if M.justice(C, O, D, cfg, oo, 1) then n = n + 1 end end
  return n
end
local plain, masked = caught(0), caught(2)
check(masked < plain * 0.7 and masked > 0, "a closed head is caught about half as often (" .. plain .. " vs " .. masked .. ")")
check((M.stats.face_slip or 0) > 0, "slips are counted")
M.cfg().face = false
check(M.face_mult({ fc = 2 }, false) == 1, "switch off: plain roll")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; ", 1, math.min(#FAILS, 12)))
'''


def main():
    d = json.load(open(os.path.join(ROOT, "build", "KMM_Conductor", "face_cover.json"), encoding="utf-8"))["items"]
    if not d or not set(d.values()) <= {1, 2} or 2 not in d.values():
        print("face_cover.json malformed")
        return 1
    L, st = _lh.open_lua()
    run = _lh.runner(L, st)
    run(_lh.stubs(TMP), "stubs")
    run("math.randomseed(20261129)", "seed")
    for path in sorted(glob.glob(os.path.join(B, "KMM_Conductor*.lua"))) + [os.path.join(B, "KMM_Outlaws.lua")]:
        run(open(path, encoding="utf-8").read(), os.path.basename(path))
    run(TEST, "face")
    L.lua_getfield(st, -10002, b"RESULT")
    r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
    print("face", r, "| json items", len(d))
    return 0 if r.startswith("OK") else 1


if __name__ == "__main__":
    sys.exit(main())
