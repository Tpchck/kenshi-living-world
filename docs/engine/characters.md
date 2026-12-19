---
topic: characters, stats, XP, medicine, KO, limbs, combat, perception, memory tags, races (Kenshi 1.0.65 core)
sources: people.md, ENGINE_MAP.md, OVERHAUL_PATTERNS.md, ARCH.md (19.11 decisions, hunting world), project engine-traps list
last_verified: 2026-11-23
---

# Characters

> Reference on the original engine, read through KenshiLib, KenshiLua and the game's data. The calls and our old modules named here do not exist on Meitou; its own behaviour: [meitou.md](meitou.md).

Tags: [game] confirmed in game logs/saves, [code] seen in headers/bindings only, [?] unverified.
Header refs: Class.h in tools/ref/KenshiLib/Include/kenshi. Lua docs: BindingsReference (B), CallbacksReference (C), EnumsReference (E).

## Lua conventions
- All enums are plain integers in Lua. [code] B enums note
- Notify callbacks cannot cancel the engine action; `return false` only mutes later Lua handlers. [code] CallbacksReference preamble
- Override callbacks: a returned value of the right type replaces the engine value; nil keeps defaultVal. [code] CallbacksReference preamble
- Do not keep raw pointers from a callback; keep hand or ID. [code] CallbacksReference preamble
- `_NV_` callbacks hook the non-virtual body of a virtual method; may not fire if a subclass overrides it. [?] inferred from names
- Only `Character::_NV_hitByMeleeAttack` is confirmed in use among `_NV_` hooks. [game] ENGINE_MAP
- Handlers on hot events (hitByMeleeAttack, _NV_takeMoney, xpFirstAid, Inventory callbacks) must be O(1). [?] design rule
- Overloads with identical Lua arg types cannot be selected by enum type (see Memory tags). [code] B 3734-3752
- Lua cannot reach C++ globals `ou`, `con`, `shou`, `options`; no getter in B. [code] Globals.h:29-36, B section Global empty

## Stats storage
- Each skill is a float field of `CharStats`; all fields RW in Lua. [code] CharStats.h:91-135, B CharStats
- Effective value = base x race mod (`RaceData::getStatMod`) x health/hunger/dark/weather/robot/gear mods. [code] MedicalSystem::getHealthStatModifier
- `MedicalSystem::getHealthStatModifier(stat,_hunger,_wounds,_darkness,robotParts,weather,gear)` is not bound in Lua. [code] MedicalSystem.h:218
- `CharStats::getStat(what, unmodified)` 0x883310; `getStatRef`; `getStatMultiplier`; `getOverallSkillLevel_0_100` 0x8838A0. [code] CharStats.h:79-83
- Override `CharStats::getStat(statType, unmodified, defaultVal) -> number` gives a situational stat without writing the save. [code] C getStat
- `getStat` override is a hot path: needs per-handle cache and early exit. [?] design
- A written skill field persists in the save forever. [?] inferred
- `StatsEnumerated`: STAT_STRENGTH=1 ... STAT_SMITHING_BOW=38; values >=40 are derived (_KnockoutTime=50, _MaxRunSpeed=53, _BuildingRate=59,
  _Mining=61). [code] E StatsEnumerated
- Derived stats are readable via `getStat`; what they drive is unknown. [?]
- `CharStats.xp` and `freeAttributePoints` look like vestiges; Kenshi has no attribute points. [?] CharStats.h:268-269
- Hunger-based stat penalty exists via `getHealthStatModifier(_hunger=true)`; magnitude unknown. [?]

## XP core
- XP paths converge on cluster 0x8C46D0-0x8C5C30; gain falls with level via `EXPERIENCE_GAIN_1/_99` + `EXPERIENCE_CURVE`. [code] GlobalConstants.h:86-92
- Skill difference scales combat XP: `SKILL_DIFFERENCE_XP_RATIO_MULT_BONUS/PENALTY`; `CharStats::getSkillDifferenceRatio` 0x8C47F0. [code]
  GlobalConstants.h:49-50
- `xpStat_eventBased(st, amount)` one-shot gain 0x8C5B60; callable in Lua, notify exists. [code] CharStats.h:88, B 4073, C xpStat_eventBased
- Meaning of `amount` (raw XP vs level fraction) unknown; measure stat before/after on one NPC. [?]
- `xpStat_timeBased(st)` 0x8C5AA0; `xpGeneral(time,mult,what)` 0x8C4C80; `xpTraining(time,mult,&stat,upperLimit,what)` 0x8C4D40. [code] CharStats.h:87,223,224
- `xpGeneral/xpTraining/xpStat_timeBased/xpMelee/xpMassCombat` have no Lua callback; plugin hook only. [code] C list, KenshiLib
- Lua `xpTraining` returns the new value instead of a reference. [code] B 4178
- `xpMelee(DeadTimeState, Character* target, Damages)` 0x8C51D0; callable in Lua, no callback. [code] CharStats.h:209, B 4171
- `DeadTimeState` outcomes: ATTACK_HIT, ATTACK_WAS_BLOCKED, BLOCKED_IT, WAS_HIT, ATTACK_MISSED. [code] CharStats.h:190-199
- Weights `XP_HIT_THEM`, `XP_HIT_ME`, `XP_BLOCKED_THEM`, `XP_BLOCKED_ME`. [code] GlobalConstants.h:51-54
- Strength gets `_StrengthXPRateCombat` and `weaponWeightXPMult` from melee. [code] CharStats.h:243,258
- A stronger opponent gives more XP natively (skill difference). [code] getSkillDifferenceRatio; effect size [?]
- `xpDodgeEvent(enemySkill, successful)` 0x8C4BB0; notify exists. [code] CharStats.h:89, C
- `xpMassCombat()` 0x8C46D0 probably grows with several attackers (`getAllAttackersCount`). [?]
- `xpToughness_RagdollEvent/GetUpEvent/PunchSomething(mat)`; notify exists; constant `XP_TOUGHNESS`. [code] CharStats.h:210-212
- `MedicalSystem::getToughnessXpBonus` 0x8C4790: more wounded gives more XP. [?]
- `xpRunning(time, speed)` notify; `calculateAthleticsXPMult`; strength grows from walking while encumbered. [code] CharStats.h:214,225,226
- Constants `STRENGTH_XP_RATE_FROM_WALKING`, `ENCUMBRANCE_BASE`. [code] GlobalConstants.h
- `xpFirstAid(patient,time,medicStat)` 0x8C4980; weights `XP_MEDIC_1/_99`, `XP_FIRSTAID`; notify fires every care tick, self.me = medic. [code]
  CharStats.h:213, C
- `xpStealth(time,enemiesAbout,seen,isMoving)` gives XP only near enemies; `xpStealthHearCheckEvent` trespass bonus; `stealthXPTooManyCooksPenalty`.
  [code] CharStats.h:215-219
- `xpLockpicking(lockLevel,success)` and `xpEngineering(time)` notify. [code] CharStats.h:221-222, C
- No `xpThieving`; thieving may grow via `xpStat_eventBased(STAT_THIEVING)`. [?]
- Lockpick chance `Character::getLockpickChance(DoorLock*)`; floor `LOCKPICK_CHANCE_MINIMUM`. [code] Character.h:394
- Callbacks usable as "what did the character do" sensors: xpFirstAid, xpStealth, xpLockpicking. [code] C
- Skill XP constants live in FCS CONSTANTS record; instance not reachable from Lua (`GlobalConstants` class RW, B 7219). [code]
- Record name of EXPERIENCE_*/XP_HIT_* in FCS CONSTANTS not verified against fcs.def. [?]
- `GlobalConstants::setup(GameData*)` loads the numbers. [code] GlobalConstants.h
- Plugin hooks on `xpTraining` / `xpMelee` would need 2 detours; version risk. [?]

## AI personality fields
- `warriorSpirit, derivedSpirit, aggression, goodness, evilness`, `STUBBOURNESS, PROFESSIONALNESS, HOLDING_POSITION, IMMEDIACY, MANLINESS,
  MURDEROUS`. [code] CharStats.h:167-171,202-208
- RW in Lua; whether they persist in the save is unknown (some may be re-read from GameData at init). [?]
- `aggression` used in Conductor/Diplo is a faction/data field, not the CharStats one. [?]

## Body parts, blood, wounds
- `MedicalSystem` holds `HealthPartStatus` per part: `flesh`, `fleshStun`, `bandaging`, `juryRigging`, `wearDamage`, `_maxHealth`, `HPMult`, flags
  fatal/collapses/selfHealing. [code] MedicalSystem.h:128-178
- `getPart[1..3]` and part fields RW in Lua. [code] B 9480-9490
- `addWound` and `applyDamage(part,dmg)` are not bound in Lua. [code] MedicalSystem.h:193,299, UnboundReference
- `getWorstDamage`, `getOverallHealthRating`, `isProbablyDying`, `scoreFirstAidNeed`. [code] MedicalSystem.h:118,222,262,264
- Blood: `blood`, `getMaxBlood`, `currentBleedRate`, `pointOfCollapseBloodloss`, `isInBloodlossTrauma`, `bloodlossUpdate`; RW in Lua. [code]
  MedicalSystem.h:200-203,212,270,297
- Race fields `bleedRate`, `healRate`, `originalBloodMin/Max`; constants `BLEED_RATE_MULTIPLIER`, `BLOOD_RECOVERY_RATE`, `BLEED_CLOT_RATE`. [code]
  RaceData.h:34-37
- `MedicalSystem.blood` read by the NPC hunger/fatigue scan (Tempo). [?] module use only

## Hunger
- `hunger`, `fed`, `isFed`, `isReallyHungry`, `isHungerKO`, `lastHungerKO`, `getHungerSpeedModifier`; RW in Lua. [code] MedicalSystem.h:196-198,214-217,259
- `pointOfNoReturn_Hunger01(mult)` is not bound in Lua. [code] MedicalSystem.h
- `CharStats::calculateHungerMult` includes load, running, machine work (`currentOperatingMachineHungerRate`). [code] CharStats.h:240,249
- `Character::foodUpdate/eatItem/wantsToEatNow/amSomeoneWhoNeedsToEatToLive/getMagicHungerSetting`. [code] Character.h:316-318,456-460
- Settings: `GameplayOptions.hungerTime`, `getStarvationTimeInHours`; constants `STARVATION_TIME_HRS`, `BED_HUNGER_RATE`, `ENCUMBRANCE_HUNGER_RATE`,
  `FED_RECOVERY_RATE_MULT`, `FOOD_QUALITY_MULT`. [code]
- Race: `hungerRate`, `specialFoods`, `canEat` (bound, B 11273). [code]
- Notify `Character::eatItem(food, inv)`; override `Inventory::getBestFoodItem(race)`. [code] C
- Direction of the `hunger` scale (falls from 300?) is unknown; probed by Tempo. [?]
- Hunger KO exists as a faint state. [code] isHungerKO

## KO, sleep, unconsciousness
- `MedicalSystem::knockout(float skill01)` 0x644200; `knockoutForceTimer(seconds)`; `startKnockoutTimer`. [code] MedicalSystem.h:209-211, B 9441-9442
- Fields `knockoutTimer`, `nextKOTime`, `unconcious`, `sub50KO`, `crippled`, `dead`. [code] MedicalSystem.h:208,285-291
- `canGetUpWakeUp` :265; `reassessCollapseMode(medic,agony)` :253; `getCollapseStage` :238 (COLLAPSE_NONE / BUT_NO_RAGDOLL / KO). [code]
- Constants `KNOCKOUT_MULT_1/_99`, `KNOCKOUT_BASE_TIME`, `TOUGHNESS_KO_POINT_MIN/MAX`. [code]
- `Character::isUnconcious` honors pretending; `isLiterallyUnconciousNotPretending`. [code] Character.h:463-465
- `ProneState`: PS_NORMAL, PS_STAYING_LOW, PS_CRIPPLED, PS_PLAYING_DEAD, PS_KO; `setProneState`. [code] Character.h:53-60,471
- `isDown`, `isItSafeToGetUp`, `isCurrentlyGettingUp`, `playerWantsMeToGetUp`. [code] Character.h
- Sleep: `setBedMode(on, UseableStuff*)`, `restedState`, `isFullyRested`, `BODYPART_HEAL_RATE_MULT_RESTING`. [code]
- Notify `MedicalSystem::knockout(skill)` fires on any KO cause incl. hunger; attacker not passed; use `lastGuyWhoDefeatedMe`. [code] C, B Character
- Leaving KO has no callback; poll `isUnconcious()`. [code] ENGINE_MAP
- Override `MedicalSystem::canGetUpWakeUp(defaultVal)` exists in the docs but does not arrive from Lua in the running game. [game] 22.11 KO-hold work
- Writing `knockoutTimer` + `unconcious` directly works as a surrender-KO; may desync from animation. [game] timer write used; desync [?]
- `knockoutForceTimer(sec)` is the engine path through collapse/ragdoll (alternative to raw flag writes). [code] B 9442; effect [?]

## Death
- `Character::declareDead` 0x7A4FA0; `isDead`; `MedicalSystem::dead`; `dropGearOnDeath(vampiric)`; `bodyDecayTimer`. [code] Character.h:406,162,257
- Notify `Character::declareDead(self)`; killer not passed. [code] C
- `lastGuyWhoDefeatedMe` (hand) is the native "who beat me". [code] Character.h:550
- Squad leader change is not death; check death by character handle. [game] project engine-traps list

## Limbs and robotics
- `LimbState` ORIGINAL / STUMP / REPLACED / CRUSHED. [code] MedicalSystem.h:14-20
- `amputate(limb, createSeveredItem, force)`, `crushLimb`: bound, callable. [code] MedicalSystem.h:124-125, B 9432
- Notify `MedicalSystem::amputate(limb, createSeveredItem, forceVector)`. [code] C
- `getLimbState` binding returns void (broken). [?] B
- `hasFreshlySeveredALimb`, `isUselessNoLimbGuy`, `getMissingArmPenaltyMult`, `hasAnArmToFightWith`, `canIkick`. [code]
- `RobotLimbs`, `setRobotLimbItem`, `_getRoboticsStatMult`. [code] MedicalSystem.h:44-74,185,219
- Cripples can be set only by FCS templates; no runtime amputate calls used. [game] design state

## Medical treatment
- `applyFirstAid(skill,equipment,frameTIME,who)` 0x64D080; `applyDoctoring`; `applyRigging`; `drainMedkit`. [code] MedicalSystem.h:250-252,298
- Lua binding of `applyFirstAid/applyDoctoring/applyRigging` has no args and returns void; do not call. [code] B 9486-9488
- `CharStats::getMaxHealAmount(equipment,bed,isRobot)`; `Character::healCompletely` (callable). [code]
- Constants `MEDIC_SPEED_MULT`, `MEDKIT_DRAIN_1/_99`, `BODYPART_HEAL_RATE_MULT`, `DEGENERATION_MULT_1/_99`; `GameplayOptions.difficultHealing`. [code]
- Healing is observable via notify `xpFirstAid` and dialogue events EV_HEALING_OTHER_*, EV_BEING_HEALED_*. [code] E EventTriggerEnum 18-21

## Environment and animals
- `gettingEaten`, `gettingAcidRain/AcidWater/AcidFeet/Gassed/Windyface/Burnt`; `getWeatherStatPenalty*`; `RaceData.weatherImmunities`. [code]
  MedicalSystem.h:243-249
- Notify `Character::_NV_gettingEaten(amount, eater)`. [code] C
- `CharacterAnimal` has its own `_NV_*` notifies (periodicUpdate, foodUpdate, setAge, giveBirth); overrides `_NV_getHPMultiplier`, `getAge*`,
  `getSmellHuntingThreshold*`. [code] C

## Combat state and targeting
- `swordStateEnum`: CHOP_WEAPON, BLOCK, REACTION_BLOCK, STARTUP_STATE, DECISION, CIRCLE_MENACINGLY, WAIT_MENACINGLY, HESITATE, STUMBLE,
  COMBAT_FINISHED. [code] E swordStateEnum
- `CombatClass::getCombatState`, `combatModeActive`, `getTimeSinceLastCombatModeInHours`, `readyToFinishCombatMode`. [code] CombatClass.h:68,137,138,165
- CharStats modes: `_defensiveMode`, `rangedMode`, `tauntMode`, `_holdPositionMode`, `passiveCombatMode`, `holdLocation`. [code] CharStats.h:156-165
- `Character::isInCombatMode(melee,ranged)`, `isLiterallyUnderMeleeAttackRightNowForSure`, `endCombatMode`, `_isEngagedWithAPlayer`. [code]
  Character.h:388,427,533,535
- `isInCombatMode` used by Gov/Self/Town in running game. [game] debug.log
- `CombatClassAI::chooseAttackTarget` 0x666760 is plugin-only (not in Lua bindings). [code] CombatClass.h:313
- `getBiggestThreat`, `whoAttacksYouOrMe(who,chance,&ret)`, `gotMoreImportantThingsToDoThanFightingYou`, `focusedTarget`, `reFocusableMode`. [code]
  CombatClass.h:220,296,297,311,315
- `AttackSlotManager` up to 5 slots (`MAX_NUM_ATTACK_SLOTS`); `hasFreeAttackSlot`/`getNumAttackSlots` not in Lua. [code] CombatClass.h:96-133
- Ranged: `RangedCombatClass::chooseNewTarget` 0x436D50, `scoreTarget(who,rangeMult)` 0x4355F0, `takeTheShotCheck`. [code]
- `Character::attackTarget(who)`, `getAttackTarget`, `getAllAttackers/Count`, `areYouGonnaGetMe`. [code] Character.h:496,532,554-556
- `attackTarget(pc)` on a leader sends the squad at the player. [game] Traces use, debug.log
- `attackingYou` 0x5C8B10, `iShotYou`, `notifyTheCampaignOfAnAttack`, `iShouldntAggravateThisTarget`: no Lua callback. [code] Character.h:497-501
- `isEnemy/isAlly(who, factorInDisguises)`; `isEnemy(who,true)` respects disguise; `getIntendedAggression`; `clearTempEnemyStatus`. [code]
  Character.h:444,541,624-626
- `Damages` {cut, blunt, pierce, extraStun, bleedMult, armourPenetration}. [code] Damages.h:18-23
- Notify `Character::_NV_hitByMeleeAttack(cutDir, damage, attacker, attack, comboID)`; melee only, crossbow shots not caught. [game] used by hit
  hook; [code] ENGINE_MAP
- Whether editing `damage` inside the notify changes real damage is unknown. [?]
- `getTotalAttackDamageFor`, `calculateDodgeChance`, `_calculateBlockChance`, `getAttackSuccessChanceSkill`,
  `calculateToughnessDamageResistanceMult`. [code] CharStats.h:179-262
- Constants `ATTACK_CHANCE_SKILL_DIFFERENCE_FACTOR`, `BASE_BLOCK_CHANCE`, `DAMAGE_RESISTANCE_MIN/MAX`; `GameplayOptions.globalDamageMultiplier`. [code]
- Attack choice: `CharStats::chooseAttack(range,reach,last,stationary)` 0x886880, override in Lua; `CombatTechniqueData`
  minSkill/maxSkill/maxEncumbrance. [code] CharStats.h:173
- Bonuses `bonusHumans/Animals/Robots/bonusRaces/bonusArmourPenetration`. [code] CharStats.h:276-281
- `Character::_startStumble`; `calculateStumbleThresholdDamageAmount`. [code]

## Flee and surrender
- `Character::isFleeing`; `CharMovement::isRunning/isRunningAway(from)` (Lua override); `separateIntoMyOwnSquad(permanent)`. [code]
  Character.h:256,385, CharMovement.h:385-386
- No `Character` surrender function in headers. [code]
- Surrender is dialogue + AI: DA_RUN_AWAY=34, DA_KNOCKOUT=58, SURRENDER_NON_HUMANS=47, DA_PLAYER_SURRENDER_MEMBER_DIFFERENT_RACE=51. [code] E DialogActionEnum
- Squad-level flight: `Blackboard:runAway()`; native "defeated squad" dialogue event EV_I_DEFEATED_SQUAD=15. [code]
- Faction run-away ratio drives the Self flee scan. [?] ARCH 22.11, not log-confirmed

## Perception and stealth
- `Character::getSensoryData` -> `SensoryData`; `seen` map hand -> `SeenSomeone`
  {lastPosition,lastSeenTime,percievedFaction,percievedSlave,FOVScore,canSee,canHear,alarmState,type}. [code] SensoryData.h:40-60,115
- `SenseType` bits: SENSE_ENEMY, SENSE_KO, SENSE_DEAD, SENSE_SLAVE, SENSE_ESCAPED_SLAVE, SENSE_PLAYER, SENSE_CRAWLING, SENSE_CARRIED. [code]
  SensoryData.h:18-36
- Queries `canISeeThisGuy`, `canIHearThisGuy`, `amIAwareOfThisGuy(who,needToSeeOrHear)`, `getLastKnownPositionOf`, `getDataFor`,
  `getVisionRange(inTown)`. [code] SensoryData.h:112-124
- Threat fields `totalThreatLevelPersonal/Allies`, `numEnemies`, `numNeutrals`, `nearestEnemy`; `noticeThisPerson`, `assessCrimes`,
  `assessKidnapping`, `notifyCriminalThreat`. [code]
- `Character::getLightLevel`, `getPerceptionMult`, `lineOfSightCheck`, `getCurrentNoiseRange`, `stealthMode`, `whoSeesMeSneaking`,
  `notifyICanSeeYouSneaking`. [code] Character.h:185,251-254,296
- Race field `visionMultiplier`. [code] RaceData.h
- Lua: bound (B 12281, 12213); `SpottingPeopleMgr` internals not exposed. [code]
- No Lua callback for `noticeThisPerson`, `assessCrimes`. [code] C

## Theft, fencing, kidnap, disguise
- `ImStealingDoYouNotice(stealFrom,item)` 0x7935B0; `getStealingSuccessChance` (no victimOut in Lua); `getFencingSuccessChance`. [code] Character.h:260-269
- `stolenGoodsDetectionCheck`, `sellingUniformDetectionCheck`, `smugglingTradeCheck`, `isItOkForMeToLoot`. [code] Character.h:258-267
- Notify `_NV_ImStealingDoYouNotice` (= thief checks if noticed), `_NV_smugglingTradeCheck`, `Item::_NV_notifyTheftFrom(victim)` (= theft fact). [code] C
- Overrides: `Character::_NV_isItOkForMeToLoot`, `getFencingSuccessChance`, `Platoon::iBuyStolenGoods`, `Platoon::iBuyIllegalGoods`,
  `InventoryItemBase::getValueSingle`. [code] C
- `getStealthKOChance` 0x883B40, `getKidnappingChance`, `getKidnappingEscapeChance_skill/_strength`; callable only. [code] Character.h:390-394
- Disguise: `wearingUniformOf(f)`, `DisguiseGUIFeedback`, `SensoryData::disguiseMods`. [code]

## Bounty (character level)
- `Character.crimes: BountyManager`; `bounties` map Faction* -> `Bounty` {amount, crimes bitmask, bountyHasBeenClaimedOnce,
  bountyAssignmentStartedTime}. [code] Character.h:209, Bounty.h:28-40
- `CrimeEnum`: 1 ENSLAVING, 2 LOCKPICKING, 3 STEALING, 4 MURDER, 5 ASSAULT, 6 ASSAULT_VIP, 7 SLAVE_FREEING, 8 SMUGGLING, 9 TERRORISM. [code] Bounty.h:6-26
- `CrimeEnum` continued: 10 LOOTING, 11 TRESSPASSING, 12 ESCAPE_PRISON, 13 FENCING, 14 FARM_EATING, 15 KIDNAPPING, 16 UNIFORM_THEFT. [code] Bounty.h:6-26
- Flow: witness -> notify `BountyManager::notifyCrimeWitnessed(faction,againstWho,expiry,crimeType)` -> `assignBountyForCrimes(enforcer)`. [code] C,
  BountyManager.h
- Static `getBountyForCrime(c)` 0x8508B0; `getBountyExpirationTime`; `getPrisonSentenceInHours`. [code] BountyManager.h:56,96-98
- Read: `getActualBounty(f)` 0x852AF0, `getTotalBounty`, `getPercievedBounty(whosLooking)` 0x852A40, `_getBountyFaction`, `_getHighestBountyFaction`,
  `getBountyRecognitionThreshold`. [code]
- Write: `unfairAddToBounty(enforcer,amount)` 0x852890, `assignBountyForCrimes`, `setCrime(crime,against,hand)`; clear: `clearBounty(enforcer)`. [code]
- Payment/pardon via dialogue DA_PAY_BOUNTY / DA_CLEAR_BOUNTY; `notifyPlayerClaimBounty`; `hasAccessPass/giveAccessPass`. [code] Dialogue.h
- Prison: `notifyStartPrisonSentence(law)`, fields `prisonSentenceBeganTime/ToServe`, `committingCrime`, `crimeAgainstFaction`. [code] BountyManager.h:83-92
- FCS data has no per-crime amounts; only CHARACTER "bounty amount/fuzz/chance", "assigns bounties", FACTION "offers bounties", CONSTANTS prison
  time. [game] gamedata.base read via kmod
- No override on bounty accrual; only top-up with `unfairAddToBounty` after the engine assigns. [code] C
- Weighting helpers: `isLawEnforcement()`, `canAssignBounties()`, `isUnique()`, `isATrader()`. [code] Character.h:188,189,197,383
- Outlaws module tops up engine bounty by crime price x victim weight x recidivism after notifyCrimeWitnessed. [game] KMM_Outlaws, debug.log
- Unverified: self.me in the callback is the criminal; callback before/after accrual; `unfairAddToBounty` resets expiry; hand:toString stability
  across sessions. [?]
- Lua cannot iterate the `bounties` map keyed by Faction*; not used. [?]

## Capture, chains, slavery (character level)
- `setChainedMode(on, owner)` 0x32E0E0; `isChained`; `slaveOwner`; `changeSlaveOwner(newOwner)`; `isSlave() -> SlaveStateEnum`. [code] Character.h:594-604
- `SlaveStateEnum`: NOT_SLAVE 0, IS_SLAVE 1, ESCAPING_SLAVE 2, EX_SLAVE 3. [code] E 1016
- `isMySlave`, `isMyFactionsSlave`, `setSlaveAIJob`, `runSlaveAnim/endSlaveAnim`, `getMySlaveOwner`, `CharacterHuman::shaveHead`. [code]
- Prison: `setPrisonMode(on, UseableStuff*)` (no callback), `inSomething` IN_NOTHING/IN_BED/IN_PRISON, `isPrisonerFreeToGo`, `isKidnapped`. [code]
  Character.h:124-129,461,540,590-592
- Carry: `pickupObject`, `getPickedUp`, `isBeingCarried`, `dropCarriedObject`; notify exists for pickup/getPickedUp. [code] Character.h:611-621, C
- Notify `setChainedMode(on, ownerHandle)` and `changeSlaveOwner(newOwnerHandle)`; Nemesis treats setChainedMode as "freed". [game] KMM_Nemesis, KMM_Conductor
- Dialogue conditions: DC_IS_SLAVE=59, DC_IS_ESCAPED_SLAVE=62, DC_WEARING_LOCKED_SHACKLES=64, DC_IS_IN_LOCKED_CAGE=63, DC_IMPRISONED_BY_TARGET=7. [code] E
- Dialogue actions: DA_TAG_ESCAPED_SLAVE=25, DA_FREE_TARGET_SLAVE=26, DA_REMOVE_SLAVE_STATUS=53, DA_ENSLAVE_TARGETS_CARRIED_PERSON=40. [code] E
- Events: EV_BOUGHT_ME_FROM_SLAVERY=51, EV_SLAVE_ESCAPE_OPPORTUNITY_*=54-55. [code] E
- `PRISON_TIME_MULT` constant. [code]

## Memory tags
- `CharacterPerceptionTags_ShortTerm`: ST_NONE=0, ST_INTRUDER=1, ST_AGGRESSOR=2, ST_TEMPORARY_ALLY=3, ST_TEMPORARY_ENEMY=4, ST_PRISONER=5,
  ST_HAS_BEEN_LOOTED=6, ST_CRIMINAL=7. [code] Character.h:75-85
- `CharacterPerceptionTags_LongTerm`: LT_NONE=0, LT_MY_INTRUDER=1, LT_MY_LIFESAVER=2, LT_FREED_ME=3, LT_STOLE_FROM_ME=4, LT_MY_CAPTOR=5. [code]
  Character.h:87-101
- LT continued: LT_FRIENDLY_AQUAINTANCE=6, LT_DEFEATED_MY_SQUAD_ONCE=7, LT_SQUAD_LOST_TO_ME_ONCE=8, LT_KILLED_MY_FRIEND=9, LT_I_SCREWED_THIS_GUY=10.
  [code] Character.h:87-101
- `rememberCharacter(who, ST)` 0x673D20 / `(who, LT)` 0x6732A0; `getCharacterMemoryTag(who, LT)` 0x6745F0 / `(who, ST)` 0x6781E0. [code] Character.h:543-546
- Lua overload numbering: `rememberCharacter[1]`=ST, `[2]`=LT; `getCharacterMemoryTag[1]`=LT, `[2]`=ST (mirrored). [code] B 3734-3735, 3751-3752
- Both overloads take (Character, integer) in Lua, so the type cannot select one. [code] B
- If `[1]` wins, `rememberCharacter(pc, LT_x)` writes ST with the same number (LT 7 -> ST_CRIMINAL, LT 5 -> ST_PRISONER, LT 3 -> ST_TEMPORARY_ALLY,
  LT 2 -> ST_AGGRESSOR). [?]
- Nemesis writes tags through `rememberCharacter(pc, LT_*)` wrapped in a probe call; which tag lands is checked by reading the save. [game]
  KMM_Nemesis N.remember
- Reliable write alternatives: plugin call to 0x6732A0, or an FCS dialogue line with DA_REMEMBER_CHARACTER=19. [?]
- `conglomerateTagsFor(who)` bit mask; `haveMetBefore`; `lastSeenInHoursAgo`; `_myMemory: CharacterMemory*`; `getIDForMemoryTagging`. [code]
  Character.h:538-549
- Engine verdicts from memory: `ILoveThisGuyBecauseOfStuffThatHappened`, `IHateThisGuy...`, `shouldIHelpThisGuy`, `shouldIScrewThisGuyOver`,
  `getRoughLevel`. [code] Character.h:395-399
- Dialogue conditions reading memory: DC_I_LOVE_THIS_GUY=52, DC_I_HATE_THIS_GUY=53, DC_I_SHOULD_SCREW_THIS_GUY_OVER=54, DC_I_SHOULD_HELP_THIS_GUY=55. [code] E
- More conditions: DC_HAS_TAG=23, DC_MET_TARGET_BEFORE=20, DC_TARGET_LAST_SEEN_X_HOURS_AGO=18; actions DA_FLAG_TEMP_ALLY=20, DA_FLAG_TEMP_ENEMY=21. [code] E
- Whether the engine sets LT_* tags itself (without our writes) is not confirmed; check saved character memory with the save reader. [?]
- Squad-level memory: `ActivePlatoon::getMemory()` -> CharacterMemory. [code] Platoon.h:213

## Identity across loads
- `RootObject:getInstanceID()` -> {uid, baseIndex, modIndex, modified}; the only persistent instance id; same value as `GameSaveState.instanceID`.
  [code] B 7893, 11799
- `hand`: toString/fromString/getCharacter/getPlatoon/isValid/isNull; engine persists via `GameData:storeHandle/getHandle`. [code] B 7408
- Stability of `hand:toString()` across sessions is unconfirmed. [?]
- `GameData.stringID`: for unique NPCs = identity; for random bandits = shared template. [code] B 6652
- Find a loaded character: `getGameWorld():getCharacterUpdateList()` or `getCharactersWithinSphere`. Unloaded characters cannot be found or edited.
  [code] B 7054-7056, docs
- `_NV_loadFromSerialisePostCreationStage(self, saveState)` gives `saveState.instanceID` at load. [code] C
- Character creation/load callbacks: `_NV_init`, `_NV_loadFromSerialise`, `_NV_serialise`; no unload callback. [code] C

## Speech
- `say`, `say_WithARepeatLimiter`, `sayALine(line,force)` (bubble only), `sendDialogEvent(target, EventTriggerEnum)`, `sendDialogEventOverride`.
  [code] Character.h:359-361,484-486
- `sendDialogEvent` runs the vanilla dialogue branch (localized text from game data). [code] B 3321
- `dialogue: Dialogue*`, `hasDialogue`, `willTalkToEnemies`, `canSpeakNormally`. [code]
- Notify `Character::_NV_say(message)`; `return false` mutes later handlers (do not use as a detector). [code] C
- Override `Dialogue::_checkCondition(cond,cmp,val,target,convTarget,defaultVal) -> boolean`; also `startConversation`, `startPlayerConversation`,
  `sendEvent`. [code] C
- Dynamic text: `Dialogue:say(text,line)` overload, `DialogueWindow:setNPCText`, `npcReplyText` RW. [code] B 5453, 5551, 5376
- Lua from dialogue only via FCS LUA_SCRIPT (itemType 322) with globals currentDialogue, currentDialogueLine. [code] DialogueScriptingBridge
- Cyrillic in say/names not verified with the game font; game text is English only. [?]
- Nemesis uses `sayALine` with delay. [game] KMM_Nemesis

## Races and age
- `RaceData`: runSpeedMin/MaxSkill, healRate, bleedRate, hungerRate, visionMultiplier, swimSpeed, walkSpeed, robot, vampiric, extraAttackSlots,
  firstAidSkill, statMods, weatherImmunities, specialFoods. [code] RaceData.h:15-64
- `getStatMod(stat)` 0x65CE70, `canEat`, `isRelatedRace`; fields RW in Lua. [code] B 11273
- `RaceData` is one object per race: a write changes every member. [code] RaceData ownership; effect [?]
- Race differences should be set in FCS data, not at runtime. [?] design
- Age: `getAge/getAge0to1/setAge`; animals `lifespanInDays`, `age`; appearance affects gameplay only via `isFemale`, `isHeadShaven`. [code]
  Character.h:511-522
- `getRace` used by Self/Traces checks. [game] debug.log

## Movement
- `CharStats.moveSpeed`, `athleticsMultiplier`, `encumbranceMult`, `getMaxRunSpeed`, `calculateMaxStealthSpeed`, `calculateSwimSpeed`. [code]
  CharStats.h:29,233-261
- `CharMovement::setMaxSpeed/getMaxSpeed/getCurrentSpeed/setDesiredSpeed`; `getMovementSpeedInjuryMultiplier`. [code] CharMovement.h:155-168,
  MedicalSystem.h:240
- Writing `moveSpeed` is used for fatigue in Tempo. [?] module use only

## Callback inventory (character domain)
- Notify: `Character::declareDead`, `_NV_select/_NV_unselect`, `_NV_say`, `pickupObject`, `getPickedUp`, `_NV_takeMoney`, `eatItem`,
  `_NV_hitByMeleeAttack`. [code] C
- Notify: `_NV_gettingEaten`, `_NV_setStandingOrder`, `_NV_setFaction`, `_NV_equipItem/_NV_unequipItem`, `_NV_ImStealingDoYouNotice`,
  `_NV_smugglingTradeCheck`. [code] C
- Notify: `_NV_init`, `addGoal`, `addJob`, `addOrder`, `removeJob`, `changeSlaveOwner`, `setChainedMode`, `_NV_serialise`, `_NV_loadFromSerialise*`. [code] C
- Notify CharStats: `xpRunning`, `xpFirstAid`, `xpStealth`, `xpToughness_*`, `xpEngineering`, `xpLockpicking`, `xpStat_eventBased`, `xpDodgeEvent`,
  `setHoldLocation`, `clearHoldLocation`. [code] C
- Notify other: `MedicalSystem::knockout`, `MedicalSystem::amputate`, `BountyManager::notifyCrimeWitnessed`,
  `Dialogue::say/_doActions/endDialogue/stopEvent`. [code] C
- Override: `CharStats::getStat`, `CharStats::chooseAttack`, `MedicalSystem::canGetUpWakeUp`, `Character::_NV_isItOkForMeToLoot`,
  `getFencingSuccessChance`. [code] C
- Override: `CharMovement::isRunning/isRunningAway`, `Inventory::getBestFoodItem`, `Platoon::iBuyStolenGoods/iBuyIllegalGoods`,
  `Dialogue::_checkCondition/startConversation/sendEvent`. [code] C
- No callback (plugin hook only): xpMelee, xpGeneral, xpTraining, xpMassCombat, xpStat_timeBased, attackingYou, iShotYou, rememberCharacter,
  setPrisonMode. [code] C
- No callback (plugin hook only): applyFirstAid, chooseAttackTarget, noticeThisPerson, assessCrimes. [code] C
- Events not available as callbacks: who-killed-whom (use `lastGuyWhoDefeatedMe`), mercy, unload, cage/stocks, crossbow shot, end of KO. [code] ENGINE_MAP
- Recruit: `PlayerInterface::recruit(character,isEditor)`; leaving squad: `ActivePlatoon::_NV_removeObject`. [code] C
- Money: `Character::_NV_takeMoney(amount)` fires on any change (noisy). [code] C
- First faction encounter: `PlayerInterface::encounterFaction(faction)`, once per faction. [code] C

## Not to do
- Do not write `RaceData` fields at runtime. [?] changes the whole race
- Do not call `applyFirstAid` / `getLimbState` from Lua. [code] bindings have no args / void
- Do not hook `chooseAttackTarget` when `attackTarget(pc)` suffices. [?] cost
- Native calls on Steam 1.0.65 may be offset from the headers (GOG addresses, ~+0x4B0 shift); trust only with a log trace. [game] project engine-traps list

## Used by
- KMM_Tempo: `CharStats.moveSpeed`, `calculateHungerMult`, `MedicalSystem.hunger/fed/blood`, `Character::eatItem` notify.
- KMM_Self: flee scan (`Blackboard:runAway`, run away ratio), KO write (`knockoutTimer`, `unconcious`), `isInCombatMode`.
- KMM_Native: `canGetUpWakeUp` KO hold hook, `rememberCharacter` LT writer (0x6732A0, if present).
- KMM_Nemesis: `xpFirstAid`, `xpLockpicking`, `setChainedMode`, `rememberCharacter`, `sayALine`, hit hook.
- KMM_Conductor: hit_hook (`_NV_hitByMeleeAttack`), `declareDead`, `setChainedMode`, `isDead`.
- KMM_Outlaws: `notifyCrimeWitnessed`, `unfairAddToBounty`, `getActualBounty`, `getTotalBounty`.
- KMM_Traces: `attackTarget`, `getMySlaveOwner`, `isSlave`, `getRace`, bounty polling.
- KMM_Deeds: `notifyCrimeWitnessed` as witness source.
- KMM_Veterans: cripples via FCS templates only.
- KMM_Gov, KMM_Town: `isInCombatMode`.

## Conflicts
- Claim A (people.md header): no call in this domain was ever seen in a live game log. Claim B (ENGINE_MAP, ARCH): `_NV_hitByMeleeAttack` fires in
  game (hit hook). Evidence supports B; A is stale.
- Claim A (people.md lever 7): override `canGetUpWakeUp` from Lua for prisoner hold. Claim B (ARCH 22.11): the Lua override does not arrive; a
  KMM_Native hook is used. Evidence supports B [game].
- Claim A (people.md): LT overload `[2]`=LT for `rememberCharacter`. Claim B (ENGINE_MAP): "two overloads ST/LT" without order. B 3734-3735 shows
  [1]=ST, [2]=LT. A is confirmed [code]; which one Lua dispatches to remains [?].
- Claim A (CallbacksReference line numbers cited in old docs, e.g. C:696 isItOkForMeToLoot, C:699 getStat): Claim B (current CallbacksReference):
  `_NV_isItOkForMeToLoot` is at line 741. Old line cites are stale; symbol names are authoritative.
- Claim A (people.md): bounty accrual cannot be intercepted. Claim B (ai_squads): `Bounty::_CONSTRUCTOR` override exists (C 778). Both hold; no
  accrual override.
