#!/bin/bash
# One headless Meitou test run (docs/decisions/0019 rule 5): a new Castaway game on the Meitou load order
# (mods_cfg.py) plus the extra mods named, at speed 5, for QUIT seconds; everything in state/meitou_runs/<stamp>_<name>.
# usage: QUIT=600 tools/meitou/run.sh <name> [extra mod name ...]   (KMM_Meitou is added when built)
# HOURS=n     stepped run: n game hours of ticks as fast as the machine runs them (QUIT stays the wall-clock limit)
# TESTCFG=dir config files of the code mod that win over its own in this run only (short cadences; never shipped)
# LOAD=name   starts from that save (only kmm_test_*, made by `quicksave kmm_test_...` in a SCRIPT) instead of a new game
# SAVE=name   a stepped run saves the game under that name (kmm_test_*) before it quits
# SCRIPT=file control commands (docs/agent-playtest.md of Meitou), one a line, sent once the world is up
# DRIVE=file  a Python script that plays through the control folder (its argument) before the hours run, e.g. tools/meitou/drive_actions.py
# AFTER="parts" plays those parts of drive_actions.py after the hours, before the save (what the hours have made: veterans)
# CONF=file   a meitou.user.json for this run instead of a copy of the player's. The runs have a data folder of their own (state/meitou_data:
#             settings, saves), so the player's settings, saves and Continue are never touched; only the engine's caches are shared
# GPU=1       draws offscreen (--headless, 1920x1080) instead of --no-gpu: for pictures
# BENCH=list  the engine's play benchmark (docs/bench.md of Meitou) with a graphics device: segments by comma (all = every one), into <run>/bench;
#             with LOAD; nothing is stepped or driven. ARGS="..." adds options of the client (graphics) to any run
set -u
main() {
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
NAME=${1:-run}; shift || true
K='/c/Program Files (x86)/Steam/steamapps/common/Kenshi'
G=$(ls -d "$ROOT"/state/meitou_bin/v*/Meitou-*-win-x64 | sort -V | tail -1)
if tasklist | grep -i -E "kenshi_x64|MeitouClient" >/dev/null; then echo "a game is running: no test run"; exit 1; fi
R="$ROOT/state/meitou_runs/$(date +%Y%m%d_%H%M%S)_$NAME"; D="$R/ctl"; mkdir -p "$D"
RW=$(cygpath -w "$R")
DATA="$ROOT/state/meitou_data"; OWN=$(cygpath -u "$LOCALAPPDATA")/Meitou; mkdir -p "$DATA/save" "$OWN"
C="${CONF:-$OWN/meitou.user.json}"; [ -f "$C" ] && cp "$C" "$DATA/meitou.user.json"
export MEITOU_DATA_DIR; MEITOU_DATA_DIR=$(cygpath -w "$DATA")
# the code mod is built anew: it carries data/runtime, which a data build rewrites. Then into the game's mods folder (only KMM_*; every game is closed, checked above)
python -I -X utf8 "$(cygpath -w "$ROOT/tools/meitou/build_mod.py")" > "$R/build_mod.txt" 2>&1 || { tail -5 "$R/build_mod.txt"; exit 1; }
if [ -d "$ROOT/build/KMM_Meitou" ]; then rm -rf "$K/mods/KMM_Meitou"; cp -r "$ROOT/build/KMM_Meitou" "$K/mods/KMM_Meitou"; fi
python -I -X utf8 "$ROOT/tools/meitou/mods_cfg.py" --out "$(cygpath -w "$R/mods.cfg")" --settings > "$R/mods.txt" || { cat "$R/mods.txt"; exit 1; }
for m in "$@"; do grep -qx "$m.mod" "$R/mods.cfg" || printf '%s.mod\n' "$m" >> "$R/mods.cfg"; done
export KENSHI_PATH='C:\Program Files (x86)\Steam\steamapps\common\Kenshi' KMM_LOG_DIR="$RW"
[ -n "${TESTCFG:-}" ] && { cp -r "$TESTCFG" "$R/testcfg"; export KMM_TEST_CONFIG="$RW\\testcfg"; }
[ -n "${SCRIPT:-}" ] && SCRIPT=$(realpath "$SCRIPT")
[ -n "${DRIVE:-}" ] && DRIVE=$(cygpath -w "$(realpath "$DRIVE")")
START=(--new-game "${NEW_START:-Castaway}")
if [ -n "${LOAD:-}" ]; then
  case "$LOAD" in kmm_test_*) ;; *) echo "only a kmm_test_* save"; exit 1;; esac
  S="$DATA/save/$LOAD"; [ -d "$S" ] || { echo "no save $LOAD"; exit 1; }
  START=(--load "$(cygpath -w "$S")")
fi
VIEW=(--no-gpu); [ -n "${GPU:-}" ] && VIEW=(--headless)
if [ -n "${BENCH:-}" ]; then
  VIEW=(--headless --play-bench "$RW\\bench"); [ "$BENCH" = all ] || export MEITOU_BENCH_ONLY="$BENCH"
fi
read -r -a MORE <<< "${ARGS:-}"
L0=$(wc -l < "$G/log.txt" 2>/dev/null || echo 0)
cd "$G"; T0=$(date +%s)
./MeitouClient.exe "${VIEW[@]}" "${START[@]}" --fps-limit 0 --cache-root "$(cygpath -w "$OWN")" ${MORE[@]+"${MORE[@]}"} --mods-cfg "$RW\\mods.cfg" --quit-after "${QUIT:-600}" \
  --control-dir "$RW\\ctl" > "$R/stdout.txt" 2> "$R/stderr.txt" &
P=$!
c() { local id=$(date +%s%N) i l; while [ -e "$D/cmd" ] && kill -0 $P 2>/dev/null; do sleep 0.1; done
  kill -0 $P 2>/dev/null || return 3
  printf '%s %s\n' "$id" "$*" > "$D/.t$id" && mv -n "$D/.t$id" "$D/cmd"
  for i in $(seq 1 "${TO:-30}0"); do l=$(grep -m1 "^{\"id\":$id," "$D/out" 2>/dev/null) && [ -n "$l" ] && { echo "$l"; return 0; }
    kill -0 $P 2>/dev/null || return 3; sleep 0.1; done; return 2; }
if [ -z "${BENCH:-}" ]; then
for k in $(seq 1 60); do TO=5 c state | grep -q '"screen":"world"' && break; kill -0 $P 2>/dev/null || break; sleep 5; done
echo "world at $(( $(date +%s)-T0 )) s" >> "$R/progress.txt"
[ -n "${SCRIPT:-}" ] && while IFS= read -r line; do [ -n "$line" ] && { echo "> $line"; c $line; } >> "$R/progress.txt"; done < "$SCRIPT"
[ -n "${DRIVE:-}" ] && python -I -X utf8 "$DRIVE" "$RW\\ctl" > "$R/drive.txt" 2>&1
if [ -n "${HOURS:-}" ]; then   # 30 ticks a second, 1200/11 s a game hour: 3273 ticks an hour
  c pause >> "$R/progress.txt"; T1=$(date +%s)
  for h in $(seq 1 $((HOURS*4))); do kill -0 $P 2>/dev/null || break; TO=600 c step 818 > "$R/step.txt" || break
    [ $((h%8)) = 0 ] && { echo "hour $((h/4)) at $(( $(date +%s)-T1 )) s"; TO=30 c observe --brief; } >> "$R/progress.txt"; done
  [ -n "${AFTER:-}" ] && PARTS="$AFTER" python -I -X utf8 "$(cygpath -w "$ROOT/tools/meitou/drive_actions.py")" "$RW\\ctl" > "$R/after.txt" 2>&1
  [ -n "${SAVE:-}" ] && { TO=120 c quicksave "$SAVE"; sleep 10; } >> "$R/progress.txt"
  c quit >> "$R/progress.txt"
else
  c speed 5 >> "$R/progress.txt"
  while kill -0 $P 2>/dev/null; do TO=5 c observe --brief >> "$R/progress.txt"; sleep 60; done
fi
fi
wait $P; RC=$?
tail -n +"$((L0+1))" "$G/log.txt" > "$R/log.txt"
echo "exit=$RC seconds=$(( $(date +%s)-T0 ))" | tee -a "$R/progress.txt"
echo "$R"
}
main "$@"; exit $?
