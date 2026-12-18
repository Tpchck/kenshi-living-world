#!/bin/bash
# One headless Meitou test run (docs/decisions/0019 rule 5): a new Castaway game on a copy of the installed mods.cfg plus
# the extra mods named, at speed 5, for QUIT seconds; everything in state/meitou_runs/<stamp>_<name>.
# usage: QUIT=600 tools/meitou/run.sh <name> [extra mod name ...]   (KMM_Meitou is added when built)
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
NAME=${1:-run}; shift || true
K='/c/Program Files (x86)/Steam/steamapps/common/Kenshi'
G=$(ls -d "$ROOT"/state/meitou_bin/v*/Meitou-*-win-x64 | sort -V | tail -1)
if tasklist | grep -i -E "kenshi_x64|MeitouClient" >/dev/null; then echo "a game is running: no test run"; exit 1; fi
R="$ROOT/state/meitou_runs/$(date +%Y%m%d_%H%M%S)_$NAME"; D="$R/ctl"; mkdir -p "$D"
RW=$(cygpath -w "$R")
# the built code mod goes into the game's mods folder (only KMM_*; every game is closed, checked above)
if [ -d "$ROOT/build/KMM_Meitou" ]; then rm -rf "$K/mods/KMM_Meitou"; cp -r "$ROOT/build/KMM_Meitou" "$K/mods/KMM_Meitou"; fi
cp "$K/data/mods.cfg" "$R/mods.cfg"
[ -d "$ROOT/build/KMM_Meitou" ] && set -- KMM_Meitou "$@"
for m in "$@"; do grep -qx "$m.mod" "$R/mods.cfg" || printf '%s.mod\n' "$m" >> "$R/mods.cfg"; done
export KENSHI_PATH='C:\Program Files (x86)\Steam\steamapps\common\Kenshi' KMM_LOG_DIR="$RW"
L0=$(wc -l < "$G/log.txt" 2>/dev/null || echo 0)
cd "$G"; T0=$(date +%s)
./MeitouClient.exe --no-gpu --new-game Castaway --fps-limit 0 --mods-cfg "$RW\\mods.cfg" --quit-after "${QUIT:-600}" \
  --control-dir "$RW\\ctl" > "$R/stdout.txt" 2> "$R/stderr.txt" &
P=$!
c() { local id=$(date +%s%N) i l; while [ -e "$D/cmd" ]; do sleep 0.1; done
  printf '%s %s\n' "$id" "$*" > "$D/.t$id" && mv -n "$D/.t$id" "$D/cmd"
  for i in $(seq 1 "${TO:-30}0"); do l=$(grep -m1 "^{\"id\":$id," "$D/out" 2>/dev/null) && [ -n "$l" ] && { echo "$l"; return 0; }
    kill -0 $P 2>/dev/null || return 3; sleep 0.1; done; return 2; }
for k in $(seq 1 60); do TO=5 c state | grep -q '"screen":"world"' && break; kill -0 $P 2>/dev/null || break; sleep 5; done
echo "world at $(( $(date +%s)-T0 )) s" >> "$R/progress.txt"
c speed 5 >> "$R/progress.txt"
while kill -0 $P 2>/dev/null; do TO=5 c observe --brief >> "$R/progress.txt"; sleep 60; done
wait $P; RC=$?
tail -n +"$((L0+1))" "$G/log.txt" > "$R/log.txt"
echo "exit=$RC seconds=$(( $(date +%s)-T0 ))" | tee -a "$R/progress.txt"
echo "$R"
