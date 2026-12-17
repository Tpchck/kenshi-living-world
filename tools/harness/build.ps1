# Builds KenshiHarness (MeitouClient tools/KenshiHarness, GPL-3.0) into build/KMM_Harness, the folder the install copies
# into Kenshi\mods (kmm_build ASSET_MODS; mods.cfg through the generator, rules/load_order.json).
# Sources: a clone of github.com/VlcekM/MeitouClient in state/harness_src (git-ignored; fetched here when missing).
param([string]$Zig = "zig")
$ErrorActionPreference = "Stop"
$root = Split-Path (Split-Path $PSScriptRoot)
$src = Join-Path $root "state\harness_src"
if (-not (Test-Path (Join-Path $src "tools\KenshiHarness\build.ps1"))) {
    git clone -q https://github.com/VlcekM/MeitouClient.git $src
    if ($LASTEXITCODE -ne 0) { throw "clone failed" }
}
# The harness DLL loads into every game, the owner's included: it is built only from the reviewed commit (bump on purpose).
$pin = "1c6921d"
git -C $src -c advice.detachedHead=false checkout -q $pin
if ($LASTEXITCODE -ne 0) { git -C $src fetch -q origin; git -C $src -c advice.detachedHead=false checkout -q $pin }
if ($LASTEXITCODE -ne 0) { throw "harness source: commit $pin not found" }
$out = Join-Path $root "state\kh_build"
& (Join-Path $src "tools\KenshiHarness\build.ps1") -Zig $Zig -Out $out
$dst = Join-Path $root "build\KMM_Harness"
if (Test-Path $dst) { Remove-Item -Recurse -Force $dst }
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item (Join-Path $out "KenshiHarness\KenshiHarness.dll"), (Join-Path $out "KenshiHarness\kh.exe"), (Join-Path $out "KenshiHarness\RE_Kenshi.json") $dst
Copy-Item (Join-Path $out "KenshiHarness\KenshiHarness.mod") (Join-Path $dst "KMM_Harness.mod")
"built: $dst (source $(git -C $src log -1 --format='%h %ci'))"
