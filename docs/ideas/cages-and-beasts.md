> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Cages, liberators, forbidden writings, beasts in the fields (batch 2a)

Rows L11, L12, K6 (L17 dropped) of the synthesis second pass. Data only; rules/living.json row `wardens`
(module doc: docs/modules/data/stream-living.md). Fixed sids 819000-819099.

## L11 Shek road patrols free prisoners
- The shared road patrol packages 2672 and 5201 ("Patrol map (short range)", signal 6) get own copies with
  LIBERATE_ALL_THE_PRISONERS (task 96796, weight 0 as in the Anti-Slaver patrol package 1534423); only squads of Shek Kingdom are switched to the copies, other factions keep the shared ones.
- The Holy Nation is left out on purpose: it keeps slaves (Rebirth), a liberate-all task on its patrols contradicts that.
- The task has no own-captives field: it frees anyone it meets, the player's prisoners too (one law for all, ADR 0013).
- Unproven: that the task works for Shek patrols; that it fires outside a town assault.

## L12 Cannibal keepers eat captives; the death is not built
- EAT_A_RANDOM_CAGE_OCCUPANT "at a sensible rate" (task 97900, enum 282; vanilla fish residents hold it at hours 0-24,
  weight 100-150) is added in place at hours 0-24, weight 100 to the Cannibals at home packages that hold cages: home
  2677, lab 50606, skinbandits THRONE 66542, skinbandits hidden 1531903 (they already hold kidnap, cage and pot tasks).
  Captives are eaten over time, the player's people too (one law, ADR 0013); a rescue stays possible until then.
  The wizard package (no cages) and the two inheriting ones (64491, 109) are not touched.
- BEAT_CAGE_OCCUPANT is dropped: it adds nothing eating does not, and it has one mod user only.
- KILL_A_RANDOM_CAGE_OCCUPANT is NOT built: no task or package field and no world state counts days in a cage; the
  vanilla "kill when full" task (2721) stays as it is.
- Slaver keepers are not touched: no package of theirs was found that is both a keeper post and free of other users.
- Unproven: that the eating task runs in these cannibal packages (it runs in the fish ones in vanilla); its pace.

## L17 dropped (playtest 30.11)
- The Moll writings are zero-value items: listing them as Holy contraband changes nothing in play. Not built.

## K6 Beasts raid fields
- (a) K6(a) is vanilla (race AI goal 43892): rebirth.mod gives the River Raptor (44910) and Swamp Raptor (42071) races crop eating, so nothing is built.
- (b) EAT_A_RANDOM_KO_BODY (233): built 02.12 as one probe: added in place to the wolf package 96239 (living `ko_eat`, stream-living.md). No vanilla
  record uses it; the engine run is unproven.

## Passive signs (a save or log)
- Shek patrol platoons beside emptied cages; a caged non-player gone after a patrol passed.
- A captive missing from a cannibal cage over days. Build report counters: liv_wardens_*.
