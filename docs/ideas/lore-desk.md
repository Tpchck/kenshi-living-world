> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Lore desk: the owner's lore requests (queue)

What this file is: a queue of the owner's direct requests about the lore of the build (corrections, wishes, additions,
removals), kept by the lore desk. The desk reads the lore and talks to the owner; it never changes the game, other
docs, data or code. Each entry is a proposal until the lead decides.

How the lead uses it: read the entries marked "proposed" from the newest to the oldest, run the gate of docs/decisions/0011
and the lore check over the batch, then accept, change or refuse each entry and write the verdict into
the "Status" line (accepted / refused / needs the owner's word) with the target (LORE docs, rules/lore, data stream, runtime
module). A wish that needs a mechanic is only a wish here; the lead picks the lever. Texts meant for the game are drafted
in English inside the entry.

Entry format: number, date, the owner's words (quoted), what it would change in the world (factions, places, people, texts,
mechanics), what our data and lore support or contradict (file and line or record; "by data" = game data, "in our lore" =
our docs; invented = said plainly), status.

## Notes of the desk (not requests)

N1 (30.11). Stale lore documents. docs/LORE_CASTAWAY.md (sections "In short", "The six") and docs/LORE.md ("Start and player")
still describe six fugitives (an old convict leader with bounty 20000, a veteran, four others). The build now starts three
primarchs of the race Astartes (Elite): Horus (leader, bounty 50000), Angron (42000), Perturabo (36000), wanted by the United
Cities and the Holy Nation, 50000 cats, rags and one junk weapon each (docs/modules/data/stream-castaway.md lines 21-27;
docs/state.md "Start"). docs/PLAYER_VIEW.md "How the player meets the world" says six as well. The tone line "six nobodies who
become a warband or food for another one" no longer fits three named primarchs. Status: done 30.11 by the lead: the three docs now tell the
three primarchs, and the start money became 0 (playtest 30.11); numbers stay in the stream doc.

N2 (30.11). Lore claims already marked as stale snapshots: docs/LORE_FACTIONS.md and docs/WH_LAYER.md (numbers of 11.11 and
16-17.11). Current facts: `python -I -X utf8 tools/world_ref.py q TEXT`.

## Requests

(none yet)
