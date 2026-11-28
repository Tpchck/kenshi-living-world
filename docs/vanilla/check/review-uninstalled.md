# Review of committed, not installed work (c8ce7b9..33ab8f8), 28.11
Independent read-only review. Four offline tests passed (rout, deeds 44, bridge 25, witness 31). Leads, not facts, until the
signs below are read from a session.

## Status after the follow-up commits (28.11, installed build e840962 has none of them yet)
- Blocker: resolved (vanilla_combat switched off, paused work stashed) and the build of e840962 installed.
- Fixed in code: S1 (ripple queued to the tick under probe ripple_affect), S3 logging (relation before -> after), S4
  (unknown instead of free, also when the first read fails), S2 (late windows per event, the engine defeat record, review
  pending), N2 (old blows dropped on a new load epoch). Follow-up review nits fixed (queue world tag, cooldown only when
  queued, crash-lock line, probe path in the test).
- Open: S3 ripple strength from data (after the first before/after line), S5 one reader for "caught" (three readers answer
  different questions and their names are read in logs; low gain), N1, N3 (ask before brains go on), N4 done in bridge.md,
  N5.

## Verdicts
- Relation fix (e665524): OK to install; should-fix S2, S3.
- Fate-of-the-beaten observation (b98dbd0): OK to install; should-fix S4, S5.
- Behaviour given to squads (36f42e7, 4508086): inert (brains.enabled=false); note N3 before switching on.
- Weapon variety, rare heavy gear, crown relic (502f7a5, 6fca93d), start healing kit (168986d): data only, OK.
- Rumours, outlaws, stock, conductor base (c5a9064, ab9160e): OK, additive field in the save, no version bump.

## Blocker for any install
Neither HEAD nor the working tree can be installed as they are. At HEAD the three vanilla_combat parts (constants,
hit_chances, astartes) in rules/streams/fix.json are enabled (checked), although ADR 0008 amendment 2 withdrew them; in the
working tree they are off but the paused race and spawn work is mixed in. Fix: one commit that sets the three parts to
disabled; put the paused hunks aside (copy in logs/paused_work_2711_evening.patch); empty git diff before the build.

## Should-fix
- S1 The ripple calls affectRelations from inside the engine's own callback, untraced, no probe lock (kmm_bridge.lua).
  Queue it to the bridge tick and run the first call under a probe.
- S2 Deeds drops real deeds with no melee hit in the previous 120 s: ranged, bleeding out later, capture, first aid, bed.
  Use the engine's lastGuyWhoDefeatedMe record and longer windows per kind.
- S3 The ripple reuses the original multiplier (location factor times importance): about 0.13 points per ally in the wilds.
  The log has no relation values. Log relation before and after; take strength from data.
- S4 A switched-off fate probe reports everyone as free: return unknown.
- S5 Three copies of the "is this character caught" reader under different locks: one owner.

## Nits
N1 two sources for the hit window; N2 recent hits not cleared on in-session load; N3 formation 2 for Mercenary Guild and
Bounty Hunters may touch hired fighters (ask the owner before brains go on); N4 name the vanilla "witness crime against an
ally" part in the bridge doc; N5 no task file for the rout observation.

## Which affectRelations overload the ripple reaches: UNVERIFIED
Two three-argument overloads (event, amount); a Lua number could reach either. Inference: an integral value tries the event
overload, allies cool as intended. If the amount overload: allies warm by about +2 per home-town kill. No crash risk. The
deciding sign is the before/after relation values in the "bridge ripple" line (S3); apply by setRelation if it warms.

## Engine calls with no in-game trace, and the sign that confirms each
affectRelations from Lua (ripple line with values); Platoon package data (rout lines with package=); squad template of a
winner (template= in rout); isBeingCarried, isKidnapped, inSomething, isChained (fate lines with caged, kidnapped or carried,
no .lock or .off in state/); worker-thread skips (a KenshiLua.log warning naming the event).
