# State (the only status file)

Meitou v0.38.0 pinned (`state/meitou_bin/v0.38.0`); `KMM_Meitou.dll` (`264704 B`, 15 features, 22 native hooks) built and installed;
`rules/engine_register.json` tracks `806 rows for Meitou v0.38.0, errors 0`, `649` active mods (`6` meme/bloat/arcade mods dropped:
`ORA attack animation`, `MCA Battle Fury`, `Goat is strong animal` + patch, `SuperWell`, `external_muscle_suit_sexy`).
`KMM_TexFix v3` installed (`681` DDS, `-7280.9 MB`). `verify_all: OK` (`87/87` tests), `upgrade_check.py`: `PASS`, `ChangedRecordType: 0`.
Sole visible player start: `Wasteland Drifter` in The Hub (stats 1, rags, 500 cats, human race selectable); Three Primarchs (`Castaway`) disabled.
Local tag `v3.0` ready; curated 4-region screenshots in `state/v30_proof/`. Nothing is pushed (waits on owner's word).

## Recent Runs on Meitou v0.38.0 (`state/meitou_runs`; `python -I -X utf8 tools/meitou/run_report.py <run>`)
| run | what | read |
|---|---|---|
| 20261219_221454_v21_v38_smoke | `v2.2` smoke, `Astartes Wanderer`, 1 h, 655 mods | exit 0, 43 s, 0 faults; all 19 ports + 6 new C# mods + `KMM_Meitou` ok |
| 20261219_234555_v30_mechanics | `v3.0` `Wasteland Drifter`, 22 h, `work,violence,trade` | 19 first calls ok (`INeedRateFilter`, `IExperienceFilter`, `ICombatHitFilter` 246, wear 740); caught negative `PierceDefence` on `Plated Longboots` |
| 20261219_235517_v30_clean_verify | `v3.0` `Wasteland Drifter`, 4 h, saved `kmm_test_v30` | exit 0, 83 s; fight 583, crime 104, traffic 30; confirmed unconditional clamp fix needed on `IArmourFilter` |
| 20261219_235711_v30_gpu_proof | `GPU=1`, load `kmm_test_v30`, Hub/Shark/Mongrel/Ashlands | 0 faults (`stderr=0 B`), `wear_hits=140 worn_chars=27`, 4 curated 1920x1080 shots in `state/v30_proof/`; Hub 85.1% VRAM (`CharTex=1` -> reverted to `2` for ~73% headroom) |

## New v3.0 KMM_Meitou Systems
| feature | hooks | verified |
|---|---|---|
| grimdark | `IArmourFilter`, `IBlowReactionFilter`, `ICombatHitFilter`, `ICombatHitObserver`, `IExperienceFilter` | 0 faults in `v30_gpu_proof`; `proj_boosted`, `wear_hits`, `IExperienceFilter` active |
| reputation | `IBountyPaymentObserver`, `IRelationChangeObserver`, `IWarObserver` | initialized cleanly; wired to `Economy` (`heat_relief`, `war_mobilization`) & `Rumors` |
| warband | `ICombatEngageFilter`, hourly strength census | initialized cleanly (`power=1.0` on Drifter start); renown wired to `Rumors` |
| economy (v3.0) | `ICrimeObserver`, `IGoodsTakenObserver`, `ITradePriceFilter` | `Town Heat`, `contraband`, `usedGearSellMult=0.55`, `priceMin=0.45` |
| director (v3.0) | reads `shortage` / `boss_down`; relief caravans in `DirectorTraffic` | traffic trimmed (`pat=57 car=4 eli=4 wil=18` vs 131) |
| survival (v3.0) | `INeedRateFilter` (O(1) NPC check, `TownAt` player-only) | `first INeedRateFilter ok: mult=0.85` |

## Next (Roadmap: `docs/roadmap_v3_plus.md`, v3.1 -> v6.0)
1. Begin `v3.1 / v3.2`: crafted vs. scavenged gear (`ItemInstance.Maker`), native Meitou status effects (`ModContext.AddStatusEffect`), and Mod Settings UI exposure.
2. Push `main` and tags (`v2.0`..`v3.0`) to `origin` only on the owner's explicit word.
