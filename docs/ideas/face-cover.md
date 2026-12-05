> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# A covered face (synthesis question 36, ADR 0013 recognition)

Decision (playtest word 29.11): a covered face makes a wanted character harder to know. One rule for the player and for
NPCs. Cruel both ways: where the law is strict a masked stranger is looked at harder.

## What counts as covered (merged data, ARMOUR records)
- Slot 3 is the hat slot (1,924 records). The data has no coverage field for the face; the nearest fact is the mesh flag
  `hide beard`, set only by headgear that closes over the lower face. Hair-only hats (open helmets, straw hats) do not count.
- Closed head = hide hair and hide beard (889 items: closed helmets, hoods, full masks). Lower face = hide beard only (98:
  scarves, lower-face masks). Names were looked at for a sanity check only, never used (masks, hoods and helmets all
  occur with and without the flag). `part coverage` (Head percent) is damage, not identity: not used.
- Result: build/KMM_Conductor/face_cover.json (sid -> 2 or 1), written by tools/conductor/gen_outlaws.py (`--face` alone).

## What it changes (ours)
- Outlaws, the daily justice roll of a wanted outlaw of the model: closed head x0.5, lower face x0.75; in a region under
  manhunt a masked outlaw is searched instead: x1.3. The grade is read from the equipped head item of his loaded leader
  (o.fc, kept in the record) every 60 s while he is near the player. Switch: params.outlaws `face` (true), numbers
  `face_cut`, `face_cut_low`, `face_hunt`, `face_read_s`.
- Public reader `KMM_Outlaws.face_cover(character)` -> 0 bare, 1 lower face, 2 closed head, nil unread, for any module.

## What stays the engine's (not ours, not changed)
- Vanilla recognition: the bounty threshold per class (police any bounty, adventurers 1000, soldiers 2000-4000, civilians
  10000), guards, bounty hunters and their arrests. No data field or proven call lets us hide a face from them.
- The `street` face check (rules/living.json, KMM_Fix 795000-795999) is a data dialogue. Dialogue conditions have no "target
  wears item" (the DC list of the merged data: HAS_ILLEGAL_ITEM only), so a masked character is checked like a bare one there.
  Making it respect a mask needs the native hook on `getPercievedBounty` (header address is GOG, untraced): unsupported.
- Posters and Nemesis memory: posters have no engine effect; Nemesis hunters are not changed here (another owner). They may call
  the public reader later.
- A "show your face" demand for a masked player squad in a strict town: no data condition to gate it, so not built. For the
  NPC model the same idea is the x1.3 above.

## Unproven
Whether `isEquipped` and `getGameData().stringID` read the worn hat of an NPC leader in game (the same calls run in
KMM_Self for the player's squad). Sign: outlaws.log `face: <name> wears ...`; stats face_read, face_masked, face_slip,
face_search, face_fail.
