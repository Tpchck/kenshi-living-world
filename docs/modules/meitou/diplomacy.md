---
name: diplomacy
kind: meitou feature
pillar: P1
status: Observed on v0.35.0 (20261219_003615_act6): a nonaggression pact accepted by Shek Kingdom and The Holy Nation in the dialogue, the engine relation went 0 -> 10; 20261219_055402_truce2: 1500 cats paid to Esata, the state "KMM pact" of Shek Kingdom set that moment, The Holy Nation refused a treaty (U 0.14: its strength counts since the fix of 19.12, before it every power looked weak); a campaign held back by the state not seen
files:
  - "meitou/KMM_Meitou/Features/Diplomacy/DiplomacyFeature.cs"
  - "meitou/KMM_Meitou/Features/Diplomacy/DiploSystem.cs"
  - "meitou/KMM_Meitou/Features/Diplomacy/Truces.cs"
  - "meitou/KMM_Meitou/config/diplomacy.json"
replaces: "runtime Diplo, the 87 pay/pact scripts of KMM_Conductor, kmm_diplo_line.lua"
---
# Diplomacy on Meitou

Verdict (A5): REWRITE the decision, REPLACE the 88 dialogue scripts by effect codes, DROP the duel manager.

## Chain (decision -> lever -> what the player sees)
- The faction's answer to a treaty or tribute ask (`evaluate` of the old Lua, same weights and formulas in `DiploConfig`) -> mod
  dialogue condition on the twin reply line (the line whose condition holds is said) -> the vanilla effects of that line move relations
  (DA_AFFECT_RELATIONS) and money (DA_TAKE_MONEY / DA_GIVE_MONEY), as the stream already writes them.
- A paying line was said (pact, turf toll, debt, beggar) -> mod dialogue effect 1200 (pay) / 1201 (pact) -> the taker faction (the
  speaker's) is remembered with the day, and a `KmmEvents` `paid` / `pact` event (A faction, Value cats) is published; the player sees the money gone and the pact's term (`PactUntil`).
- Reply line said -> effect 1210 / 1211 (Value = kind index) -> refusal memory: the cooldown and the pester penalty of the next ask.

## Levers (Meitou source, state/harness_src)
- `ModContext.AddDialogueCondition` / `AddDialogueEffect`: src/Meitou.Game/Mods/ModContext.cs:349, 360; codes from 1000
  (SimulationExtensions.cs:233), 1000-1006 taken by Meitou.
- Condition dispatch: DialogueSystem.Conditions.cs:48 (`dc.Condition >= 1000`), handler `DialogueCheck(World, Speaker, Subject, Condition)`
  with `Matches(bool)` (SimulationExtensions.cs:97-123); handlers only read, also asked by previews. Effect dispatch:
  DialogueSystem.Effects.cs:604, handler `DialogueAct(World, Speaker, Target, Effect)`; `DialogueEffect` has `Action` and `Value` only, no tag.
- Relations: `world.SystemOf<AggroSystem>().Relations` (`Get(a,b)`, `Total`, `Knows`, `FactionOf`); the player's faction has no table, so the view of
  the player is `Get(faction, playerIndex)` (PlayerRelations.Event doc, Factions/Relations.cs:15). Player faction index `world.Players.Factions[0].Index`,
  money `world.Player.Money`. Speaker faction: `world.Characters.Cold(slot).Faction`.
- Nothing here writes relations or money: the data lines do (Meitou implements DA 4, 8, 9: dialogue.md effects table).

## Codes
| code | kind | meaning |
|---|---|---|
| 1100 + kind*4 + tier | condition | the faction's answer for kind (0 nonaggression, 1 trade, 2 alliance, 3 tribute) is tier (0 accept, 1 counter_s, 2 counter_l, 3 refuse); value 1 |
| 1190 | condition | the speaker's faction is hostile to the player (relation <= `hostileRel`); replaces owner_hostile |
| 1200 / 1201 | effect | pay / pact, Value = cats (the same line's DA_TAKE_MONEY has taken them) |
| 1210 / 1211 | effect | answer accepted / refused, Value = kind index |

The answer is the same for every ask of one game day (jitter is `Kmm.Roll` seeded by speaker slot, kind and day), so the four twins never disagree.

## Data proposal for the lead (streams are not edited here)
The existing records cannot reach these codes: they use condition 6 (DC_FACTION_VARIABLE, stringvar KMM_WORLD, value 9000+code) and
"run lua script" refs to LUA_SCRIPT (322) records; Meitou dispatches mod codes only for `condition name` >= 1000 / `action name` >= 1000.
1. tools/streams/diplo.py `world_cond`: `dcond(ln, 1100 + KIND_IDX[kind]*4 + TIER_IDX[tier], CE_EQUALS, T_ME, 1)` for the four twin codes
   (kind of the twin = the kind of its parent offer line, `lines_map`), `1190` for owner_hostile; no stringvar. Drop `owner_captured`
   (needs the town owner; not ported), `has_pact`, `liege_due`, `vassal_due` (closed paths) and the dead world codes (already unattached).
2. Reply lines (commit lines): add effect 1210 (accepted / paid) or 1211 (declined / refused), val0 = kind index; delete the "run lua script" ref
   and the KMM Diplo LUA_SCRIPT record.
3. Pay and pact lines (payscript.item users: base_raids.py 145/182/271, beggars.py 86, debt.py 72): replace the LUA_SCRIPT record by one
   DIALOG_ACTION with `action name` 1200 (kinds faction, debt) or 1201 (kind pact), ref val0 = cats, added to the line's "effects" next to
   its DA_TAKE_MONEY. The 80 script files and 80 LUA_SCRIPT records go. The taker is the speaker's faction: Verified for pact leaders
   (base_raids leaders are of the power's faction); UNPROVEN for faction/debt/beggar lines whose key may differ from the speaker's faction.
4. Duels: DROP the manager. The record "KMM Duel: challenge" already carries DA 21 (FLAG_TEMP_ENEMY, `acc` line) and DA 6 (diplo.py:694), but is
   attached at runtime by Lua (addConversation), so no CHARACTER references it and its conditions (duel_open/accept/refuse) are cond 6.
   To keep it: add it to the envoys' "dialogue" refs, drop the three world conds, keep one refuse line by chance. Else drop the record.
5. Envoy data for Lua (kmm_diplo_data.lua) is not needed: strength is a census (below).

## Unproven or not ported
- Strength is the count of characters per faction in the world (hourly census), a stand-in for the old model strength; the neighbour
  radius is dropped (no positions): threat reads relations only. Not observed in a run.
- `owner_captured` (town owner differs from data) not ported: no owner-change observer found (A5 open point 2).
- A pact or a paid toll opens the data's truce (`Truces.cs`): `KMM pact: <power>` (base_raids.json, its own term) holds that power's campaigns
  against the player, `KMM pause: <gang>` (turf.json, `pauseDays`) holds that gang's tolls; log `acted truce pact|pause of <faction> begins|ends`.
- Whether the effect of a line runs before its children's conditions are asked: not needed (conditions read the day's answer), but the
  refusal memory of an ask is written when the reply line is said.
- No first-call result yet: the lines `first AddDialogueCondition call reached the handler` and `first AddDialogueEffect call reached the handler`.

## Signs
- kmm_meitou.log: `diplomacy registered ...`; per decision once a day `diplomacy decision faction <f> <kind> -> <tier> U=.. [why]`;
  `diplomacy acted pay|pact faction <f> cats <n>`; `diplomacy acted outcome faction <f> <kind> accepted|refused`;
  daily `diplomacy day <n>: decisions= accept= counter= refuse= paid= cats= pacts= outcomes= cool= pactsOpen=`.
- Save: relation deltas after a talk, the cats moved; sidecar JSON of the system (`Cool`, `Asked`, `PaidDay`, `PactUntil`).
- Cost: per load 0 calls; per tick one hourly census over the character table and one counters line a day; a condition ask is O(factions).
