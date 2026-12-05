-- KMM_Nemesis - the world's memory of the player (2026-11-14, "living spark"). Whom the player beat and left alive (or who fled the fight)
-- may come back: with a nickname given by that meeting, a growing gang and a personal grudge - he follows the player from region
-- to region. An avenger may swear for a killed chief. At a meeting the chief says a line to the player about the place and the deed (Character:say).
-- One whom the player puts down again and again leaves alive - grows ("Twice-Spared"); killed for good - the rumour "The Nameless finished off ...".
-- Structure: on top of KMM_Outlaws (names, the core's native bounty, spawn near the player through KMM_Traces, death/prison/rumours are already there).
-- Here only: counting the player's blows (conductor hook Character::_NV_hitByMeleeAttack -> KMM_Nemesis.on_player_hit), the fight outcome
-- (isDead / isDown through pcall), birth of a rival (a wanted record with field pg), pursuit, lines, events.
-- State: S.ext.nemesis + field pg of the wanted record (conductor save). Log: C:/KenshiModMap/logs/nemesis.log.
-- All under pcall; an error switches the module off until restart. Kenshi Lua 5.1; everything - fields of the table N (local limit).
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local TAG = "[KMM_Nemesis] "
local N = { off = false, cand = {}, last = -1000, nlog = 0, said = {} }

N.DEF = {
  enabled = true,
  tick_s = 3,
  linger_s = 75,          -- this many seconds without new player blows = the fight with this NPC is over
  near_r = 5000,          -- closer - the character is loaded, isDead/isDown can be asked
  max_wait_s = 900,       -- we wait for a prone one no longer than this (got up / the player left / finished off)
  min_hits = 2,
  rival_p_spared = 0.35,  -- put down by the player and left alive
  rival_p_fled = 0.12,    -- left the fight on his feet (the player did not go down)
  rival_p_beat = 0.25,    -- REVERSE MEMORY: a player character went down, the winner (vanilla Character.lastGuyWhoDefeatedMe) stood - he remembered the player
  first_rival_p = 1.0,    -- while there were no rivals (born=0): the chance for spared/beat is not below this - the first meeting is visible within an ordinary session
  beat_win_r = 2500,      -- the winner is alive and not farther from the downed player character (the field keeps the last winner)
  beat_scan_s = 3,        -- the "one of ours got up/went down" poll no more often than
  weak_max_rivals = 1,    -- the player is poor and weak (N.worth): no more live rivals than (a defeat spiral)
  weak_rival_mult = 0.5,  -- and the chance of a new rival x
  avenger_p = 0.3,        -- a chief/named one killed -> an avenger
  leader_mult = 2.0,
  max_rivals = 4,         -- live rivals at once
  cooldown_days = 3,      -- no more than one new rival per N days
  follow_p = 0.5,         -- per game day the rival moves to the player's region
  grow_days = 12,         -- every N days the rival grows by a tier (up to 3)
  grow_band_step = 0.15, grow_band_floor = 0.4,   -- ACTOR: grow_days x max(floor, 1 - step x (band - 2)) when the warband band is above 2
  bounty_day = 120,
  say_delay_s = 6,
  log_max = 1000,          -- lines, townspeople, events over a long session; session report markers must not be crowded out
    -- DEBTORS: whom the player healed (>= heal_need since first aid) or freed from chains - repay the debt
  debts = true,
  heal_need = 20,          -- seconds of healing a stranger (CharStats::xpFirstAid, time - fractions of a second per call)
  lockpick_window = 25,    -- the chains came off within these seconds after the player's successful lockpick = he freed him
  max_debts = 8,
  help_cd_days = 4,        -- no more than one help per N days
  help_min_days = 1,       -- the debt matures
  word_days = 18,          -- no fight happened - the debtor spreads good word (his faction's attitude to the player)
  word_rel = 6,
    -- NAMED HUNTERS: each law enforcement faction has its own hunter of the player's head; he returns with a new hunt,
    -- remembers where he was beaten (and comes stronger), when killed - a successor takes the contract
  hunters = true,
    -- NPC brain: growth from victories over other NPCs (see N.on_npc_hit)
  npc_brain = true, npc_track_max = 64, npc_linger_s = 5, npc_forget_s = 90, npc_name_wins = 3, npc_rank2 = 8, npc_rank3 = 15,
  npc_max = 60, npc_bounty = 400, npc_rival_mult = 1.0,
  leaders = true,          -- the player killed/chained a town leader from the conductor pairs -> succession crisis, rumour, neighbours' reactions
  banter = true,           -- one of the player's squad briefly comments on the deed (Character:say), no more often than banter_gap_s
  banter_p = 0.6,
  banter_gap_s = 240,
  banter_delay_s = 9,
  traits = true,           -- CHARACTERS: some of ours have a trait (from the name, stable without a save); on an event the one whose trait fits answers first
  trait_p = 0.75,
    -- SQUAD LINES ABOUT THE WORLD: the place of a recent fight from the conductor chronicle, hunger of ours (vanilla MedicalSystem.hunger, KMM_Tempo scale),
    -- empty counters / the siege of the town where the squad stands (KMM_Stock). Once per event/town-day; no more often than amb_gap_s
  ambient = true,
  amb_gap_s = 600,
  amb_after_banter_s = 90,
  amb_site_r = 3000,
  amb_site_days = 3,
  amb_hungry = 0.3,        -- share of the hunger_full scale: below (at hunger_dir = -1) - hungry
  amb_stock_low = 0.2,
    -- SQUAD SCARS: one of ours lay unconscious (vanilla isDown) - on getting up he drops a word; after scar_days he recalls the place (the nearest town)
  night = true,            -- NIGHT ON THE ROAD: outside a town at night hours (hour = game hours mod 24) - a short line once per night
  night_from = 22,
  night_to = 4,
  scars = true,
  scar_up_p = 0.5,
  scar_days = 1,
  scar_max = 12,
    -- CAPTIVES: one chained near the player who broke free not by the player's lockpick (escape, rescued by his own) - a rival "escaped"
  captives = true,
  max_captives = 10,
  captive_r = 1500,        -- chained within this radius of the player = the player
  escape_p = 0.8,
    -- THEY COME FOR THEIR OWN: a captive still in chains after rescue_after_h game hours - his faction sometimes sends a squad to the player
  warlords = true,         -- spared warlord_met times - raises a sleeping warlord from a share of his gang (the conductor model)
  warlord_met = 3,
    -- MERCENARY RIVALS: the player became noticeable (there is a rival or a nickname) - a named mercenary company goes along the same roads:
    -- sometimes takes the bounty on the player's rival before him, once in a few days crosses paths with him (the captain comments on the deed)
  company = true,
  co_factions = { "Mercenary Guild", "Adventurers Guild" },
  co_steal_p = 0.04,       -- per day per player rival
  co_meet_days = 5,
  co_meet_p = 0.35,
  titles = true,           -- PLAYER NICKNAME: the world calls him by his deeds (a rumour on change, in event texts and by townspeople)
  rescue = true,
  rescue_after_h = 6,
  rescue_p = 0.5,
  rescue_cd_days = 3,
    -- THE TOWN REMEMBERS: the player in a town near the place of his deed - a townsman nearby speaks of it (once per deed)
  town_talk = true,
  talk_gap_s = 120,
  talk_r = 4000,           -- the deed was not farther from the player
  talk_speaker_r = 700,
  talk_min_days = 0.5,     -- the news must spread
  talk_max_days = 40,
  max_deeds = 20,
    -- THE TOWN GREETS: the player entered a town - a resident of the owner faction (KMM_Gov snapshot) speaks by the state of affairs: the player's nickname,
    -- change of owner (conductor chronicle), unrest and population loss (town_mood), the owner's attitude to the player (conductor model)
    -- THE TRADER SPEAKS OF THE MARKET: the trade window is open (ForgottenGUI::showTradeWindow) - the trader drops a line about the town store
    -- (KMM_Stock: siege, deficit of food/metal/weapons, surplus) and the price (price_mult_town). Once a day per trader; silent when all is usual
  shop_talk = true,
  shop_gap_s = 45,
  shop_low = 0.2,
  shop_glut = 1.3,
  shop_dear = 1.25,
  shop_more = true,   -- lines on the other store categories too (deficit of med/armor/drugs/lux/scrap, surplus of non-food); false = only the old ones
    -- CHRONICLE IN THE JOURNAL: major world events from the conductor chronicle (town capture, revolt, succession, treaties, hunger, base raid)
    -- -> the messages tab of the management window (ManagementScreen.getSingleton():addMessage, ENGINE_FINDINGS). One per chron_gap_s, queue <= chron_queue
  chronicle = true,
  chron_gap_s = 15,
  chron_queue = 12,
  chron_owner = "Chronicle",
  chron_near_r = 5000,     -- far news is carried by KMM_Rumors (with the road delay); into the journal at once - only what is near or about the player
  greet = true,
  greet_delay_s = 25,
  greet_cd_days = 1.5,
  greet_owner_days = 10,
  mourn_days = 5,          -- MOURNING: a town leader was killed/chained recently - a resident speaks of him on entry (before other topics)
  greet_unrest = 0.6,
  greet_pop = 0.6,
  greet_cold = -20,
  greet_warm = 40,
  legend_min = 6,          -- LEGEND: with a nickname and >= N deeds (nickname counters) a town resident retells them as a tale once per town
  intel = true,            -- INFORMANTS: there is a debtor and a live rival - a townsman passes the news where the rival was seen
  intel_gap_days = 2,
  hunter_max_bonus = 1,    -- + hunter tier after a defeat by the player
    -- CORE DEEDS (Q3): bus KMM_Deeds (type="deed" from FactionRelations::affectRelations). A faction helped the player - the helper nearby
    -- remembers him (LT_FRIENDLY_AQUAINTANCE through the plugin) and says: the debt to the player is closed or now the player owes.
    -- The player hit/rescued the town's owner faction - a record in X.deeds: it will be said by town_talk and greet (once per deed)
  deeds = true,
  aid_r = 3000,            -- the helper is looked for in the KMM_Gov snapshot no farther from the player
  owe_days = 18,           -- the player's debt to a faction is forgotten
  vanilla_lines = true,    -- a vanilla line (Character:sendDialogEvent) where the cause matches; did not fire - our string
  vanilla_fail_max = 3,    -- this many call errors - after that only our strings
    -- Y5 ASSESSMENT AT A MEETING: coming up to the player, the rival's chief compares the VISIBLE strength of the player's squad (StateBroadcastData.apparentStrength
    -- of ours he sees and who are on their feet; spirit broken - Blackboard.moraleIsBroken) with his own (the chief's actualStrength x squad size):
    -- weaker - attacks (hunt package S3), stronger - leaves (package "wander", the vanilla line of giving up the chase), between - threatens and
    -- reconsiders through appr_parley_s. Only reading core fields; not read/did not come up - as before (hunt package)
  appraise = true,
  appr_r = 2000,           -- the chief closer than this to his own of the player - assesses (scale of units ?)
  appr_seen_r = 3500,      -- the player's own farther from the chief do not enter the assessment
  appr_max_s = 600,        -- did not come up/saw nobody within this time - fallback
  appr_attack = 0.8,       -- the player's visible strength / the gang's strength below - attacks
  appr_flee = 1.6,         -- above - leaves
  appr_parley_s = 30,
  appr_broken = 0.5,       -- the spirit of the player's squad is broken: visible strength x
  appr_regroup_days = 2,   -- a departed permanent rival picks up the trail again (hunt package)
  appr_withdraw_days = 2,  -- withdrawal window: within it a repeat withdrawal of the same rival gives no new event, KMM_Nemesis.withdrew_recent = true
    -- CONTEMPT: the player's squad is weaker (ratio < appr_attack) and has nothing to take (N.worth: core money, price of worn and carried items,
    -- core bounty, deed nickname, headcount, skill) - the rival does not attack for loot: package "wander", a line, regroup after
    -- appr_regroup_days, at the next meeting the assessment again. Got rich / became famous - the same assessment gives an assault. An avenger does not despise.
  appr_contempt = true,
  appr_contempt_days = 2,  -- window: a repeat contempt of the same rival without a new event
  worth_money = 1000,      -- the player's money (Ownerships:getMoney) no more than
  worth_gear = 2500,       -- total price of own items (InventoryItemBase:getValueAll) no more than
  worth_bounty = 0,        -- core bounty (CrimeManager:getTotalBounty) no more than
  worth_squad = 2,         -- live own members no more than
  worth_skill = 25,        -- mean overall skill (CharStats:getOverallSkillLevel_0_100) no higher; not readable - not counted
  worth_ttl_s = 10,        -- wealth assessment cache, real seconds
  worth_item_guess = 500,  -- price of an item if neither getValueAll nor getValueSingle is readable (marker "worth: item value fallback=guess")
  chron_type_day = 2,      -- CHRONICLE: events of one "near" type into the journal per game day no more than
  generic_rx = "bandit|thug|guard|soldier|hungry|starving|dust|raider|ninja|samurai|recruit|mercenary|slaver|hunter|warrior|cannibal|" ..
               "fogman|skeleton|drifter|outlaw|scout|sentry|paladin|knight|trader|worker|peasant|farmer|vagrant|thief|pirate|nomad|" ..
               "leader|boss|captain|sergeant|grunt|thrall|member|militia|patrol",
}
N.EPI = {
  spared = { "Who Got Up", "the Unbroken", "Grudgebearer", "Sandscar" },
  fled   = { "Lastlaugh", "the Runner", "Long-Memory" },
  beat   = { "the Boot", "Knuckles", "the Lesson", "Dustmaker" },
  again  = { "Twice-Spared", "the Stubborn", "Who Keeps Coming" },
  escaped = { "Chainbreaker", "Who Slipped the Collar", "the Uncaged" },
}
N.SAY = {
  spared = { "You left me in the dirt near %s. I didn't stay there.", "Remember %s? I do. Every night.", "%s. You should have finished it." },
  fled   = { "I ran at %s. I'm done running.", "You chased me off at %s. Now I've brought friends." },
  beat   = { "Back for more? I left you in the sand at %s.", "You again. %s wasn't lesson enough?", "I remember you. Face down at %s." },
  avenger = { "%s was mine to bury. You put him there.", "You killed %s. I came to collect.", "They still talk about %s. Nobody will talk about you." },
  again  = { "Again? You keep leaving me alive. Mistake.", "%s, and now this. Third time ends it." },
}
N.SAY.escaped = { "You put me in chains near %s. Chains break.", "%s. I still feel the collar.", "Remember the cage at %s? I got out." }
N.TALK = {
  debt_made_healed = { "Heard you patched up %s around here. Decent of you.", "%s says you stopped the bleeding. Not many would.", "You are the one who helped %s. People noticed." },
  debt_made_freed = { "You cut %s loose. Some here liked that. Some did not.", "%s walks free because of you. Word gets around.", "Breaking chains, now? %s told everyone." },
  nemesis_born_spared = { "%s still talks about you. Watch your back.", "You left %s alive. He did not take it as a kindness.", "%s asks about you in every bar." },
  nemesis_born_beat = { "%s laughs about you in every bar. Says you went down easy.", "%s beat you once and tells everyone.", "If you want your pride back, %s has it." },
  nemesis_born_fled = { "%s ran from you. He is not running anymore.", "%s is telling everyone how he got away from you.", "They say %s is gathering men. Because of you." },
  nemesis_born_avenger = { "%s swore an oath over a grave. Your name was in it.", "A man called %s is looking for you. Not to talk.", "Someone you killed had a friend. %s." },
  nemesis_born_escaped = { "%s got out of your chains. Folk here saw it.", "%s laughs about your locks.", "You lost a prisoner, I hear. %s." },
  nemesis_hunter_beaten = { "You put down %s. The hunters drink elsewhere now.", "%s limped through here, cursing you.", "%s will be back. Hunters always come back." },
  leader_fell = { "%s is gone because of you. Nobody here forgets that.", "So you are the one. %s. Things are different now.", "Since %s fell, everyone is nervous. Thanks for that." },
    -- core deeds (KMM_Deeds): %s - faction name
  deed_killed = { "You killed %s folk around here. People have not forgotten.", "Blood of %s near here. They say it was you.", "%s buried their own because of you." },
  deed_executed = { "You executed a prisoner of %s. Nobody here forgets that.", "They say you cut down a %s captive in cold blood." },
  deed_captured = { "You dragged %s people off in chains. Word got here first.", "Folk say you took prisoners from %s near here." },
  deed_defeated = { "You beat %s fighters bloody near here. They are still limping.", "%s got a beating from you. People noticed." },
  deed_defended = { "You fought for %s around here. Some folk are grateful.", "They say you beat off the enemies of %s. Good work." },
  deed_ingrate = { "%s helped you once, and you paid them back with blood.", "Folk remember: %s stood by you, and you turned on them." },
  deed_owed = { "Heard %s pulled you out of a bad fight. You owe them.", "%s stood by you, I hear. Do not forget it." },
}
N.DEED_G = { killed = "killed", executed = "executed", captured = "captured", defeated = "defeated",
             aided = "defended", killed_enemy = "defended", defeated_enemy = "defended" }   -- core deed kind -> town line key
N.EV = { EV_I_SEE_NEUTRAL_SQUAD = 3, EV_LAUNCH_ATTACK = 16, EV_BOUNTY_SPOTTED = 44, EV_KIDNAPPING_MY_ALLY = 58, EV_GIVE_UP_CHASE = 60,
         EV_I_SEE_ENEMY_PLAYER = 66 }   -- EnumsReference EventTriggerEnum (verified in code)
N.SAY.appr_parley = { "Count your blades, Nameless. I am counting mine.", "Not here. Not yet. But I see you.", "Walk on. While I let you." }
N.SAY.appr_attack = { "Enough talk. Take them!", "They are breaking. Now!", "Look at them. Finish it." }
N.SAY.appr_contempt = { "Nothing on you worth the sweat. Walk.", "Look at you. Come back when you're worth robbing.", "Not worth the blade. Go on, crawl." }
N.SAY.appr_withdraw = { "Too many of you. Another day.", "Not today. I can wait.", "You got lucky. I know where you sleep." }
N.SAY.rescue = { "Where is %s? We know you took him.", "We came for %s. Hand him over or bleed.", "%s is one of ours. Nobody keeps him." }
N.TITLES = {   -- counter, threshold, nickname (the largest ratio count/threshold >= 1 wins)
  { "spared", 3, "the Merciful" }, { "freed", 3, "the Liberator" }, { "healed", 3, "the Kind" },
  { "leaders", 2, "Kingslayer" }, { "hunters", 2, "Hunterbane" }, { "graves", 3, "Gravefiller" },
}
N.TITLE_REL = {   -- nickname -> factions' attitude to the player (once on receiving, through the conductor model -> engine)
  ["the Liberator"] = { ["Anti-Slavers"] = 15, ["Slave Traders"] = -15, ["Slave Hunters"] = -10 },
  ["the Kind"] = { ["Guild of Surgeons"] = 10, ["Drifters"] = 5 },
  ["Hunterbane"] = { ["Bounty Hunters"] = -10 },
  ["the Merciful"] = { ["Drifters"] = 5 },
}
N.CNT = { debt_made_healed = "healed", debt_made_freed = "freed", nemesis_hunter_beaten = "hunters", nemesis_dead_byp = "graves" }
N.CO_NAMES = { "Sable Company", "the Ash Lanterns", "the Long Knives", "the Dry Wind Crew", "the Rust Banner" }
N.SAY.co_kill = { "We got %s before you did. No hard feelings.", "%s? Already collected. Be faster next time.", "Shame about %s. For you, I mean. We got paid." }
N.SAY.co_title = { "So you are %s. We have heard.", "%s, is it? Same roads, same work.", "They call you %s. They call us when it matters." }
N.SAY.co_plain = { "Same roads, same ruins. Try to keep up.", "Another crew chasing coin. Stay out of our way.", "Nameless, right? We keep hearing that name." }
N.SAY.intel = { "A friend of %s asked me to tell you: %s was seen around %s.", "%s sends word: %s is in %s, asking about you.",
                "From %s, for you: %s. Last seen near %s." }
N.SAY.healed = { "You patched me up near %s. My turn.", "Remember %s? You stopped my bleeding. I don't forget.", "%s. You could have walked past. You didn't." }
N.SAY.freed = { "You cut my chains at %s. Now I cut for you.", "Free because of you, since %s. Let's go.", "%s. I told them who opened my shackles." }
N.SAY.hunt_first = { "%d on your head, Nameless. Nothing personal.", "The contract says %d. I always collect.", "%d cats. Come quietly or don't." }
N.SAY.hunt_again = { "Near %s you got lucky. The price went up.", "I got up after %s. Did you think I would quit?", "%s was a lesson. For you, this time." }
N.SAY.hunt_heir = { "You killed %s. The contract passed to me.", "%s trained me. Bad idea, killing him.", "They gave me the warrant of %s. And his grudge." }
N.HT = { "the Collector", "Warrant", "the Ledger", "Iron Writ", "the Patient", "Long Rope", "Black Seal", "the Tally" }
N.AMB = {
  site = { "Blood in the sand. %s was hit here not long ago.", "Fresh graves outside %s. Someone fought here.", "Smoke has barely cleared over %s.",
           "Look at %s. Whoever came through did not ask nicely." },
  hungry = { "When did we last eat?", "My stomach is eating itself.", "We need food. Soon.", "Cannot fight on an empty belly." },
  empty = { "Look at the stalls. Empty.", "Nothing to eat in %s. Bad times.", "Even the bread is gone in %s." },
  wreck = { "Look. A %s caravan. Nobody left alive.", "%s colours on the bodies. Picked clean already.", "Someone ambushed a %s caravan here. Keep your eyes open." },
  night = { "Cold tonight. Keep close.", "Something is moving out there.", "Stars are out. Keep the fire low.", "I hate the road at night.",
            "Hear that? ...Never mind." },
  up = { "Still breathing. Barely.", "I am fine. I am fine.", "Who hit me? Never mind. Later.", "Help me up. My legs are not listening." },
  scar = { "That fight near %s still haunts me.", "I keep dreaming about %s.", "Near %s I thought it was over for me.", "My ribs still remember %s." },
  siege = { "They are under siege. Prices will be murder.", "%s is surrounded. We picked a bad time.", "Walls of %s are holding. For now." },
}
N.GREET = {
  title = { "So you are %s. Keep it civil here.", "%s. We heard. Do not make trouble in our town.", "Look who walked in. %s, they say." },
  owner = { "%s run this place now. Keep your head down.", "New flags on the walls. %s. Same work for us.", "%s took the town. Taxes went up the next day." },
  unrest = { "People are angry. Something will burn soon.", "Watch yourself. The whole town is one spark away.", "Nobody pays the guards anymore. Not for long." },
  pop = { "Half the town is gone. Raids, hunger, slavers.", "Empty houses everywhere. You picked a sad place.", "We used to be more. Then the raids started." },
  cold = { "Keep walking. We know your kind.", "Do not linger. The guards are watching you.", "You are not welcome here. Remember that." },
  warm = { "Good to see you again, friend.", "Ah, you. Trouble is quieter when you are around.", "Welcome back. Drinks are cheaper for friends." },
}
N.GREET.deed = {   -- a resident of the owner faction about the player's deed against/for his faction (KMM_Deeds)
  killed = { "You killed our people. We have not forgotten.", "Our dead are barely cold, and you walk in here.", "Murderer. The guards know your face." },
  executed = { "You executed one of ours. Leave while you can.", "We know what you did to our prisoner." },
  captured = { "Where are the ones you dragged off in chains? We remember.", "You took our people as prisoners. Bold of you to come here." },
  defeated = { "You beat our people bloody. Keep your hands where we can see them.", "Some of ours are still limping because of you." },
  defended = { "You fought for us out there. Welcome.", "Thank you for what you did out there. People saw." },
  ingrate = { "We helped you once. Never again.", "We stood by you, and you paid us in blood." },
}
N.SAY.aid_owe = { "On your feet, Nameless. You owe us one.", "Remember who pulled you out of that.", "We will not always be around. Try to stay alive." }
N.SAY.aid_even = { "For %s near %s. Now we are square.", "%s told us about %s. Debt paid.", "You helped %s at %s. We remember too." }
N.SHOP = {
  siege = { "Prices doubled since the siege. Nothing gets through the gates.", "Under siege, friend. Pay or starve.", "Siege prices. Do not argue." },
  food = { "Bread is scarce. The caravans stopped coming.", "No meat this week. Not for any money.", "Food? I have a little. It will cost you." },
  metal = { "No iron this week. The mines are quiet.", "Metal is short. Everything with steel in it costs more.", "Smiths took all the plates. Sorry." },
  weapons = { "Blades sold out. Everyone is arming.", "Weapons? Half the town bought one this week.", "Not much steel left on my racks. Bad sign." },
  med = { "Out of bandages. Try not to get cut.", "Medicine is short. What I still have costs more.", "Splints and kits are hard to get now. Walk carefully." },
  armor = { "Hardly any armour left on my shelves.", "Armour is short. Patch what you wear.", "Good protection is hard to come by this week." },
  drugs = { "The casks are nearly dry.", "Drink is short. Tempers are shorter.", "Not much to take the edge off this week." },
  lux = { "Hardly any fine goods this week. Just the plain stuff.", "Fine things are hard to come by now.", "The good shelf is almost bare. Nothing fancy to show you." },
  scrap = { "Even scrap is hard to find now.", "Barely any scrap to be had. Repairs will wait.", "Old parts are scarce. I would not throw any away." },
  glut_other = { "Too much %s in this town. Buy it cheap here, sell it where it is dear.", "We have more %s than buyers. Take it somewhere it sells dear.",
                 "Nobody here pays much for %s now. Others might pay dear." },
  dear = { "Everything costs more now. Blame the roads.", "Prices are up. Raiders on every road.", "Do not look at me like that. My suppliers charge me double." },
  glut = { "Shelves are full. Buy while it lasts.", "Too much stock, too few buyers. Make me an offer.", "Caravans came in. Good day to buy." },
}
N.LEGEND = { spared = "spared %d who begged on the road", freed = "cut the chains of %d slaves", healed = "patched up %d strangers in the dirt",
             leaders = "brought down %d town lords", hunters = "sent %d bounty hunters home crawling", graves = "dug %d graves for those who came hunting" }
N.LEGEND_FMT = { "They tell it in every bar: %s %s, and %s.", "Kids play at being %s now. The one who %s, and %s.", "Heard the story? %s %s, and %s. Is it true?" }
function N.legend_line(S, tsid)   -- a tale about the player's deeds or nil
  local cfg = N.cfg()
  local X = N.state(S)
  if not (X.title and X.cnt) or (X.legend and X.legend[tsid]) then return nil end
  local L, tot = {}, 0
  for k, v in pairs(X.cnt) do if N.LEGEND[k] and v > 0 then L[#L + 1] = { k, v }; tot = tot + v end end
  if tot < cfg.legend_min or #L < 2 then return nil end
  table.sort(L, function(a, b) return a[2] > b[2] or (a[2] == b[2] and a[1] < b[1]) end)
  local fmt = N.pick(N.LEGEND_FMT)
  local a, b = string.format(N.LEGEND[L[1][1]], L[1][2]), string.format(N.LEGEND[L[2][1]], L[2][2])
  local ttl = X.title:gsub("^%l", string.upper)
  return string.format(fmt, ttl, a, b)
end
N.CHRON_EV = { town_captured = true, revolt = true, town_rejoined = true, warlord_rose = true, succession_crisis = true, succession_resolved = true,
               faction_split = true, faction_fell = true, faction_rise = true, treaty_signed = true, treaty_broken = true, betrayal = true,
               famine = true, chaos_incursion = true, settlement_founded = true, mine_exhausted = true, leader_killed = true, leader_captured = true,
               slave_raid = true, base_raid = true, base_campaign = true, base_raid_repelled = true, base_raid_unattended = true, base_raid_sacked = true, ally_joins = true,
               nemesis_title = true, nemesis_company = true, nemesis_warlord = true }
-- significant deeds near the player (only within chron_near_r or about the player), no more than chron_type_day of one type per game day, without text repeats
N.CHRON_NEAR = { raid = true, attack_repelled = true, caravan_lost = true, waylay = true, outlaw_racket = true, outlaw_manhunt = true, outlaw_dead = true,
                 fate_death = true, fate_wounded = true, fate_defect = true, slaves_freed = true,
                 ruin_expedition = true, bounty_hunters = true, ally_help = true, ally_failed = true, outlaw_pc_wanted = true,
                 nemesis_born = true, nemesis_dead = true, nemesis_withdrew = true, nemesis_contempt = true, nemesis_beat_again = true,
                 nemesis_hunter_beaten = true, nemesis_hunter_dead = true, nemesis_npc_named = true, nemesis_npc_rise = true, nemesis_npc_fell = true }
N.CHRON_PLAYER = { nemesis_title = true, nemesis_company = true, base_raid = true, base_campaign = true, base_raid_repelled = true, base_raid_unattended = true, base_raid_sacked = true, ally_joins = true }
function N.chron_known(C, ev)   -- the player could learn at once: the event is about him or nearby
  if N.CHRON_PLAYER[ev.type] or ev.by_player then return true end
  local okp, pf = pcall(function() return C.cfg().player_faction end)
  if okp and pf and (ev.a == pf or ev.b == pf) then return true end
  local px, pz = N.player_pos()
  if not px then return false end
  local x, z = ev.x, ev.z
  if not x and ev.town_sid then
    local okI, I = pcall(function() return C.cfg().town_info[ev.town_sid] end)
    if okI and I then x, z = I.x, I.z end
  end
  return x ~= nil and (x - px) ^ 2 + (z - pz) ^ 2 < N.cfg().chron_near_r ^ 2
end
function N.chron_room(ev, cfg)   -- a "near" type: a limit per game day and no text repeat (rare big ones - as before)
  if N.CHRON_EV[ev.type] then return true end
  local d = math.floor(ev.day or 0)
  N.chron_n = N.chron_n or {}
  N.chron_txt = N.chron_txt or {}
  local r = N.chron_n[ev.type]
  if not r or r.d ~= d then r = { d = d, n = 0 }; N.chron_n[ev.type] = r end
  if r.n >= cfg.chron_type_day or N.chron_txt[ev.text] then return false end
  r.n = r.n + 1
  N.chron_txt[ev.text] = true
  N.chron_tn = (N.chron_tn or 0) + 1
  if N.chron_tn > 200 then N.chron_txt, N.chron_tn = {}, 0 end
  return true
end
function N.capture_confirmed(C, ev)   -- the news gate of Nemesis lines: war news needs its mark in the save, a capture its confirmation
  if C and type(C.war_backed) == "function" and ev then
    local okw, yes = pcall(C.war_backed, ev)
    if okw and yes == false then return false end
  end
  local ty = ev and ev.type
  if ty ~= "town_captured" and ty ~= "revolt" and ty ~= "town_rejoined" then return true end
  if not (C and type(C.capture_confirmed) == "function") then return true end
  local ok, yes = pcall(C.capture_confirmed, ev)
  return not ok or yes ~= false
end
function N.chronicle(C, S)
  local cfg = N.cfg()
  if not cfg.chronicle or N.hlive(N, "chron_off", "KMM_Nemesis.chronicle") then return end
  local X = N.state(S)
  local E = S.events or {}
  local last = E[#E] and E[#E].id or 0
  if not X.chron_id then X.chron_id = last; return end   -- first load: we do not dump the history
  X.chron_defer = type(X.chron_defer) == "table" and X.chron_defer or {}
  local defer, today = X.chron_defer, N.day(C)
  local defer_n = 0
  for id, at in pairs(defer) do
    if type(at) ~= "number" or today - at > 2 then defer[id] = nil
    else defer_n = defer_n + 1 end
  end
  N.chron_q = N.chron_q or {}
  if #N.chron_q == 0 or not N.chron_qi then   -- ids of queue lines (for KMM_Nemesis.chronicled); review 2 N4: false, not nil, so the two
    N.chron_qi = {}                            -- arrays stay aligned (a nil hole breaks table.remove(N.chron_qi, 1))
    for i = 1, #N.chron_q do N.chron_qi[i] = false end
  end
  if last > X.chron_id or next(defer) then
    local first = math.max(1, #E - 200)
    for i = 1, #E do
      local ev = E[i]
      local pending = ev.id and defer[ev.id] ~= nil
      local fresh = ev.id and ev.id > X.chron_id and i >= first
      if pending or fresh then
        local rm = rawget(_G, "KMM_Rumors")
        local muted = false
        if rm and rm.muted then local okm, mm = pcall(rm.muted, ev.type); muted = okm and mm == true end   -- Rumors decides which news are told
        local eligible = pending or (not muted and (N.CHRON_EV[ev.type] or N.CHRON_NEAR[ev.type]) and ev.text and ev.text ~= ""
          and N.chron_known(C, ev) and N.chron_room(ev, cfg))
        if eligible and N.capture_confirmed(C, ev) then
          N.chron_q[#N.chron_q + 1] = string.format("Day %d. %s", math.floor(ev.day or 0), ev.text)
          N.chron_qi = N.chron_qi or {}
          N.chron_qi[#N.chron_q] = ev.id or false
          if #N.chron_q > cfg.chron_queue then table.remove(N.chron_q, 1); table.remove(N.chron_qi, 1) end
          defer[ev.id] = nil
          if pending then defer_n = math.max(0, defer_n - 1) end
        elseif eligible and not pending then
          defer[ev.id] = today
          defer_n = defer_n + 1
          if defer_n > 200 then
            local oldest, oldest_at
            for id, at in pairs(defer) do
              if id ~= ev.id and (not oldest_at or at < oldest_at) then oldest, oldest_at = id, at end
            end
            if oldest then defer[oldest] = nil; defer_n = defer_n - 1
            else defer[ev.id] = nil; defer_n = defer_n - 1 end
          end
        end
      end
    end
    X.chron_id = last
  end
  local now = os.clock()
  if #N.chron_q == 0 or now - (N.chron_t or -1e9) < cfg.chron_gap_s then return end
  local MS = rawget(_G, "ManagementScreen")
  local ok, ms = pcall(function() return MS and MS.getSingleton() end)
  if not (ok and ms) then return end   -- the window is not created yet (early load) - the lines wait in the queue
  local line = table.remove(N.chron_q, 1)
  local lid = N.chron_qi and table.remove(N.chron_qi, 1) or nil
  if lid then   -- Rumors already wrote the same event to the journal (KMM_Rumors.journaled): we do not write a second line; no function - as before
    local R = rawget(_G, "KMM_Rumors")
    local okj, jd = false, false
    if type(R) == "table" and type(R.journaled) == "function" then okj, jd = pcall(R.journaled, lid) end
    if okj and jd == true then
      N.chron_sent = N.chron_sent or {}; N.chron_sent[lid] = true
      N.log("chronicle: skip event " .. tostring(lid) .. " - already in the journal via Rumors")
      return
    end
  end
  local col = rawget(_G, "MessageLogColor")
  local okc, c2 = pcall(function() return col and col.ML_SYSTEM end)
  local oka, ea = pcall(function() ms:addMessage(cfg.chron_owner, line, (okc and c2) or 2) end)
  N.chron_t = now
    -- B8: marker of an engine call (success - once per session, error - always) for session_report
  if not oka then N.hbad(N, "chron_off", "KMM_Nemesis.chronicle", "chronicle", "addMessage FAILED: " .. tostring(ea)); return end
  if not N.chron_ok_logged then N.chron_ok_logged = true; N.log("chronicle: addMessage ok (ManagementScreen message log)") end
  if lid then   -- KMM_Nemesis.chronicled(id): this event is already in the messages tab (Rumors does not write it a second time)
    N.chron_sent = N.chron_sent or {}; N.chron_sn = (N.chron_sn or 0) + 1
    if N.chron_sn > 400 then N.chron_sent, N.chron_sn = {}, 1 end
    N.chron_sent[lid] = true
  end
  N.log("chronicle: " .. line)
end
N.MOURN = { leader_killed = { "We buried %s not long ago. Show some respect.", "%s is dead. Nobody knows who is in charge now.", "They killed %s. The whole town is holding its breath." },
           leader_captured = { "They dragged %s off in chains. Who rules us now?", "%s is in someone's cage. The guards are nervous.", "No word from %s since they took him. Bad times." } }
N.GREET_EV = { town_captured = true, revolt = true, town_rejoined = true }
N.AMB_EV = { raid = true, town_captured = true, attack_repelled = true, revolt = true, leader_killed = true }
N.TRAITS = {
  coward = { nemesis_hunter = { "We could just... run? Nobody would know.", "Bounty hunters. I hate this. I hate all of this." },
             nemesis_return = { "Not them again. Please not them.", "Can we not fight today? Just once?" },
             nemesis_rescue = { "More of them. Always more of them." } },
  greedy = { nemesis_dead = { "Did he have anything worth taking?", "Check his pockets before the vultures do." },
             leader_fell = { "Who gets his money now? Asking for a friend." },
             nemesis_hunter_dead = { "Bounty hunters carry coin. Search him." } },
  veteran = { nemesis_born = { "Leave enemies alive and they come back. Every time.", "Seen this before. He will return with friends." },
              nemesis_hunter_beaten = { "Sloppy. He telegraphed every swing.", "Hired steel. No heart in it." },
              nemesis_return = { "Form up. Shields to the front. This one knows us." } },
  softhearted = { debt_made = { "I am glad we stopped. Really.", "That was the right thing." },
                  nemesis_dead = { "He had a mother too, you know.", "I wish it had ended another way." },
                  debt_repaid = { "See? People remember kindness." } },
  freeborn = { debt_made_freed = { "Nobody should wear chains. Nobody.", "Cut them all loose, every last one." },
               nemesis_rescue = { "Slavers. I will not let them take anyone." },
               leader_fell = { "One less master. Good." } },
}
N.TRAIT_KEYS = { "coward", "greedy", "veteran", "softhearted", "freeborn" }
function N.trait_of(nm)   -- a trait by name (stable): nil for part of the squad
  if type(nm) ~= "string" or nm == "" then return nil end
  local h = 7
  for i = 1, #nm do h = (h * 31 + nm:byte(i)) % 1000003 end
  return N.TRAIT_KEYS[h % (#N.TRAIT_KEYS + 3) + 1]   -- +3: about 3 of 8 without a trait
end
N.BANTER = {
  nemesis_born = { "We should have finished that one.", "He will be back. They always come back.", "Mercy is a long road." },
  debt_repaid = { "Told you. Kindness pays, sometimes.", "Look who remembered us.", "Good. We need every blade." },
  debt_made = { "Hope that one remembers.", "Not every fight is with a sword.", "Done. Let us move." },
  nemesis_hunter = { "Bounty hunters. Of course.", "Someone wants our heads badly.", "Him again?" },
  nemesis_hunter_beaten = { "Leave him. Word will travel.", "He will want a rematch.", "Not so tough now." },
  nemesis_hunter_dead = { "There will be another one.", "Someone else will pick up that paper.", "That was not the last of them." },
  nemesis_dead = { "Finally. Buried.", "That grudge is over.", "One less shadow on the road." },
  nemesis_rescue = { "They came for the prisoner.", "Here come his friends.", "Should have sold him faster." },
  nemesis_return = { "Riders on the ridge. I know that banner.", "Dust behind us. Someone has been following.", "It is them again. Weapons out." },
  nemesis_withdrew = { "Look at him go. He counted us.", "He will be back with more men.", "Smart. Not brave, but smart." },
  nemesis_title = { "Did you hear what they call us now?", "A name. Great. Now everyone knows who to hunt.", "They are telling stories about us in the bars." },
  leader_fell = { "This changes things around here.", "They will fight over the seat now.", "We just made a lot of enemies. And some friends." },
}
N.SYL_A = { "Ka", "Ro", "Mu", "Ve", "Sa", "Dro", "Ti", "Ga", "Yo", "Ne", "Bra", "Ul" }
N.SYL_B = { "rek", "dan", "sh", "ro", "mok", "zel", "ga", "th", "vin", "lo" }

function N.log(msg)
  if N.nlog >= N.DEF.log_max then return end
  N.nlog = N.nlog + 1
  local ok, f = pcall(io.open, KMM_ROOT("C:/KenshiModMap/logs/nemesis.log"), "a")
  if ok and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " ", tostring(msg), "\n"); f:close() end
  pcall(function() if KenshiLua and KenshiLua.log then KenshiLua.log(TAG .. tostring(msg)) end end)
end
-- HEALTH: refusals go to the KMM_Gov registry (keys KMM_Nemesis.module|beat|scars|rescue|talk|chronicle|greet|ambient|company|regroup|deeds|appraise|hook_<name>):
-- pause 60/300/1800 s and retry instead of "until restart"; without Gov - the old behaviour. The flag N.<x>_off stays for the time of the pause.
N.HPK, N.HTR = {}, {}
function N.hgov() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
function N.hdown(t, f, key, err)   -- t[f] = true; registry pause -> seconds, otherwise nil
  t[f] = true; N.HPK[key], N.HTR[key] = nil, nil
  local g, p = N.hgov(), nil
  if g then local ok, r = pcall(g.h_fail, key, err); if ok and type(r) == "number" then p = r end end
  if p then N.HPK[key] = true end
  return p
end
function N.hlive(t, f, key)   -- true = off now; pause expired -> flag cleared, one attempt
  if not t[f] then return false end
  if N.HPK[key] then
    local g = N.hgov()
    local ok, up = pcall(g and g.h_up or function() return true end, key)
    if (not ok) or up ~= false then t[f] = nil; N.HPK[key] = nil; N.HTR[key] = true; return false end
  end
  return true
end
function N.hdone(key) if N.HTR[key] then N.HTR[key] = nil; local g = N.hgov(); if g then pcall(g.h_ok, key) end end end
function N.hmsg(what, p, err) return what .. (p and (" failed, retry in " .. p .. " s: ") or " disabled until restart: ") .. tostring(err) end
function N.hbad(t, f, key, what, err) N.log(N.hmsg(what, N.hdown(t, f, key, err), err)) end
function N.dn()   -- switched off by config (KMM_Gov.off) -> hooks are silent too, not only the tick
  local GV = rawget(_G, "KMM_Gov")
  if GV and GV.off and GV.off("nemesis") then return true end
  return N.hlive(N, "off", "KMM_Nemesis.module")
end
function N.fail(where, err) local p = N.hdown(N, "off", "KMM_Nemesis.module", err); N.log(p and ("failed in " .. where .. ", retry in " .. p .. " s: " .. tostring(err)) or ("disabled until restart in " .. where .. ": " .. tostring(err))) end
-- Config: params.nemesis on top of N.DEF without copying (~150 keys per call would be expensive every frame). A proxy to the same params table:
-- reading a key - params, otherwise N.DEF; a write into the proxy goes to params. An edit of params.nemesis.X is visible at once; a new params table - a new proxy.
N.CFG_MT = {}
function N.cfg()
  local ok, p = pcall(function() return KMM_Conductor.cfg().params.nemesis end)
  if not (ok and type(p) == "table") then return N.DEF end
  if N.cfg_p == p and N.cfg_px then return N.cfg_px end
  local D = N.DEF
  N.cfg_p = p
  N.cfg_px = setmetatable({}, { __index = function(_, k) local v = p[k]; if v == nil then v = D[k] end; return v end,
                                 __newindex = function(_, k, v) p[k] = v end })
  return N.cfg_px
end
function N.pick(t) return t[math.random(1, #t)] end
function N.state(S)
  S.ext = S.ext or {}
  local X = S.ext.nemesis
  if type(X) ~= "table" then X = { v = 1, last_new = -1000, born = 0, dead = 0, met = 0 }; S.ext.nemesis = X end
  return X
end
function N.day(C)
  local ok, d = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalDays() end)
  if ok and type(d) == "number" then return d end
  local okc, s = pcall(C.state)
  return okc and s and s.last_day or 0
end
function N.player_pos()
  local ok, x, z = pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local p = c:getPosition()
      if p then return p.x, p.z end
    end
  end)
  if ok then return x, z end
end
function N.player_name()
  local ok, nm = pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do local n = c:getName(); if n and n ~= "" then return n end end
  end)
  return ok and nm or nil
end
function N.where(D, x, z)   -- the nearest town (name) and its region
  if not (D and x) then return nil, nil end
  local best, bd, brg = nil, math.huge, nil
  for rg, r in pairs(D.regions or {}) do
    for _, t in ipairs(r.towns or {}) do
      local d = (t.x - x) ^ 2 + (t.z - z) ^ 2
      if d < bd then best, bd, brg = t, d, rg end
    end
  end
  return best, brg
end
function N.outlaws()
  local O_ = rawget(_G, "KMM_Outlaws")
  local C = rawget(_G, "KMM_Conductor")
  if not (O_ and O_._M and C and C.state) then return nil end
  local S = C.state()
  if type(S) ~= "table" or not S.F then return nil end
  local M = O_._M
  local D = M.data(C)
  if not D then return nil end
  return M, M.O(S), D, C, S
end
function N.rivals(O)
  local out = {}
  for _, o in pairs(O.L) do if o.pg and o.st == "a" then out[#out + 1] = o end end
  table.sort(out, function(a, b) return a.i < b.i end)
  return out
end
function N.find(O, name)
  for _, o in pairs(O.L) do
    if o.pg and (o.n == name or o.pg.base == name) then return o end
    if o.pg and o.pg.aka then for _, a in ipairs(o.pg.aka) do if a == name then return o end end end
  end
end
function N.base_name(nm)   -- for nameless ones ("Hungry Bandit") - a new name; for named ones - their own
  local cfg = N.cfg()
  local low, gen = (nm or ""):lower(), false
  for w in cfg.generic_rx:gmatch("[^|]+") do if low:find(w, 1, true) then gen = true; break end end   -- there is no "|" in Lua patterns
  if not nm or nm == "" or gen or select(2, nm:gsub("%S+", "")) > 2 then
    return N.pick(N.SYL_A) .. N.pick(N.SYL_B), true
  end
  return nm, false
end
function N.count(S, k)
  if not (S and N.cfg().titles) then return end
  local X = N.state(S)
  X.cnt = X.cnt or {}
  X.cnt[k] = (X.cnt[k] or 0) + 1
  local best, bs = nil, 0.999
  for _, t in ipairs(N.TITLES) do
    local sc = (X.cnt[t[1]] or 0) / t[2]
    if sc > bs then best, bs = t[3], sc end
  end
  if best and best ~= X.title then
    local old = X.title
    X.title = best
    local C = rawget(_G, "KMM_Conductor")
    X.title_rel = X.title_rel or {}
    if C and N.TITLE_REL[best] and not X.title_rel[best] then   -- fame changes the attitude of those to whom it matters (once per nickname)
      X.title_rel[best] = true
      local pf = C.cfg().player_faction
      for fid in pairs(S.F or {}) do
        local okn, nm = pcall(function() return C.cfg().factions[fid].name end)   -- the model name, not the display name
        local dv = okn and N.TITLE_REL[best][nm]
        if dv and fid ~= pf then pcall(C.add_rel, fid, pf, dv) end
      end
    end
    if C then N.emit(C, nil, "nemesis_title", old and string.format("They used to call the Nameless %s. Now folk say %s.", old, best)
                                              or string.format("Folk have started calling the Nameless %s.", best), { title = best }) end
  end
end
function N.title(C)
  local okS, S = pcall(C.state)
  return okS and S and N.cfg().titles and N.state(S).title or nil
end
-- THE PLAYER'S WEALTH AND FAME - only vanilla numbers (a general rule for any moment of the game, not tied to the start):
-- money (PlayerInterface/Platoon Ownerships:getMoney), price of own items (InventoryItemBase:getValueAll), core bounty
-- (Character.crimes:getTotalBounty), deed nickname (N.title), headcount and mean skill (CharStats:getOverallSkillLevel_0_100).
-- poor = nothing to take and nobody to fear. Money not read - poor = false (behaviour as before). Cache worth_ttl_s.
function N.worth(C)
  local cfg = N.cfg()
  local now = os.clock()
  if N.wc and now >= N.wc.t and now - N.wc.t < cfg.worth_ttl_s then return N.wc end
  local W = { t = now, gear = 0, bounty = 0, n = 0 }
  local sk, nsk = 0, 0
  pcall(function()
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      if W.n >= 30 then break end
      local okd, dead = pcall(function() return pc:isDead() end)
      if not (okd and dead == true) then
        W.n = W.n + 1
        if W.money == nil then   -- money is shared per the player's faction: Character:getMoney (BindingsReference), fallback - Ownerships of the platoon
          local okc, cm = pcall(function() return pc:getMoney() end)
          if okc and type(cm) == "number" then W.money = cm
          else
            local okp, pm = pcall(function() return pc:getPlatoon().me:getOwnerships():getMoney() end)
            if okp and type(pm) == "number" then W.money = pm end
          end
        end
        local okb, b = pcall(function() return pc.crimes:getTotalBounty() end)
        if okb and type(b) == "number" and b > 0 then W.bounty = W.bounty + b end
        local oks, v = pcall(function() return pc:getStats():getOverallSkillLevel_0_100() end)
        if oks and type(v) == "number" then sk, nsk = sk + v, nsk + 1 end
        pcall(function()   -- price: getValueAll (InventoryItemBase), fallback getValueSingle x quantity, not readable - worth_item_guess per item
          for _, it in ipairs(pc:getInventory():getAllItems()) do
            local okv, iv = pcall(function() return it:getValueAll(false) end)
            if not (okv and type(iv) == "number") then
              okv, iv = pcall(function() return it:getValueSingle(false) * (tonumber(it.quantity) or 1) end)
              if okv and type(iv) == "number" then W.fb = "single" else iv = cfg.worth_item_guess; W.fb = "guess" end
            end
            if type(iv) == "number" and iv > 0 then W.gear = W.gear + iv end
          end
        end)
      end
    end
  end)
  W.skill = nsk > 0 and sk / nsk or nil
  pcall(function()   -- ORE4: the player's working mine is also wealth (C.base_ore().cats, with decay): removes "poor"/contempt
    local O = C and C.base_ore and C.base_ore()
    if O and tonumber(O.cats) and O.cats > 0 then W.ore = O.cats; W.gear = W.gear + O.cats end
  end)
  W.title = C and N.title(C) or nil
  W.poor = W.money ~= nil and W.n >= 1 and W.money <= cfg.worth_money and W.gear <= cfg.worth_gear and W.bounty <= cfg.worth_bounty
           and W.n <= cfg.worth_squad and not W.title and (W.skill == nil or W.skill <= cfg.worth_skill)
  W.txt = string.format("money=%s gear=%d%s%s bounty=%d n=%d skill=%s title=%s poor=%s", tostring(W.money), math.floor(W.gear),
                        W.fb and ("(" .. W.fb .. ")") or "", W.ore and string.format(" ore=%d", math.floor(W.ore)) or "", math.floor(W.bounty), W.n,
                        W.skill and string.format("%.0f", W.skill) or "?", tostring(W.title or "-"), tostring(W.poor))
  if W.fb and N.worth_fb ~= W.fb then   -- marker: the item price was counted by the fallback path (once per way per session)
    N.worth_fb = W.fb
    N.log("worth: item value fallback=" .. W.fb .. (W.fb == "guess" and (" (getValueAll/getValueSingle unavailable, " .. cfg.worth_item_guess .. " per item)") or " (getValueAll unavailable)"))
  end
  N.wc = W
  return W
end
function N.poor(C)   -- safe: a read error -> false (as before)
  local ok, W = pcall(N.worth, C)
  return ok and type(W) == "table" and W.poor == true
end
function N.emit(C, o, typ, text, extra)
  local ttl = typ ~= "nemesis_title" and N.title(C)
  if ttl then text = text:gsub("([Tt]he Nameless)", "%1 they call " .. ttl, 1) end
  local ev = { type = typ, a = o and o.g, b = o and o.lf, leader_name = o and o.n, region = o and o.r, town_sid = o and o.s, text = text,
               player_name = N.player_name() }
  if extra then for k, v in pairs(extra) do ev[k] = v end end
  pcall(C.emit, ev)
  N.log(typ .. ": " .. text)
  N.banter(typ, extra and extra.deed)
  local ck = N.CNT[typ .. ((extra and extra.deed) and ("_" .. extra.deed) or (extra and extra.by_player and "_byp") or "")]
  if ck then pcall(function() N.count(C.state(), ck) end) end
  if extra and extra.x then N.deed_add(C, typ .. (extra.deed and ("_" .. extra.deed) or ""), ev.leader_name, extra.x, extra.z) end
end
function N.deed_add(C, k, who, x, z, ex)   -- the player's deed at a place: a town nearby will remember it; ex: fid, tsid, gk (greet string)
  if not (N.TALK[k] and who and x and z) then return end
  local okS, S = pcall(C.state)
  if not (okS and S) then return end
  local X = N.state(S)
  X.deeds = X.deeds or {}
  local d = { k = k, who = who, x = x, z = z, day = N.day(C) }
  if ex then for kk, v in pairs(ex) do d[kk] = v end end
  X.deeds[#X.deeds + 1] = d
  while #X.deeds > N.cfg().max_deeds do table.remove(X.deeds, 1) end
  return d
end
function N.deed_greet(S, tsid, owner, day)   -- a fresh player deed against/for this town's owner: (string, record) or nil
  local X = N.state(S)
  local D = X.deeds or {}
  for i = #D, 1, -1 do
    local d = D[i]
    if not d.said and d.gk and N.GREET.deed[d.gk] and d.tsid == tsid and owner and d.fid == owner and day - d.day <= N.cfg().greet_owner_days then
      return N.pick(N.GREET.deed[d.gk]), d
    end
  end
end
function N.intel_line(S, X, day)   -- a debtor through a townsman: where the player's rival was seen
  local cfg = N.cfg()
  if not cfg.intel or day - (X.intel_day or -1000) < cfg.intel_gap_days then return nil end
  local debtor
  for _, d in pairs(X.debts or {}) do if not debtor or (not d.paid and debtor.paid) then debtor = d end end
  if not debtor then return nil end
  local _, O = N.outlaws()
  local list = {}
  for _, r in ipairs(O and N.rivals(O) or {}) do if r.r then list[#list + 1] = r end end
  if #list == 0 then return nil end
  local r = list[math.random(#list)]
  return string.format(N.pick(N.SAY.intel), debtor.n, r.n, r.r)
end
function N.town_speaker(px, pz, fid)   -- a live resident of a town nearby (KMM_Gov snapshot); with fid - first from this faction
  local cfg = N.cfg()
  local G = rawget(_G, "KMM_Gov")
  local okS, snap = pcall(function() return G and G.snapshot and G.snapshot(5) end)
  if not (okS and snap and snap.list) then return nil end
  local best, bd, own, od
  for _, r in ipairs(snap.list) do
    if not r.dead then
      local d2 = (r.x - px) ^ 2 + (r.z - pz) ^ 2
      if d2 < cfg.talk_speaker_r ^ 2 and ((not bd or d2 < bd) or (fid and (not od or d2 < od))) then   -- closer than the best or closer than the best "own"
        local okt, t = pcall(function() return r.town end)
        local okd, dn = pcall(function() return r.ch:isDead() or r.ch:isDown() or r.ch:isPlayerCharacter() end)
        if okt and t and okd and not dn then
          if not bd or d2 < bd then best, bd = r.ch, d2 end
          if fid and (not od or d2 < od) then
            local okf, f = pcall(function() local fa = r.ch:getFaction(); local gd = fa and (fa:getData() or fa.data); return gd and gd.stringID end)
            if okf and f == fid then own, od = r.ch, d2 end
          end
        end
      end
    end
  end
  return own or best
end
local function townOwnerFid(town)
  local ok, fid = pcall(function()
    local f = town and town:getFaction()
    local gd = f and (f:getData() or f.data)
    return gd and gd.stringID
  end)
  return ok and type(fid) == "string" and fid ~= "" and fid or nil
end
function N.greet_line(C, S, tsid, day, town)   -- what the town will say at entry: a string or nil
  local cfg = N.cfg()
  local mood = C.town_mood and C.town_mood(tsid) or {}
  local owner = townOwnerFid(town) or mood.owner
  local pf = C.cfg().player_faction
  if owner and owner == pf then return nil, nil end
  local ttl = N.title(C)
  local r = (owner and pf) and C.rel(owner, pf) or 0
  local E0 = S.events or {}
  for i = #E0, math.max(1, #E0 - 300), -1 do   -- mourning for the town leader
    local ev = E0[i]
    if N.MOURN[ev.type] and ev.town_sid == tsid and ev.leader_name and (ev.day or 0) >= day - cfg.mourn_days then
      return string.format(N.pick(N.MOURN[ev.type]), ev.leader_name), owner
    end
  end
  local dl, dref = N.deed_greet(S, tsid, owner, day)   -- the town remembers the player's deed against/for its own (KMM_Deeds)
  if dl then return dl, owner, "deed", dref end
  if ttl and r >= cfg.greet_cold then
    local leg = N.legend_line(S, tsid)
    if leg then return leg, owner, "legend" end
    return string.format(N.pick(N.GREET.title), ttl), owner
  end
  local E = S.events or {}
  for i = #E, math.max(1, #E - 300), -1 do
    local ev = E[i]
    if N.GREET_EV[ev.type] and ev.town_sid == tsid and owner and (ev.day or 0) >= day - cfg.greet_owner_days
       and N.capture_confirmed(C, ev) then
      local okn, on = pcall(C.name, owner)
      if okn and on and on ~= "" then return string.format(N.pick(N.GREET.owner), on), owner end
    end
  end
  if (mood.unrest or 0) >= cfg.greet_unrest then return N.pick(N.GREET.unrest), owner end
  if mood.pop and mood.pop0 and mood.pop0 > 0 and mood.pop < cfg.greet_pop * mood.pop0 then return N.pick(N.GREET.pop), owner end
  if owner and r <= cfg.greet_cold then return N.pick(N.GREET.cold), owner end
  if owner and r >= cfg.greet_warm then return N.pick(N.GREET.warm), owner end
  return nil, owner
end
function N.shop_line(C, tsid, fid)   -- a trader's line about the town market or nil
  local cfg = N.cfg()
  local K = rawget(_G, "KMM_Stock")
  if K and K.stock then
    local okst, st = pcall(K.stock, tsid)
    if okst and st and st.siege then return N.pick(N.SHOP.siege) end
    for i, cat in ipairs({ "food", "metal", "weapons", "med", "armor", "drugs", "lux", "scrap" }) do
      if i > 3 and cfg.shop_more == false then break end
      local okl, lv = pcall(K.level, tsid, cat)
      if okl and type(lv) == "number" and lv >= 0 and lv < cfg.shop_low then return N.pick(N.SHOP[cat]) end
    end
  end
  local okm, m = pcall(function() return C.price_mult_town(fid, tsid) end)
  if okm and type(m) == "number" and m >= cfg.shop_dear then return N.pick(N.SHOP.dear) end
  if K and K.level then
    local okg, g = pcall(K.level, tsid, "food")
    if okg and type(g) == "number" and g > cfg.shop_glut and math.random() < 0.5 then return N.pick(N.SHOP.glut) end
    if cfg.shop_more ~= false then   -- a surplus of another good: here it is cheap, elsewhere it is taken dear
      local over = {}
      for _, c in ipairs({ { "metal", "metal" }, { "weapons", "weaponry" }, { "armor", "armour" }, { "med", "medicine" }, { "drugs", "drink" },
                           { "lux", "finery" }, { "scrap", "scrap" } }) do
        local oko, lv = pcall(K.level, tsid, c[1])
        if oko and type(lv) == "number" and lv > cfg.shop_glut then over[#over + 1] = c[2] end
      end
      if #over > 0 and math.random() < 0.5 then return string.format(N.pick(N.SHOP.glut_other), N.pick(over)) end
    end
  end
  return nil
end
function N.on_trade(a, b)
  local cfg = N.cfg()
  if not cfg.shop_talk then return end
  local now = os.clock()
  if now - (N.shop_t or -1e9) < cfg.shop_gap_s then return end
  local tr
  for _, h in ipairs({ a, b }) do
    local okc, ch = pcall(function() return h:getCharacter() end)
    if okc and ch and not N.is_player(ch) then tr = ch end
  end
  if not tr then return end
  local C = rawget(_G, "KMM_Conductor")
  local S = C and C.state()
  if not S then return end
  local id = N.ident(tr)
  local okt, tsid = pcall(function() local t = tr:getCurrentTownLocation(); local gd = t and (t:getGameData() or t.data); return gd and gd.stringID end)
  if not (id and okt and tsid) then return end
  local X = N.state(S)
  X.shop = X.shop or {}
  local key, day = id.fid .. "|" .. id.n, N.day(C)
  if day - (X.shop[key] or -1000) < 1 then return end
  N.shop_t = now
  local line = N.shop_line(C, tsid, id.fid)
  X.shop[key] = day
  if line then N.say_q(tr, { line = line, t = now + 0.5, shop = true }) end
end
function N.greet(C, S)
  local cfg = N.cfg()
  if not cfg.greet or N.hlive(N, "greet_off", "KMM_Nemesis.greet") then return end
  local pc, tsid, town
  pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local t = c:getCurrentTownLocation()
      if t then local gd = t:getGameData() or t.data; pc, tsid, town = c, gd and gd.stringID, t; break end
    end
  end)
  local now = os.clock()
  if not (pc and tsid) then N.greet_town, N.greet_visit = nil, nil; return end
  if N.greet_town ~= tsid then N.greet_town, N.greet_visit = tsid, nil; N.greet_at = now + cfg.greet_delay_s; return end
  if not N.greet_at or now < N.greet_at then return end
  if now - (N.talk_t or -1e9) < 30 then return end
  local X = N.state(S)
  X.greet = X.greet or {}
  local day = N.day(C)
  if day - (X.greet[tsid] or -1000) < cfg.greet_cd_days then N.greet_at = nil; return end
  local line, owner, tag, dref = N.greet_line(C, S, tsid, day, town)
  if not line then N.greet_at = nil; X.greet[tsid] = day; return end
  local okp, p = pcall(function() return pc:getPosition() end)
  if not (okp and p) then return end
  local who = N.town_speaker(p.x, p.z, owner)
  if not who then N.greet_at = now + 20; return end   -- nobody nearby - retry in 20 s
  N.greet_at = nil; X.greet[tsid] = day; N.talk_t = now; N.greet_visit = tsid   -- the town has already spoken for this visit (KMM_Nemesis.greet_said)
  if tag == "legend" then X.legend = X.legend or {}; X.legend[tsid] = true end
  if tag == "deed" and dref then dref.said = day end   -- town_talk will not repeat the same deed
  N.say_q(who, { line = line, t = now + 1, talk = true, greet = true })
end
function N.town_talk(C, S)
  local cfg = N.cfg()
  if not cfg.town_talk or N.hlive(N, "talk_off", "KMM_Nemesis.talk") then return end
  local now = os.clock()
  if now - (N.talk_t or -1e9) < cfg.talk_gap_s then return end
  local RU = rawget(_G, "KMM_Rumors")   -- T-010: Rumors decides what the town tells; no second voice on the same news
  if type(RU) == "table" and RU.told_within then
    local okr, told = pcall(RU.told_within, cfg.talk_gap_s)
    if okr and told == true then return end
  end
  local X = N.state(S)
  local pc, px, pz
  pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      if c:getCurrentTownLocation() then local p = c:getPosition(); pc, px, pz = c, p.x, p.z; break end
    end
  end)
  if not pc then return end
  local day = N.day(C)
  local dd
  for _, d in ipairs(X.deeds or {}) do
    local age = day - d.day
    if not d.said and age >= cfg.talk_min_days and age <= cfg.talk_max_days and (d.x - px) ^ 2 + (d.z - pz) ^ 2 < cfg.talk_r ^ 2 then dd = d; break end
  end
  local intel = not dd and N.intel_line(S, X, day)
  if not (dd or intel) then return end
  N.talk_t = now - cfg.talk_gap_s + 20   -- no speaker - retry in 20 s
  local best = N.town_speaker(px, pz, dd and dd.fid)   -- a deed against a faction - first its resident
  if not best then return end
  N.talk_t = now
  if intel then
    X.intel_day = day
    N.say_q(best, { line = intel, t = now + 2, talk = true })
    return
  end
  dd.said = day
  local line = string.format(N.pick(N.TALK[dd.k]), dd.who)
  local ttl = N.title(C)
  if ttl and math.random() < 0.5 then line = ttl:gsub("^%l", string.upper) .. ", is it? " .. line end
  N.say_q(best, { line = line, t = now + 2, talk = true })
end
function N.squad_alive()   -- live ones of ours: a list of characters
  local L = {}
  pcall(function()
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local okd, dn = pcall(function() return pc:isDead() or pc:isDown() end)
      if okd and not dn then L[#L + 1] = pc end
    end
  end)
  return L
end
function N.ambient_line(C, S, L)   -- what to say now: (key, string) or nil
  local cfg = N.cfg()
  local X = N.state(S)
  X.amb = X.amb or {}
  local A = X.amb
  local okp, p = pcall(function() return L[1]:getPosition() end)
  if not (okp and p) then return nil end
  local px, pz = p.x, p.z
  local day = N.day(C)
  local CF = C and C.cfg and C.cfg() or {}
  local TI = CF.town_info or {}
  local E = S.events or {}
  for i = #E, math.max(1, #E - 300), -1 do   -- the place of a recent fight (not a break by day: event days in the journal are not strictly ordered)
    local ev = E[i]
    if ev.type == "caravan_lost" and ev.by ~= "player" and ev.x and not A["ev" .. tostring(ev.id)] and (ev.day or 0) >= day - 1
       and (ev.x - px) ^ 2 + (ev.z - pz) ^ 2 < cfg.amb_site_r ^ 2 and ev.attacker and ev.attacker ~= "" then   -- a caravan wreck nearby (Traces)
      A["ev" .. tostring(ev.id)] = true
      return "wreck", string.format(N.pick(N.AMB.wreck), ev.attacker)
    end
    local I = ev.town_sid and TI[ev.town_sid]
    if N.AMB_EV[ev.type] and (ev.day or 0) >= day - cfg.amb_site_days and I and I.x and not A["ev" .. tostring(ev.id)]
       and (I.x - px) ^ 2 + (I.z - pz) ^ 2 < cfg.amb_site_r ^ 2 and N.capture_confirmed(C, ev) then
      A["ev" .. tostring(ev.id)] = true
      return "site", string.format(N.pick(N.AMB.site), ev.town_name or I.name or "this place")
    end
  end
  local T = rawget(_G, "KMM_Tempo")
  local TC = T and T.cfg or {}
  local dir, full = TC.hunger_dir or -1, TC.hunger_full or 300
  local dk = math.floor(day)
  if (A.hungry_day or -1) < dk then   -- hunger: once per game day
    local n = 0
    for _, pc in ipairs(L) do
      local okh, h = pcall(function() return pc:getMedical().hunger end)
      if okh and type(h) == "number" and h >= 0 and h <= 1.5 * full then
        if (dir < 0 and h < cfg.amb_hungry * full) or (dir > 0 and h > (1 - cfg.amb_hungry) * full) then n = n + 1 end
      end
    end
    if n * 2 >= #L and n > 0 then A.hungry_day = dk; return "hungry", N.pick(N.AMB.hungry) end
  end
  if N.cfg().scars then   -- scar: a live one of ours recalls where he lay (once per scar)
    local X2 = N.state(S)
    for _, pc in ipairs(L) do
      local okn, nm = pcall(function() return pc:getName() end)
      local sc = okn and nm and X2.scars and X2.scars[nm]
      if sc and day - sc.day >= cfg.scar_days then
        X2.scars[nm] = nil
        return "scar", string.format(N.pick(N.AMB.scar), sc.place), pc
      end
    end
  end
  if cfg.night then   -- night outside a town: once per night
    local okh, hh = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalHours() end)
    if okh and type(hh) == "number" then
      local h = hh % 24
      local nightk = math.floor((hh - cfg.night_to) / 24)   -- 22:00 of day d and 03:00 of day d+1 - one night
      local okt, inT = pcall(function() return L[1]:getCurrentTownLocation() ~= nil end)
      if (h >= cfg.night_from or h < cfg.night_to) and okt and not inT and A.night_k ~= nightk then
        A.night_k = nightk
        return "night", N.pick(N.AMB.night)
      end
    end
  end
  local K = rawget(_G, "KMM_Stock")
  if K and K.stock then   -- the town underfoot: siege / empty counters, once per 3 days per town
    local okt, tsid = pcall(function() local t = L[1]:getCurrentTownLocation(); local gd = t and (t:getGameData() or t.data); return gd and gd.stringID end)
    if okt and tsid and dk - (A["t" .. tsid] or -1000) >= 3 then
      local okst, st = pcall(K.stock, tsid)
      local tn = (TI[tsid] and TI[tsid].name) or "this town"
      if okst and st and st.siege then A["t" .. tsid] = dk; return "siege", string.format(N.pick(N.AMB.siege), tn) end
      local okl, lv = pcall(K.level, tsid, "food")
      if okl and type(lv) == "number" and lv >= 0 and lv < cfg.amb_stock_low then A["t" .. tsid] = dk; return "empty", string.format(N.pick(N.AMB.empty), tn) end
    end
  end
  return nil
end
function N.scars(C, S, D)   -- poll of ours: went down/got up; a scar = the place where he lay
  local cfg = N.cfg()
  if not cfg.scars then return end
  local X = N.state(S)
  X.scars = X.scars or {}
  N.downs = N.downs or {}
  local day = N.day(C)
  local seen = {}
  pcall(function()
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local okn, nm = pcall(function() return pc:getName() end)
      local okd, dn = pcall(function() return pc:isDown() and not pc:isDead() end)
      if okn and nm and okd then
        seen[nm] = true
        local was = N.downs[nm]
        if dn and not was then
          local okp, p = pcall(function() return pc:getPosition() end)
          local t = okp and p and N.where(D, p.x, p.z)
          N.downs[nm] = { place = t and t.name or nil }
        elseif not dn and was then
          N.downs[nm] = nil
          if was.place then
            local n = 0; for _ in pairs(X.scars) do n = n + 1 end
            if n < cfg.scar_max then X.scars[nm] = { place = was.place, day = day } end
          end
          if os.clock() - (N.up_t or -1e9) > 60 and math.random() < cfg.scar_up_p then N.up_t = os.clock(); N.say_q(pc, { line = N.pick(N.AMB.up), t = os.clock() + 2, banter = true, amb = "up" }) end
        end
      end
    end
  end)
  for nm in pairs(N.downs) do if not seen[nm] then N.downs[nm] = nil end end
end
function N.ambient(C, S)
  local cfg = N.cfg()
  if not cfg.ambient or N.hlive(N, "amb_off", "KMM_Nemesis.ambient") then return end
  local now = os.clock()
  if now - (N.amb_t or -1e9) < cfg.amb_gap_s or now - (N.banter_t or -1e9) < cfg.amb_after_banter_s then return end
  N.amb_t = now - cfg.amb_gap_s + 30   -- recheck in 30 s if there is nothing to say
  local L = N.squad_alive()
  if #L == 0 then return end
  local k, line, who = N.ambient_line(C, S, L)
  if not line then return end
  N.amb_t = now
  N.say_q(who or L[math.random(#L)], { line = line, t = now + 1, banter = true, amb = k })
end
function N.banter(typ, deed)   -- one of the player's squad comments on the deed; the speaker is not the one named in the event - any live one nearby
  local cfg = N.cfg()
  local L = N.BANTER[typ]
  local TL = cfg.traits and typ and true
  if not (cfg.banter and (L or TL)) or math.random() >= cfg.banter_p then return end
  local now = os.clock()
  if now - (N.banter_t or -1e9) < cfg.banter_gap_s then return end
  local pick, n, tp, tn, tline = nil, 0, nil, 0, nil
  pcall(function()
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local okd, dn = pcall(function() return pc:isDead() or pc:isDown() end)
      if okd and not dn then
        n = n + 1; if math.random(1, n) == 1 then pick = pc end   -- an equiprobable pick without a list
        if cfg.traits then
          local okn, nm = pcall(function() return pc:getName() end)
          local tr = okn and N.trait_of(nm)
          local tl = tr and (deed and N.TRAITS[tr][typ .. "_" .. deed] or N.TRAITS[tr][typ])
          if tl then tn = tn + 1; if math.random(1, tn) == 1 then tp, tline = pc, N.pick(tl) end end
        end
      end
    end
  end)
  local line
  if tp and (not L or math.random() < cfg.trait_p) then pick, line = tp, tline
  elseif L then line = N.pick(L) end
  if not (pick and line) then return end
  N.banter_t = now
  N.say_q(pick, { line = line, t = now + cfg.banter_delay_s, banter = true, trait = tp == pick or nil })
end

function N.epoch() local g = rawget(_G, "KMM_Gov"); local ok, e = pcall(function() return g.epoch() end); return ok and e or 0 end   -- T-017: world epoch of the load gate

-- counting the player's blows --------------------------------------------------------------------------------------------------------
function N.on_player_hit(victim, attacker)
  if N.dn() then return end
  local ok, err = pcall(function()
    local okan, isan = pcall(function() return victim:isAnimal() end)
    if okan and isan == true then return end   -- a beast is no rival candidate
    local okn, nm = pcall(function() return victim:getName() end)
    local okf, fid = pcall(function() local f = victim:getFaction(); local gd = f and (f:getData() or f.data); return gd and gd.stringID end)
    if not (okn and nm and okf and fid) then return end
    local key = tostring(fid) .. "|" .. tostring(nm)
    local c = N.cand[key]
    local now = os.clock()
    if not c then
      local nc = 0; for _ in pairs(N.cand) do nc = nc + 1 end
      if nc >= 40 then return end
      local okl, lead = pcall(function() local pl = victim:getPlatoon(); return pl and pl:getSquadLeader() == victim end)
      local okp, p = pcall(function() return victim:getPosition() end)
      c = { hd = N.hand_of(victim), n = nm, fid = fid, first = now, hits = 0, lead = okl and lead == true, x = okp and p and p.x, z = okp and p and p.z,
            pn = nil }
      local oka, an = pcall(function() return attacker:getName() end)
      c.pn = oka and an or nil
      local oks, sid = pcall(function() local gd = victim:getGameData(); return gd and gd.stringID end)
      c.sid = oks and sid or nil
      N.cand[key] = c
    end
    c.hits = c.hits + 1
    c.last = now
  end)
  if not ok then N.fail("on_player_hit", err) else N.hdone("KMM_Nemesis.module") end
end

-- NPC BRAIN (2026-11-17, playtest: "Nemesis - brains for NPCs and their growth independent of the player"). The conductor hook: an NPC hits an NPC
-- of another faction -> N.on_npc_hit (handles, not pointers). Tick: the victim went down (isDown) or is dead (isDead), and the last
-- hitter stands -> a victory to him. Growth by vanilla levers: a nickname (setName) after npc_name_wins victories; at rank 2
-- a permanent squad (KMM_Traces registry, pool nemesis) - the core's fight experience stays in the world and the NPC can be met again; a killing of
-- a lawful faction by a bandit -> the core's bounty (crimes:unfairAddToBounty, Outlaws crash probe); news into the chronicle and rumours.
-- The death of a famed one: his fame passes to the winner. The player put down a famed one -> the rival's chance is a rank higher.
-- Registry S.ext.nemesis.npc (no more than npc_max). An NPC-vs-NPC fight happens only in a loaded zone - that is, near the player.
N.NPC_EPI = {
  kill = { "the Butcher", "Red-Hands", "Gravedigger", "the Reaper", "Bonecutter" },
  ko   = { "the Breaker", "Ironfist", "the Hammer", "Skullcracker", "the Anvil" },
}
N.nf, N.nf_n, N.nw = {}, 0, {}   -- session fights: [victim handle] = {vh, ah, ak, af, vf, last, x, z}; victories of nameless ones [handle] = {w, k}
function N.hstr(hd) local ok, s = pcall(function() return hd:toString() end); return (ok and type(s) == "string" and s ~= "") and s or nil end
function N.fid_of(ch) local ok, f = pcall(function() local fo = ch:getFaction(); local gd = fo and (fo:getData() or fo.data); return gd and gd.stringID end); return ok and f or nil end
function N.npc_char(hd) local ok, ch = pcall(function() return hd and hd:isValid() and hd:getCharacter() end); return (ok and ch) or nil end
-- T-017: nothing kept between ticks holds a Character: queued lines and fight candidates hold the handle (a value), resolved
-- at use. pcall does not stop an access violation on an object the engine has freed.
function N.hand_of(ch) local ok, hd = pcall(function() return ch:getHandle() end); return (ok and hd) or nil end
function N.say_q(speaker, e)   -- queue a line: e = { line, t, ev, ... }
  e.hd = N.hand_of(speaker)
  if e.hd then N.said[#N.said + 1] = e end
end
function N.sync(S)   -- another save or world (new state table or new load-gate epoch): queued lines, candidates and fights are forgotten
  local ep = N.epoch()
  if N.live_S == S and N.live_E == ep then return end
  if N.live_E ~= nil and N.live_E ~= ep then
    local hands = {}
    for _, s in ipairs(N.said) do hands[#hands + 1] = s.hd end
    for _, c in pairs(N.cand) do if c.hd then hands[#hands + 1] = c.hd end end
    pcall(function() rawget(_G, "KMM_Gov").held_report(hands) end)
  end
  N.said, N.cand, N.live_S, N.live_E, N.nf, N.nf_n, N.nw = {}, {}, S, ep, {}, 0, {}
end
function N.on_npc_hit(victim, attacker)
  if N.dn() or N.cfg().npc_brain == false or N.hlive(N, "npc_off", "KMM_Nemesis.npc") then return end
  local ok, err = pcall(function()
    local okh, vh = pcall(function() return victim:getHandle() end)
    local vk = okh and vh and N.hstr(vh)
    if not vk then return end
    local now = os.clock()
    local f = N.nf[vk]
    if f and now - f.last < 0.5 then return end   -- a series of blows: one record per half second is enough
    local af, vf = N.fid_of(attacker), N.fid_of(victim)
    if not (af and vf) or af == vf then return end
    local C = rawget(_G, "KMM_Conductor")
    local S = C and C.state and C.state()
    if not (S and S.F and S.F[af]) then return end   -- the winner is from the world's factions (not an animal, not the player)
    local oka, ah = pcall(function() return attacker:getHandle() end)
    local ak = oka and ah and N.hstr(ah)
    if not ak then return end
    if not f then
      if N.nf_n >= N.cfg().npc_track_max then return end
      local okp, p = pcall(function() return victim:getPosition() end)
      f = { vh = vh, vf = vf, x = okp and p and p.x, z = okp and p and p.z }
      N.nf[vk] = f; N.nf_n = N.nf_n + 1
    end
    f.ah, f.ak, f.af, f.last = ah, ak, af, now
  end)
  if not ok then N.hbad(N, "npc_off", "KMM_Nemesis.npc", "npc brain", err) end
end
function N.npc_reg(S) local X = N.state(S); X.npc = X.npc or {}; return X.npc end
function N.npc_ev(C, typ, r, vf, text, x, z)
  local ev = { type = typ, a = r.f, b = vf, leader_name = r.n, text = text, x = x, z = z }
  pcall(C.emit, ev)
  N.log(typ .. ": " .. text)
end
function N.npc_step(C, S, D)
  local cfg = N.cfg()
  local now = os.clock()
  for vk, f in pairs(N.nf) do
    if now - f.last >= cfg.npc_linger_s then
      local v = N.npc_char(f.vh)
      local dead, down = false, false
      if v then
        local okd, d = pcall(function() return v:isDead() end)
        dead = okd and d == true
        if not dead then local okw, w = pcall(function() return v:isDown() end); down = okw and w == true end
      end
      if dead or down or not v or now - f.last > cfg.npc_forget_s then
        N.nf[vk] = nil; N.nf_n = N.nf_n - 1
        local a = (dead or down) and N.npc_char(f.ah)
        if a then
          local oks, up = pcall(function() return not a:isDead() and not a:isDown() end)
          if oks and up == true then N.npc_win(C, S, D, a, f, v, dead) end
        end
      end
    end
  end
end
function N.npc_trim(R, keep)   -- the registry is full: the oldest of the lowest rank leaves (except keep)
  local wk, wr = nil, nil
  for k, r in pairs(R) do
    if r ~= keep and (not wr or (r.r or 1) < (wr.r or 1) or ((r.r or 1) == (wr.r or 1) and (r.ld or 0) < (wr.ld or 0))) then wk, wr = k, r end
  end
  if wk then N.npc_unpersist(R[wk]); R[wk] = nil end
end
function N.npc_win(C, S, D, a, f, v, dead)
  local cfg = N.cfg()
  local R = N.npc_reg(S)
  local okn, an = pcall(function() return a:getName() end)
  if not (okn and type(an) == "string" and an ~= "") then return end
  local okv, vn = pcall(function() return v:getName() end)
  vn = (okv and type(vn) == "string" and vn ~= "") and vn or "a stranger"
  local day = N.day(C)
  local gain = 1
  local vkey = f.vf .. "|" .. vn
  local vr = R[vkey]
  if vr then   -- a famed one was defeated: his fame passes to the winner
    gain = gain + 2 * (vr.r or 1)
    if dead then
      R[vkey] = nil
      N.npc_unpersist(vr)   -- T-004: only our own registry key; "own" (town residents, permanent before us) is not released
      N.npc_ev(C, "nemesis_npc_fell", vr, f.af, string.format("%s fell to %s of %s near %s.", vr.n, an, N.fthe(C, f.af), vr.at or "the wastes"), f.x, f.z)
    end
  end
  local key = f.af .. "|" .. an
  local r = R[key]
  if not r then
    local t = N.nw[f.ak] or { w = 0, k = 0 }
    t.w = t.w + gain; if dead then t.k = t.k + 1 end
    N.nw[f.ak] = t
    if t.w < cfg.npc_name_wins then return end
    N.nw[f.ak] = nil
    r = N.npc_name(C, S, D, a, an, f, t, R)
    if not r then return end
  else
    r.w = r.w + gain
    if dead then r.k = r.k + 1 end
  end
  r.ld = day
  r.vs = r.vs or {}
  r.vs[f.vf] = (r.vs[f.vf] or 0) + 1
  if dead then N.npc_bounty(C, a, r, f) end
  local nr = (r.w >= cfg.npc_rank3 and 3) or (r.w >= cfg.npc_rank2 and 2) or 1
  if nr > (r.r or 1) then
    r.r = nr
    if nr >= 2 then N.npc_persist(S, a, r) end
    local txt = nr >= 3
      and string.format("%s of %s is spoken of as a legend now: %d beaten, %d dead, the last near %s.", r.n, N.fthe(C, r.f), r.w, r.k, r.at or "the wastes")
      or string.format("%s of %s keeps winning: %d beaten near %s. People step aside now.", r.n, N.fthe(C, r.f), r.w, r.at or "the wastes")
    N.npc_ev(C, "nemesis_npc_rise", r, f.vf, txt, f.x, f.z)
  end
end
function N.npc_name(C, S, D, a, an, f, t, R)
  local cfg = N.cfg()
  local n = 0; for _ in pairs(R) do n = n + 1 end
  if n >= cfg.npc_max then N.npc_trim(R) end
  local base, gen = N.base_name(an)
  local deed = (t.k * 2 >= t.w) and "kill" or "ko"
  local epi = N.pick(N.NPC_EPI[deed])
  local nn = an
  if gen then   -- a nameless one ("Hungry Bandit"): its own name with a nickname; a named one (and a unique vanilla) does not change the name
    nn = base .. " " .. epi
    if R[f.af .. "|" .. nn] or not pcall(function() a:setName(nn) end) then return nil end
  end
  local okp, p = pcall(function() return a:getPosition() end)
  local town = okp and p and N.where(D, p.x, p.z)
  local r = { n = nn, e = (not gen) and epi or nil, f = f.af, w = t.w, k = t.k, r = 1, d = deed, at = (town and town.name) or "the wastes", day = N.day(C) }
  R[f.af .. "|" .. nn] = r
  local shown = gen and nn or (nn .. ", called " .. epi .. ",")
  N.npc_ev(C, "nemesis_npc_named", r, f.vf, string.format("%s of %s earned a name near %s: %d of %s beaten so far.", shown, N.fthe(C, f.af), r.at,
           t.w, N.fthe(C, f.vf)), f.x, f.z)
  return r
end
function N.npc_persist(S, a, r)   -- rank 2: the squad is permanent - the core keeps it off screen, fight experience is not lost (Traces registry, pool nemesis)
  if r.pk then return end
  -- Character:getPlatoon() gives the ActivePlatoon; the Platoon (getPlatoonStringID, isPersistentSquad, the Traces key) is its .me
  -- (30.11 21:37: "no platoon key" for Braro the Anvil, the key was asked of the ActivePlatoon). Read by the character handle now.
  local okp, pl = pcall(function() local ap = a:getPlatoon(); return ap and (ap.me or ap) end)
  if not (okp and pl) then return end
  local oki, was = pcall(function() return pl:isPersistentSquad() end)
  if oki and was == true then r.pk = "own"; return end   -- town residents and permanent core squads are already held: not ours, not released
  local T = rawget(_G, "KMM_Traces")
  if type(T) ~= "table" or not T.claim then return end
  local okc, k, why = pcall(T.claim, pl, r.f, "nemesis_npc", "nemesis")
  if okc and k then r.pk = k; N.log("npc persistent ok " .. r.n .. " (key " .. tostring(k) .. ")")
  else N.log("npc persistent FAIL " .. r.n .. ": " .. tostring(okc and why or k)) end
end
function N.npc_unpersist(r)   -- the record left the registry (died/pushed out): the registry key is released, the "own" marker - no
  if not (r and r.pk and r.pk ~= "own") then return end
  local T = rawget(_G, "KMM_Traces")
  if type(T) == "table" and T.release then pcall(T.release, r.pk) end
  r.pk = nil
end
function N.npc_bounty(C, a, r, f)   -- a bandit killed a person of a lawful faction: its guards announce the core's bounty
  local O = rawget(_G, "KMM_Outlaws")
  local OM = type(O) == "table" and O._M
  if not (OM and OM.law and OM.probe_call and O.lawful) then return end
  local okl, lv = pcall(O.lawful, f.vf)
  local oka, la = pcall(O.lawful, f.af)
  if not (okl and lv == true and oka and la == false) then return end
  local okf, lf = pcall(OM.law, f.vf)
  if not (okf and lf) then return end
  local amt = math.floor(N.cfg().npc_bounty * (r.r or 1))
  local okc, added = false, false
  if OM.engine_add then
    local oka, result = pcall(OM.engine_add, a, lf, amt)
    okc, added = oka, result == true
  end
  if okc and added then
    r.b = (r.b or 0) + amt
    N.log(string.format("npc bounty %s +%d (%s)", r.n, amt, tostring(lf)))
  end
end

-- named bounty hunters ------------------------------------------------------------------------------------------------
function N.hunters(S) local X = N.state(S); X.hunters = X.hunters or {}; return X.hunters end
function N.hunter_name() return N.pick(N.SYL_A) .. N.pick(N.SYL_B) .. " " .. N.pick(N.HT) end
function N.hunter_key(S, name)
  for fid, h in pairs(N.hunters(S)) do if h.n == name then return fid end end
  return nil
end
function N.hunt_bonus(hfid)   -- called by KMM_Traces before choosing the hunt tier
  if N.dn() or not N.cfg().hunters then return 0 end
  local C = rawget(_G, "KMM_Conductor")
  local S = C and C.state()
  local h = S and N.hunters(S)[hfid]
  return h and math.min(N.cfg().hunter_max_bonus, h.wins or 0) or 0
end
function N.on_hunt(pl, hfid, client, amount)   -- called by KMM_Traces: the hunters' squad has spawned
  if N.dn() or not N.cfg().hunters then return end
  local C = rawget(_G, "KMM_Conductor")
  local S = C and C.state()
  if not S then return end
  local H = N.hunters(S)
  local day = N.day(C)
  local h = H[hfid]
  if not h then h = { n = N.hunter_name(), fid = hfid, met = 0, wins = 0, day = day }; H[hfid] = h end
  local okl, leader = pcall(function() return pl:getSquadLeader() end)
  if not (okl and leader) then return end
  pcall(function() leader:setName(h.n) end)
  local line, hev
  if h.met == 0 and h.heir_of then line = string.format(N.pick(N.SAY.hunt_heir), h.heir_of)
  elseif (h.wins or 0) > 0 and h.place then line = string.format(N.pick(N.SAY.hunt_again), h.place)
  else line = string.format(N.pick(N.SAY.hunt_first), math.floor(tonumber(amount) or 0)); hev = "EV_BOUNTY_SPOTTED" end   -- a general cause - a vanilla line
  h.met = h.met + 1; h.last = day
  N.say_q(leader, { line = line, t = os.clock() + N.cfg().say_delay_s, ev = hev })
  if (h.wins or 0) > 0 then N.remember(leader, "LT_DEFEATED_MY_SQUAD_ONCE") end
  local okn, fname = pcall(C.name, hfid)
  -- T-010 (1): KMM_Traces owns the bounty hunt event; Nemesis gives it the name and the line (no second event on the bus)
  local text = string.format("%s, hunter of %s, is on the trail of the Nameless%s.", h.n, okn and fname or "a band", h.met > 1 and " again" or "")
  local ttl = N.title(C)
  if ttl then text = text:gsub("([Tt]he Nameless)", "%1 they call " .. ttl, 1) end
  N.log("nemesis_hunter: " .. text)
  N.banter("nemesis_hunter")
  return { leader_name = h.n, met = h.met, wins = h.wins, text = text }
end
function N.hunter_cand(C, S, D, hk, key, c, dead, near, down_now)   -- outcome of a fight with a named hunter
  local cfg = N.cfg()
  local H = N.hunters(S)
  local h = H[hk]
  local now = os.clock()
  if dead then
    N.cand[key] = nil
    local heir = { n = N.hunter_name(), fid = hk, met = 0, wins = 0, day = N.day(C), heir_of = h.n }
    H[hk] = heir
    local X = N.state(S); X.hunters_dead = (X.hunters_dead or 0) + 1
    N.emit(C, nil, "nemesis_hunter_dead", string.format("The bounty hunter %s was killed by the Nameless. %s takes up the warrant.", h.n, heir.n),
           { leader_name = h.n, a = hk, heir = heir.n })
  elseif now - (c.last or c.first) > cfg.linger_s and not (near and down_now) then
    N.cand[key] = nil
    if c.hits >= cfg.min_hits and c.down then
      local t, rg = N.where(D, c.x, c.z)
      h.wins = (h.wins or 0) + 1; h.place = (t and t.name) or rg or h.place
      N.emit(C, nil, "nemesis_hunter_beaten", string.format("The bounty hunter %s was beaten by the Nameless near %s and swears to collect.", h.n, h.place or "the road"),
             { leader_name = h.n, a = hk, wins = h.wins, x = c.x, z = c.z })
    end
  end
end

-- fight outcome -------------------------------------------------------------------------------------------------------------------
-- T-010 (2): victims whose revenge world state exists in the data (revenge.json <- tools/streams/synergy.py); no file -> nobody (old behaviour)
function N.revenge_owned(C, name)
  if N.cfg().avenger_skip_data == false or not name then return false end
  if N.revenge_set == nil then
    local okf, fj = pcall(function() return C.read_json and C.read_json("revenge.json", KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/revenge.json")) end)
    N.revenge_set = (okf and type(fj) == "table" and type(fj.victims) == "table") and fj.victims or false
  end
  if not N.revenge_set then return false end
  local nm = tostring(name):gsub("_", " "):gsub('"', ""):gsub("^[%s']+", ""):gsub("[%s']+$", ""):gsub("%s+", " ")
  return N.revenge_set[nm] ~= nil
end
function N.resolve(M, O, D, C, S)
  local cfg = N.cfg()
  local now = os.clock()
  local px, pz = N.player_pos()
  for key, c in pairs(N.cand) do
        -- we address the character only while the player is near (he is surely loaded); the player left - we decide by what is already known
    local near = px and c.x and ((px - c.x) ^ 2 + (pz - c.z) ^ 2) < cfg.near_r ^ 2 and now - c.first < cfg.max_wait_s
    local dead, down_now = false, false
    if near then
      local who = N.npc_char(c.hd)   -- T-017: unloaded or gone -> both reads fail, the fight is decided by what is already known
      local okd, d = pcall(function() return who:isDead() end)
      local okw, w = pcall(function() return who:isDown() end)
      dead = okd and d == true
      down_now = okw and w == true
      if down_now then c.down = true end
    end
    if dead and C.leader_fell and N.cfg().leaders ~= false then local okl, lev = pcall(C.leader_fell, c.sid, c.n, "killed", true); if okl and lev then N.log("leader_fell: " .. tostring(lev.text)); N.banter("leader_fell"); N.deed_add(C, "leader_fell", lev.leader_name, c.x, c.z); N.count(S, "leaders") end end   -- a town leader: the world model learns
    local hk = N.cfg().hunters and N.hunter_key(S, c.n)
    if hk then N.hunter_cand(C, S, D, hk, key, c, dead, near, down_now)
    elseif dead then
      N.cand[key] = nil
      local fr = N.npc_reg(S)[c.fid .. "|" .. c.n]
      if fr then
        N.npc_reg(S)[c.fid .. "|" .. c.n] = nil
        N.npc_unpersist(fr)
        N.npc_ev(C, "nemesis_npc_fell", fr, c.fid, string.format("%s, who beat %d in %s's name, was cut down by the Nameless near %s.", fr.n, fr.w or 0,
                 N.fthe(C, fr.f), fr.at or "the wastes"), c.x, c.z)
      end
      local r = O and N.find(O, c.n)
      if r then
        M.die(C, O, D, M.cfg(), r, N.day(C), "was cut down by the Nameless")   -- through KMM_Outlaws: the replacement into the queue + N.on_dead
      elseif N.gone and N.gone[c.n] then
        N.gone[c.n] = nil
      elseif c.hits >= cfg.min_hits and N.revenge_owned(C, c.n) then
        N.skipped_avenger = (N.skipped_avenger or 0) + 1   -- T-010 (2): data owns the revenge for this boss (campaign + world state)
        N.log(string.format("avenger skipped: %s - revenge for him is a faction campaign in the data (synergy), no second avenger", tostring(c.n)))
      elseif c.hits >= cfg.min_hits and math.random() < cfg.avenger_p * (c.lead and cfg.leader_mult or 1) then
        N.make(M, O, D, C, S, c, "avenger")
      end
    elseif now - (c.last or c.first) > cfg.linger_s and not (near and down_now) then   -- lying near the player - not decided yet
      N.cand[key] = nil
      if c.hits >= cfg.min_hits or c.beat then
        if c.down then N.count(S, "spared") end
        local r = O and N.find(O, c.n)
                -- outcome: the player put him down -> spared; he stood, and a player's own went down by his hand or his gang's -> beat (reverse memory);
                -- a player's own went down from someone else -> no rival (not "fled"); none of ours went down -> fled
        local deed = c.down and "spared" or (c.beat and "beat") or (not c.plost and "fled") or nil
        if r and deed == "beat" then N.beat_again(C, r, c)
        elseif r then N.again(M, O, D, C, S, r, c)   -- survived a meeting with the player again (as before)
        elseif deed then
          local p = (deed == "spared" and cfg.rival_p_spared or deed == "beat" and cfg.rival_p_beat or cfg.rival_p_fled) * (c.lead and cfg.leader_mult or 1)
          if N.poor(C) then p = p * cfg.weak_rival_mult end   -- a weak poor player: the spiral of rivals is slower
          if deed ~= "fled" and (N.state(S).born or 0) == 0 then p = math.max(p, cfg.first_rival_p or 0) end
          local fr = N.npc_reg(S)[c.fid .. "|" .. c.n]   -- a famed NPC: the chance is a rank higher
          if fr then p = p * (1 + (fr.r or 1) * cfg.npc_rival_mult); c.famed = fr end
          if math.random() < p then N.make(M, O, D, C, S, c, deed)
          else N.log(string.format("rival_roll: %s deed=%s p=%.2f - no rival", tostring(c.n), deed, p)) end
        end
      end
    end
  end
end
function N.make(M, O, D, C, S, c, deed)
  local cfg = N.cfg()
  local X = N.state(S)
  local day = N.day(C)
  local maxr = cfg.max_rivals
  if N.poor(C) then maxr = math.min(maxr, cfg.weak_max_rivals) end   -- a weak poor player: no more than weak_max_rivals live rivals
  if #N.rivals(O) >= maxr or day - X.last_new < cfg.cooldown_days then
    N.log(string.format("nemesis_skip: %s deed=%s rivals=%d/%d", tostring(c.n), tostring(deed), #N.rivals(O), maxr))
    return nil
  end
  local t, rg = N.where(D, c.x, c.z)
  if not rg then return nil end
  local gang = (D.gangs and D.gangs[c.fid]) and c.fid or nil
  local o = M.born(C, O, D, day, rg, gang, nil, true)   -- quiet: the rival is told once, as nemesis_born under his final name
  if not o then return nil end
  local base, gen = N.base_name(c.n)
  local place = (t and t.name) or rg
  if deed == "avenger" then
    o.n = N.pick(N.SYL_A) .. N.pick(N.SYL_B) .. " Oathsworn"
  elseif c.famed then   -- a famed NPC becomes the player's rival with his own name
    o.n = c.famed.e and (c.n .. " " .. c.famed.e) or c.n
    N.npc_reg(S)[c.fid .. "|" .. c.n] = nil
    N.npc_unpersist(c.famed)
  else
    o.n = base .. " " .. N.pick(N.EPI[deed])
  end
  o.ek = "grudge"   -- the nickname is already earned by the meeting with the player
  o.pg = { deed = deed, place = place, day = day, base = (deed == "avenger") and nil or c.n, dead = (deed == "avenger") and c.n or nil,
           gen = gen, met = 1, pn = c.pn }
  o.t = math.max(o.t, c.lead and 1 or 0)
  X.last_new = day; X.born = X.born + 1
  local txt
  if deed == "avenger" then
    txt = string.format("%s has sworn on the grave of %s to find the Nameless who killed him near %s.", o.n, c.n, place)
  elseif deed == "spared" then
    txt = string.format("%s was left for dead by the Nameless near %s. He got up. Now he asks about them in every bar.", o.n, place)
  elseif deed == "escaped" then
    txt = string.format("%s broke the chains the Nameless put on him near %s. He has not forgotten the collar.", o.n, place)
  elseif deed == "beat" then
    txt = string.format("%s beat the Nameless into the dirt near %s and walked off laughing. He tells it in every bar.", o.n, place)
  else
    txt = string.format("%s fled from the Nameless near %s and swore it was the last time. He is gathering a crew.", o.n, place)
  end
  N.emit(C, o, "nemesis_born", txt, { deed = deed, place = place, x = c.x, z = c.z })
  return o
end
function N.beat_again(C, r, c)   -- the rival put the player down again: one more line in his legend (without a tier growth - he is stronger anyway)
  r.pg.won = (r.pg.won or 0) + 1
  local _, _, D = N.outlaws()
  local t, rg = N.where(D, c.x, c.z)
  r.pg.wplace = (t and t.name) or rg or r.pg.wplace
  N.emit(C, r, "nemesis_beat_again", string.format("%s beat the Nameless again near %s. He has lost count of how many times.", r.n, r.pg.wplace or "the road"),
         { won = r.pg.won, x = c.x, z = c.z })
end
-- REVERSE MEMORY "who put you down": one of the player's was on his feet and went down -> the winner from vanilla Character.lastGuyWhoDefeatedMe (hand).
-- The winner is alive, not the player, and not farther than beat_win_r from the downed one (the field keeps the last winner, so only the transition "stood -> went down").
-- He and his gang (the same faction, nearby) are among the candidates: c.beat; no candidate (the player did not hit him min_hits times) - one is created. Any downed one of ours
-- marks all candidates nearby c.plost: "fled from the Nameless" is no longer true for them.
function N.beat_scan(C, S)
  local cfg = N.cfg()
  local now = os.clock()
  local bt = N.beat_t or -1e9
  if now >= bt and now - bt < cfg.beat_scan_s then return end
  N.beat_t = now
  if N.pcup_S ~= S or N.pcup_E ~= N.epoch() then N.pcup_S, N.pcup_E, N.pcup = S, N.epoch(), {} end
  local up = N.pcup
  local seen = {}
  for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
    local okk, k = pcall(function() return pc:getHandle():toString() end)
    if not (okk and type(k) == "string") then local okn, nm = pcall(function() return pc:getName() end); k = okn and nm or nil end
    if k then
      seen[k] = true
      local okd, dn = pcall(function() return pc:isDead() or pc:isDown() or pc:isUnconcious() end)
      if okd and not dn then up[k] = true
      elseif okd and dn and up[k] then
        up[k] = nil
        local okp, px, pz = pcall(function() local p = pc:getPosition(); return p.x, p.z end)
        if okp and px then N.player_lost(pc, px, pz, now) end
      end
    end
  end
  for k in pairs(up) do if not seen[k] then up[k] = nil end end
end
function N.player_lost(pc, px, pz, now)
  local cfg = N.cfg()
  local okw, w = pcall(function() local hd = pc.lastGuyWhoDefeatedMe; return hd and hd:getCharacter() end)
  if not okw then w = nil end
  local okh, hko = pcall(function() return pc:getMedical():isHungerKO() end)   -- went down from hunger - the field keeps the old winner
  if okh and hko == true then w = nil end
  local wn, wf, wx, wz
  if w then
    local okv, ok2 = pcall(function()
      if w:isDead() or w:isPlayerCharacter() then return false end
      local oka, an = pcall(function() return w:isAnimal() end)
      if oka and an == true then return false end   -- 30.11: a beast is no rival (a Great Beak Thing beat Horus and a bandit got the fame)
      local p = w:getPosition()
      if not p or (p.x - px) ^ 2 + (p.z - pz) ^ 2 > cfg.beat_win_r ^ 2 then return false end
      wx, wz = p.x, p.z
      wn = w:getName()
      local f = w:getFaction(); local gd = f and (f:getData() or f.data); wf = gd and gd.stringID
      return wn ~= nil and wf ~= nil
    end)
    if not (okv and ok2) then wn, wf = nil, nil end
    if wn then   -- freshness: the winner is in combat now (isInCombatMode) or has just fought the player (a candidate with a blow not older than linger_s)
      local okc, inc = pcall(function() return w:isInCombatMode(true, true) end)
      local c0 = N.cand[tostring(wf) .. "|" .. tostring(wn)]
      local fought = c0 and c0.hits > 0 and now - (c0.last or c0.first) <= cfg.linger_s
      if not (fought or (okc and inc == true)) then
        N.log(string.format("beaten: stale winner %s (not fighting, no fresh hits) - no rival", tostring(wn)))
        wn, wf = nil, nil
      end
    end
  end
  local pname = "?"; pcall(function() pname = tostring(pc:getName()) end)
  for _, c in pairs(N.cand) do
    if c.x and (c.x - px) ^ 2 + (c.z - pz) ^ 2 < cfg.near_r ^ 2 then
      c.plost = true
      if wf and c.fid == wf then c.beat = true; c.last = now end
    end
  end
  if not wn then N.log(string.format("beaten: %s went down, winner unknown or gone - no rival from this", pname)); return end
  local key = tostring(wf) .. "|" .. tostring(wn)
  local c = N.cand[key]
  if not c then
    local nc = 0; for _ in pairs(N.cand) do nc = nc + 1 end
    if nc >= 40 then return end
    local okl, lead = pcall(function() local pl = w:getPlatoon(); return pl and pl:getSquadLeader() == w end)
    local oks, sid = pcall(function() local gd = w:getGameData(); return gd and gd.stringID end)
    c = { hd = N.hand_of(w), n = wn, fid = wf, first = now, hits = 0, lead = okl and lead == true, x = wx, z = wz, pn = pname, sid = oks and sid or nil }
    N.cand[key] = c
  end
  c.beat, c.plost, c.last = true, true, now
  N.log(string.format("beaten: %s went down to %s (%s)%s", pname, wn, wf, c.lead and " leader" or ""))
end
N.base_fail = 0   -- Outlaws.add_base errors (counted, first one logged)
local function add_base_safe(M, o, amt, deed)
  local ok, err = pcall(M.add_base, o, amt, deed)
  if not ok then
    N.base_fail = N.base_fail + 1
    if N.base_fail == 1 then pcall(N.log, "add_base failed: " .. tostring(err)) end
  end
end
function N.again(M, O, D, C, S, r, c)   -- put down again and left alive again: grows
  r.pg.met = (r.pg.met or 1) + 1
  r.t = math.min(3, r.t + 1)
  add_base_safe(M, r, 1500, true)   -- the amount is written only by Outlaws
  if r.pg.met == 2 then
    r.pg.aka = r.pg.aka or {}
    r.pg.aka[#r.pg.aka + 1] = r.n
    r.n = r.n:match("^(%S+)") .. " " .. N.pick(N.EPI.again)
    if M.rename_live then M.rename_live(r.i, r.n) end   -- a live squad nearby: rename the chief at once (T-017: through KMM_Outlaws, without own pointers)
  end
  N.emit(C, r, "nemesis_again", string.format("%s survived the Nameless again. They say he only gets angrier.", r.n), { met = r.pg.met })
  if r.pg.met >= N.cfg().warlord_met and not r.pg.warlord and r.g and C.warlord_from and N.cfg().warlords then   -- grew into a warlord
    local okw, w = pcall(C.warlord_from, r.g, r.n)
    if okw and w then r.pg.warlord = w; N.log("nemesis_warlord: " .. r.n .. " -> " .. tostring(w)) end
  end
end

-- pursuit (once per game day) ----------------------------------------------------------------------------------------
function N.co_day(M, O, D, C, S, day)   -- a rival company: appearance, bounty interception, meeting
  local cfg = N.cfg()
  if not cfg.company then return end
  local X = N.state(S)
  local rivals = N.rivals(O)
  if not X.co then
    if #rivals == 0 and not X.title then return end   -- the player is not noticeable yet
    local fid
    for _, want in ipairs(cfg.co_factions) do
      for f in pairs(S.F) do
        local okn, nm = pcall(function() return C.cfg().factions[f].name end)
        if okn and nm == want and M.tier_sid(D, f, 1) and not fid then fid = f end
      end
    end
    if not fid then return end
    X.co = { n = N.pick(N.CO_NAMES), cap = N.pick(N.SYL_A) .. N.pick(N.SYL_B), fid = fid, kills = 0, met = 0, day = day }
    N.emit(C, nil, "nemesis_company", string.format("%s, a crew of %s under %s, has taken an interest in the same bounties as the Nameless.",
           X.co.n, C.name(fid), X.co.cap), { leader_name = X.co.cap, a = fid })
    return
  end
  local co = X.co
  for _, r in ipairs(rivals) do   -- interception: no more than one per day
    if math.random() < cfg.co_steal_p then
      co.kills = co.kills + 1; co.last_kill = r.n
      local nm = r.n
      pcall(M.die, C, O, D, M.cfg(), r, day, "was hunted down by " .. co.n)
      N.emit(C, nil, "nemesis_co_kill", string.format("%s of %s collected the bounty on %s before the Nameless could.", co.cap, co.n, nm),
             { leader_name = co.cap, a = co.fid, victim = nm })   -- ptr: key (a name)
      break
    end
  end
  if day - (co.last_meet or -1000) >= cfg.co_meet_days and math.random() < cfg.co_meet_p then
    local T = rawget(_G, "KMM_Traces")
    local px, pz = N.player_pos()
    local sid = M.tier_sid(D, co.fid, 1)
    if T and T.request and px and sid then
      local a = math.random() * 6.2832
      local line, co_ev
      if co.last_kill and not co.told_kill then line = string.format(N.pick(N.SAY.co_kill), co.last_kill)
      elseif X.title then line = string.format(N.pick(N.SAY.co_title), X.title)
      else line = N.pick(N.SAY.co_plain); co_ev = "EV_I_SEE_NEUTRAL_SQUAD" end   -- a nameless meeting - a vanilla line
      local job = { tag = "company", fid = co.fid, sid = sid, n = 1, size = 4, from_x = px + math.cos(a) * 2000, from_z = pz + math.sin(a) * 2000, to_x = px, to_z = pz,
                    persist = true,   -- T-004 (concept rule 2): a squad 2 km from the player is the engine's, not a temporary one (ext pool, ages out)
                    on_spawn = function(pls)
                      local pl = pls and pls[1]
                      local okl, leader = pcall(function() return pl:getSquadLeader() end)
                      if not (okl and leader) then return end
                      pcall(function() leader:setName(co.cap) end)
                      pcall(function() pl:getActivePlatoon():setName(co.n) end)
                      N.say_q(leader, { line = line, t = os.clock() + cfg.say_delay_s, ev = co_ev })
                      if co.last_kill then co.told_kill = true end
                    end }
      local okq, acc = pcall(T.request, job)
      if okq and acc then co.last_meet = day; co.met = co.met + 1 end
    end
  end
end
function N.day_step(M, O, D, C, S, day)
  local cfg = N.cfg()
  local px, pz = N.player_pos()
  local _, prg = N.where(D, px, pz)
  local g = rawget(_G, "KMM_Gov")
  local function gov(fn, ...) if g and g[fn] then g[fn]("nemesis_growth", ...) end end   -- R1: module summary
  local rivals = N.rivals(O)
  if #rivals == 0 then gov("why", "no living rival") end
  -- ACTOR (docs/ideas/player-warband-actor.md): rivals grow faster against a stronger warband; band 3 x0.85 ... band 5 x0.55 of grow_days
  local grow = cfg.grow_days
  local KCm = rawget(_G, "KMM_Conductor")
  local okb, band = pcall(function() return KCm and KCm.actor_band and KCm.actor_band() end)
  band = okb and tonumber(band) or 1
  if band > 2 then grow = grow * math.max(cfg.grow_band_floor or 0.4, 1 - (cfg.grow_band_step or 0.15) * (band - 2)) end
  for _, o in ipairs(rivals) do
    add_base_safe(M, o, cfg.bounty_day)   -- the amount is written only by Outlaws (its base, then B1's percentage growth)
    gov("tried")
    if day - (o.pg.grown or o.pg.day) >= grow and o.t < 3 then o.t = o.t + 1; o.pg.grown = day; gov("did")
    else gov("why", o.t >= 3 and "rival at the top tier" or "growth not due yet") end
    if o.pk then   -- S3: a permanent squad with the hunt package follows the player by itself (the core); the region - by its real position
      local _, org = N.where(D, o.x, o.z)
      if org and org ~= o.r and D.regions[org] then
        o.r = org
        o.pg.trail = (o.pg.trail or 0) + 1
        if org == prg then N.emit(C, o, "nemesis_trail", string.format("%s was seen in %s, asking after the Nameless.", o.n, org)) end
      end
    elseif prg and o.r ~= prg and D.regions[prg] and math.random() < cfg.follow_p then   -- follows the player's trail
      o.hr, o.r = prg, prg
      o.x, o.z, o.s = M.spot(D, prg)
      o.pg.trail = (o.pg.trail or 0) + 1
      if o.pg.trail == 1 or math.random() < 0.2 then
        N.emit(C, o, "nemesis_trail", string.format("%s was seen in %s, asking after the Nameless.", o.n, prg))
      end
    end
  end
end

-- the rival's death (called by KMM_Outlaws.die): a rumour and a ban on an avenger for the rival himself
function N.on_dead(o, how)
  if not (o and o.pg) then return end
  N.gone = N.gone or {}
  N.gone[o.n] = true
  for _, a in ipairs(o.pg.aka or {}) do N.gone[a] = true end
  local C = rawget(_G, "KMM_Conductor")
  if not C then return end
  local S = C.state(); if S then local X = N.state(S); X.dead = X.dead + 1 end
  local byp = false
  for _, c in pairs(N.cand) do if c.n == o.n then byp = true end end
  local txt = byp and string.format("%s finally fell to the Nameless. The grudge is buried with him.", o.n)
              or string.format("%s is dead (%s). He never settled his score with the Nameless.", o.n, tostring(how or "killed"))
  N.emit(C, o, "nemesis_dead", txt, { status = "dead", by_player = byp })
end

-- meeting: the chief's line (called by KMM_Outlaws.vis after the spawn) ----------------------------------------------------------------
function N.on_spawn(o, leader)
  if N.dn() or not (o and o.pg and leader) then return end
  local C = rawget(_G, "KMM_Conductor")
  local deed = o.pg.deed
  local pool = (o.pg.met or 1) >= 2 and N.SAY.again or N.SAY[deed] or N.SAY.spared
  local line = string.format(N.pick(pool), deed == "avenger" and (o.pg.dead or "him") or (o.pg.place or "the road"))
  local met = o.pg.met or 1
  local sev = (o.pg.told == met) and "EV_I_SEE_ENEMY_PLAYER" or nil   -- about a new deed - our string once, then the enemy's vanilla line
  o.pg.told = met
  N.say_q(leader, { line = line, t = os.clock() + N.cfg().say_delay_s, ev = sev })
  N.remember(leader, deed == "avenger" and "LT_KILLED_MY_FRIEND" or deed == "escaped" and "LT_MY_CAPTOR" or deed == "beat" and "LT_SQUAD_LOST_TO_ME_ONCE"
             or "LT_DEFEATED_MY_SQUAD_ONCE")   -- the core's native memory (beat: "his squad lost to me")
  if C then
    local S = C.state(); if S then local X = N.state(S); X.met = X.met + 1 end
    N.emit(C, o, "nemesis_return", string.format("%s has caught up with the Nameless.", o.n))
  end
  if N.cfg().appraise ~= false and not N.hlive(N, "appr_off", "KMM_Nemesis.appraise") and o.i and C then   -- Y5: assessment when he comes up (in the tick)
    local okS, S = pcall(C.state)
    if not okS then S = nil end
    if N.appr_S ~= S or N.appr_E ~= N.epoch() or not N.appr then N.appr_S, N.appr_E = S, N.epoch(); N.appr = {} end
    N.appr["o" .. o.i] = { o = o, leader = leader, t0 = os.clock() }   -- ptr: has (appraise_step asks set:has before any call; dropped on a new epoch)
  end
end

-- Y5: assessment of the player's visible strength at a meeting -----------------------------------------------------------------------------------
-- Core fields (verified in code): StateBroadcastData.apparentStrength/actualStrength (StateBroadcastData.h), Blackboard.moraleIsBroken (Blackboard.h),
-- SensoryData canISeeThisGuy (SensoryData.h). The strength scale ? - only the ratio is compared. We write only the vanilla mission package S3.
function N.appr_read(leader, cfg)   -- an assessment table or nil, reason
  local okp, lp = pcall(function() local p = leader:getPosition(); return { x = p.x, z = p.z } end)
  if not (okp and lp) then return nil, "no leader position" end
  local okS, sens = pcall(function() return leader:getSensoryData() end)
  if not okS then sens = nil end
  local A = { app = 0, seen = 0, down = 0, hid = 0, near = false, broken = false }
  local okL, eL = pcall(function()
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local okq, q = pcall(function() local p = pc:getPosition(); return { x = p.x, z = p.z } end)
      local d2 = okq and q and ((q.x - lp.x) ^ 2 + (q.z - lp.z) ^ 2)
      if d2 and d2 < cfg.appr_seen_r ^ 2 then
        if d2 < cfg.appr_r ^ 2 then A.near = true end
        local okd, dn = pcall(function() return pc:isDead() or pc:isDown() end)
        if okd and dn then A.down = A.down + 1   -- a prone one does not enter the strength: it is seen that the squad is beaten
        else
          local okv, vis = true, true
          if sens then okv, vis = pcall(function() return sens:canISeeThisGuy(pc) end) end
          if not okv then vis = true end   -- senses not read - by distance
          if vis then
            A.vis = (A.vis or 0) + 1
            local oka, a = pcall(function() return pc:getStateBroadcast().apparentStrength end)
            if oka and type(a) == "number" and a >= 0 then A.app = A.app + a; A.seen = A.seen + 1 end
            local okb, b = pcall(function() return pc:getBlackboard().moraleIsBroken end)
            if okb and b == true then A.broken = true end
          else A.hid = A.hid + 1 end
        end
      end
    end
  end)
  if not okL then return nil, "player squad: " .. tostring(eL) end
  local oks, act, app = pcall(function() local sb = leader:getStateBroadcast(); return sb.actualStrength, sb.apparentStrength end)
  local own = oks and ((type(act) == "number" and act > 0 and act) or (type(app) == "number" and app > 0 and app)) or nil
  if not own then return nil, "no own strength" end
  local okz, size = pcall(function() return leader:getPlatoon():getSquadSize() end)
  A.size = (okz and type(size) == "number" and size >= 1) and size or 1
  A.own = own * A.size
  local okm, rb = pcall(function() return leader:getBlackboard().moraleIsBroken end)
  A.rbroken = okm and rb == true
  A.ratio = A.app * (A.broken and cfg.appr_broken or 1) / A.own
  return A
end
function N.appr_decide(A, cfg)
  if A.rbroken then return "withdraw" end   -- the gang's own spirit is broken
  if A.poor and A.ratio < cfg.appr_attack and cfg.appr_contempt ~= false then return "contempt" end   -- weak and nothing to take
  if A.ratio < cfg.appr_attack then return "attack" end
  if A.ratio >= cfg.appr_flee then return "withdraw" end
  return "parley"
end
function N.appr_pkg(o, board_fn, kind)   -- the vanilla package S3 (pkg_hunt / pkg_roam from the KMM_Outlaws cfg) onto the squad's board; true - set
  local OM = rawget(_G, "KMM_Outlaws")
  local M = OM and OM._M
  if not (M and M.cfg) then return false end
  local mc = M.cfg()
  if mc.pkg == false then return false end
  local sid, gd = mc["pkg_" .. kind], nil
  if sid then pcall(function() gd = getGameWorld().gamedata:getData(sid, (itemType and itemType.AI_PACKAGE) or 72) end) end
  local okb, board = pcall(board_fn)
  if not (gd and okb and board) then N.log(string.format("appraise: package FAIL %s on %s: %s", kind, tostring(o.n), gd and "no blackboard" or "no AI_PACKAGE data")); return false end
  local call = function() board:replaceAIPackage(gd) end
  local ok
  if M.probe_call then ok = M.probe_call("ai_package", call) else ok = pcall(call) end
  N.log(string.format("appraise: package %s %s on %s", ok and "ok" or "FAIL", kind, tostring(o.n)))
  return ok
end
function N.appr_act(C, S, e, A, dec, cfg)
  local o, leader, now = e.o, e.leader, os.clock()
  local board_fn = function() return leader:getBlackboard() end
  N.appr_n = N.appr_n or {}
  N.appr_n[dec] = (N.appr_n[dec] or 0) + 1
  if dec == "attack" then
    if e.roam then N.appr_pkg(o, board_fn, "hunt") end   -- after the threat the package was "wander" - hunt again
    if e.roam or A.broken then N.say_q(leader, { line = N.pick(N.SAY.appr_attack), t = now + 1, ev = "EV_LAUNCH_ATTACK" }) end
  elseif dec == "contempt" then   -- nothing to take: "wander", a line; regroup (wd_day) returns the hunt, the next meeting - a new assessment
    if not e.roam then N.appr_pkg(o, board_fn, "roam") end
    N.say_q(leader, { line = N.pick(N.SAY.appr_contempt), t = now + 1 })
    local today = N.day(C)
    if o.pg then o.pg.wd_day = today end
    if o.pg and o.pg.ctd and today - o.pg.ctd < cfg.appr_contempt_days then
      N.appr_n.ct_dup = (N.appr_n.ct_dup or 0) + 1
    else
      if o.pg then o.pg.ctd = today; o.pg.ct = (o.pg.ct or 0) + 1 end
      N.emit(C, o, "nemesis_contempt", string.format("%s found the Nameless with empty pockets and let them crawl away. He says he will come back when they are worth robbing.", o.n),
             { app = A.app, own = A.own })
    end
  elseif dec == "parley" then
    e.roam = N.appr_pkg(o, board_fn, "roam") or e.roam   -- stop the assault: the vanilla AI decides further, we will reconsider
    e.phase, e.tp = "parley", now + cfg.appr_parley_s
    N.say_q(leader, { line = N.pick(N.SAY.appr_parley), t = now + 1 })
  else
    if not e.roam then N.appr_pkg(o, board_fn, "roam") end
    N.say_q(leader, { line = N.pick(N.SAY.appr_withdraw), t = now + 1, ev = "EV_GIVE_UP_CHASE" })
    local today = N.day(C)
    if o.pg then o.pg.wd_day = today end
    if o.pg and o.pg.wdd and today - o.pg.wdd < cfg.appr_withdraw_days then   -- the same withdrawal (a new spawn of the same hero): without an event and a count
      N.appr_n.wd_dup = (N.appr_n.wd_dup or 0) + 1
      N.log(string.format("appraise: withdraw repeat of %s within %d days - no new event", tostring(o.n), cfg.appr_withdraw_days))
    else
      if o.pg then o.pg.wdd = today; o.pg.wd = (o.pg.wd or 0) + 1 end
      N.emit(C, o, "nemesis_withdrew", string.format("%s sized up the Nameless and backed off. He will be back.", o.n), { app = A.app, own = A.own })
    end
  end
end
-- The rival withdrew recently (not older than days, by default appr_withdraw_days game days): for KMM_Outlaws.vis - do not send a new hunt squad
-- right after the withdrawal. x: the rival's record (a table), its number i, the key "o<i>" or a name/nickname.
function N.withdrew_recent(x, days)
  local o = type(x) == "table" and x or nil
  if not o then
    local M, O = N.outlaws()
    if not (M and O and O.L) then return false end
    local key = type(x) == "number" and ("o" .. x) or tostring(x)
    o = O.L[key] or N.find(O, key)
  end
  local wdd = o and o.pg and o.pg.wdd
  if type(wdd) ~= "number" then return false end
  local C = rawget(_G, "KMM_Conductor")
  local d = N.day(C)
  return d >= wdd and d - wdd < (days or N.cfg().appr_withdraw_days)
end
-- The assessment switched off (an error, no pointer check): for those already set to "wander" a regroup mark is set, and the hunt
-- returns at once (N.regroup_now), not after appr_regroup_days, - a permanent rival will not be left wandering forever.
function N.appr_stop(C, why, err)   -- err: a step error (pause and retry); without err - no API, permanent
  for _, e in pairs(N.appr or {}) do
    if e.roam and e.o and e.o.pg then e.o.pg.wd_day = e.o.pg.wd_day or N.day(C) end
  end
  N.appr, N.appr_off, N.regroup_now = {}, true, true
  N.HPK["KMM_Nemesis.appraise"], N.HTR["KMM_Nemesis.appraise"] = nil, nil
  if err ~= nil then N.log(N.hmsg("appraise", N.hdown(N, "appr_off", "KMM_Nemesis.appraise", err), err))
  else
    local g = N.hgov(); if g and type(g.h_off) == "function" then pcall(g.h_off, "KMM_Nemesis.appraise", why, "noapi") end
    N.log(why)
  end
end
-- The chief is still in the engine's live set: getCharacterUpdateList and has - a hash by pointer without dereference (ContainersReference, verified in code;
-- the same trick as the KMM_Gov snapshot: a character deleted by the engine crashes the game, pcall does not help). nil - nothing to check with.
function N.appr_live(ch)
  local ok, live = pcall(function() local set = getGameWorld():getCharacterUpdateList(); return set:has(ch) end)
  if not ok or type(live) ~= "boolean" then return nil end
  return live
end
function N.appr_drop(C, key, e, why)   -- drop the assessment; after a threat (package "wander") - the regroup returns the hunt
  N.appr[key] = nil
  if e.roam and e.o and e.o.pg then e.o.pg.wd_day = N.day(C) end
  N.log(string.format("appraise: %s dropped (%s)", tostring(e.o and e.o.n), why))
end
function N.appraise_step(C, S)
  local cfg = N.cfg()
  if N.appr_S ~= S or N.appr_E ~= N.epoch() then N.appr_S, N.appr_E = S, N.epoch(); N.appr = {} end   -- another save/world (T-017): pointers of the previous world are not touched
  local now = os.clock()
  for key, e in pairs(N.appr or {}) do
    local live = N.appr_live(e.leader)
    if live == nil then   -- without a pointer check we do not touch at all: as before
      N.appr_stop(C, "appraise: off until restart - no liveness check (getCharacterUpdateList has unavailable), behaviour as before")
      return
    end
    local okd, gone = false, nil
    if live then okd, gone = pcall(function() return e.leader:isDead() or e.leader:isDown() end) end
    if not live then N.appr_drop(C, key, e, "leader unloaded")
    elseif not okd or gone or not (e.o and e.o.st == "a") then
      N.appr_drop(C, key, e, (not okd and "leader unreadable") or (gone and "leader down or dead") or "rival record closed")
    elseif not e.phase or now >= e.tp then
      local A, why = N.appr_read(e.leader, cfg)
      if A and (A.vis or 0) > 0 and A.seen == 0 then A, why = nil, "apparentStrength unreadable" end
      local ready = A and A.near and (A.seen > 0 or (A.down > 0 and A.hid == 0))   -- sees the player's own or they all lie down
      if (not A and why == "apparentStrength unreadable") and not e.phase then
        N.appr[key] = nil
        N.appr_n = N.appr_n or {}; N.appr_n.fallback = (N.appr_n.fallback or 0) + 1
        N.log(string.format("appraise: fallback %s: %s - assault package as before", tostring(e.o.n), why))
      elseif ready or e.phase == "parley" then
        local dec
        if A then
          if cfg.appr_contempt ~= false and e.o.pg and e.o.pg.deed ~= "avenger" then   -- an avenger came for blood, not loot
            local okw, W = pcall(N.worth, C)
            if okw and type(W) == "table" then A.poor, A.wtxt = W.poor == true, W.txt end
          end
          dec = N.appr_decide(A, cfg)
          if e.phase == "parley" and dec == "parley" then   -- after a threat there is no middle: the closer to weakness, the likelier the assault
            dec = math.random() < (cfg.appr_flee - A.ratio) / math.max(0.01, cfg.appr_flee - cfg.appr_attack) and "attack" or "withdraw"
          end
          if e.phase == "parley" and not A.near and A.seen == 0 then dec = "withdraw" end   -- they parted
          N.log(string.format("appraise: app=%.1f own=%.1f (x%d) ratio=%.2f seen=%d hidden=%d down=%d broken=%s rbroken=%s -> %s (%s%s)%s",
                A.app, A.own, A.size, A.ratio, A.seen, A.hid, A.down, tostring(A.broken), tostring(A.rbroken), dec, tostring(e.o.n),
                e.phase == "parley" and ", after parley" or "", A.wtxt and (" worth: " .. A.wtxt) or ""))
        else
          dec = "attack"   -- not read after the threat - as before: hunt
          N.log(string.format("appraise: fallback %s after parley: %s - assault package as before", tostring(e.o.n), tostring(why)))
          N.appr_n = N.appr_n or {}; N.appr_n.fallback = (N.appr_n.fallback or 0) + 1
        end
        if dec ~= "parley" then N.appr[key] = nil end
        N.appr_act(C, S, e, A or { app = 0, own = 0 }, dec, cfg)
      elseif now - e.t0 > cfg.appr_max_s then
        N.appr[key] = nil
        N.appr_n = N.appr_n or {}; N.appr_n.fallback = (N.appr_n.fallback or 0) + 1
        N.log(string.format("appraise: fallback %s: %s - assault package as before", tostring(e.o.n),
              A and (A.near and "nobody seen" or "never came close") or tostring(why)))
      end
    end
  end
end
function N.regroup_day(M, O, day, force)   -- a departed rival is on the trail again: the hunt package (a permanent one - through its platoon's board)
  local cfg = N.cfg()
  force = force or N.appr_off or cfg.appraise == false   -- no assessment: nobody to reconsider, the hunt returns at once
  for _, o in ipairs(N.rivals(O)) do
    if o.pg.wd_day and (force or day - o.pg.wd_day >= cfg.appr_regroup_days) then
      if not o.pk then o.pg.wd_day = nil   -- a temporary squad: a new spawn gets the hunt package anyway
      elseif M.find_pl then
        local p = M.find_pl(o)
        if p and N.appr_pkg(o, function() return p:getBlackboard() end, "hunt") then
          o.pg.wd_day = nil
          N.log("appraise: regroup " .. tostring(o.n) .. " - back on the trail")
        end
      end
    end
  end
end
function N.nearest_pc(ch)   -- the player character nearest to the speaker (the addressee of a vanilla line)
  local okp, p = pcall(function() return ch:getPosition() end)
  local best, bd
  pcall(function()
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local q = okp and p and pc:getPosition()
      local d = q and ((q.x - p.x) ^ 2 + (q.z - p.z) ^ 2) or 0
      if not bd or d < bd then best, bd = pc, d end
    end
  end)
  return best
end
-- The vanilla cause line: Character:sendDialogEvent(target, EventTriggerEnum) (BindingsReference, verified in code); the string is chosen by the NPC's dialogue
-- package. It returned not true (the package has no line for the cause, ?) or an error - false, we say our own string.
function N.vanilla_ev(ch, name)
  local cfg = N.cfg()
  if cfg.vanilla_lines == false or (N.ev_fail or 0) >= cfg.vanilla_fail_max then return false end
  local E = rawget(_G, "EventTriggerEnum")
  local what = (type(E) == "table" and E[name]) or N.EV[name]
  local tgt = what and N.nearest_pc(ch)
  if not tgt then return false end
  local ok, r = pcall(function() return ch:sendDialogEvent(tgt, what) end)
  if not ok then
    N.ev_fail = (N.ev_fail or 0) + 1
    N.log("vanilla_ev failed (" .. name .. "): " .. tostring(r) .. ((N.ev_fail >= cfg.vanilla_fail_max) and "; own lines only until restart" or ""))
    return false
  end
  if r ~= true then
    N.ev_quiet = N.ev_quiet or {}
    if not N.ev_quiet[name] then N.ev_quiet[name] = true; N.log("vanilla_ev: " .. name .. " not answered by dialogue package, own line") end
    return false
  end
  return true
end
function N.flush_said()
  local keep = {}
  for _, s in ipairs(N.said) do
    if os.clock() >= s.t then
      local who = N.npc_char(s.hd)   -- T-017: resolved now; a speaker who is gone or unloaded loses the line
      if who and s.ev and N.vanilla_ev(who, s.ev) then
        N.log("said_ev: " .. s.ev .. " (vanilla line instead of: " .. s.line .. ")")
      elseif who then
        local oks = pcall(function() who:say(s.line) end)
        if not oks then pcall(function() who:sayALine(s.line, true) end) end   -- ENGINE_FINDINGS: sayALine(line, force) - a fallback path
        N.log((s.shop and "shop_talk: " or s.greet and "town_greet: " or s.amb and ("ambient_" .. s.amb .. ": ") or s.banter and "banter: " or s.talk and "town_talk: " or s.aid and "aid_said: " or "said: ") .. s.line)
      end
    elseif os.clock() < s.t + 60 then keep[#keep + 1] = s end
  end
  N.said = keep
end

-- debtors ------------------------------------------------------------------------------------------------------------------
function N.is_player(ch) local ok, v = pcall(function() return ch:isPlayerCharacter() end); return ok and v == true end
function N.ident(ch)
  local okn, nm = pcall(function() return ch:getName() end)
  local okf, fid = pcall(function() local f = ch:getFaction(); local gd = f and (f:getData() or f.data); return gd and gd.stringID end)
  local okp, p = pcall(function() return ch:getPosition() end)
  if not (okn and nm and okf and fid) then return nil end
  return { n = nm, fid = fid, x = okp and p and p.x, z = okp and p and p.z }
end
function N.debt(ch, deed)
  local cfg = N.cfg()
  if not cfg.debts then return nil end
  local C = rawget(_G, "KMM_Conductor")
  local M, O, D = N.outlaws()
  if not (C and D) then return nil end
  local S = C.state()
  if not S then return nil end
  local id = N.ident(ch)
  if not id then return nil end
  local okpf, pf = pcall(function() return C.cfg().player_faction end)
  if okpf and pf and id.fid == pf then return nil end
  local X = N.state(S)
  X.debts = X.debts or {}
  local key = id.fid .. "|" .. id.n
  if X.debts[key] then return X.debts[key] end
  local nd = 0; for _ in pairs(X.debts) do nd = nd + 1 end
  if nd >= cfg.max_debts then return nil end
  local t, rg = N.where(D, id.x, id.z)
  local base = N.base_name(id.n)
  local dbt = { n = base, orig = id.n, fid = id.fid, deed = deed, place = (t and t.name) or rg or "the road", day = N.day(C), region = rg }
  X.debts[key] = dbt
  N.emit(C, nil, "debt_made", string.format(deed == "freed" and "The Nameless cut the chains of %s near %s." or "The Nameless saved the life of %s near %s.",
         base, dbt.place), { leader_name = base, a = id.fid, deed = deed, region = rg, x = id.x, z = id.z })
  return dbt
end
-- Worker-thread split (30.11): CharStats::xpFirstAid and xpLockpicking are raised on a game worker thread, so both are registered with
-- { workerThread = true }. The worker part reads arguments and keeps plain values (N.heal sums, N.lock_t, a bounded queue of patient
-- handles); N.debt (state write, emit) runs only in N.debt_drain on the main thread from N.tick. Counters: N.wstats().
N.WQ = N.WQ or { q = {}, cap = 16, calls = {}, queued = 0, drained = 0, dropped = 0, gone = 0 }
function N.wcount(k)
  local c = N.WQ.calls
  c[k] = (c[k] or 0) + 1
  if c[k] == 1 then N.log("hook call reached Lua: " .. k .. " (registered with workerThread)") end
end
function N.wstats() local W = N.WQ; return { fa = W.calls.first_aid or 0, lp = W.calls.lockpick or 0, queued = W.queued, drained = W.drained, dropped = W.dropped, gone = W.gone, pending = #W.q } end
function N.on_first_aid(stats, patient, dt)   -- worker-safe: reads and Lua tables only
  N.wcount("first_aid")
  if N.dn() then return end
  local okm, medic = pcall(function() return stats.me end)
  if not (okm and medic) or not N.is_player(medic) or N.is_player(patient) then return end
  local okn, nm = pcall(function() return patient:getName() end)
  if not okn then return end
  N.heal = N.heal or {}
  local h = N.heal[nm] or 0
  if h < 0 then return end   -- already recorded
  h = h + (tonumber(dt) or 0)
  if h >= N.cfg().heal_need then
    N.heal[nm] = -1
    local W = N.WQ
    local okh, hd = pcall(function() return patient:getHandle() end)
    if not (okh and hd) then return end
    if #W.q >= W.cap then table.remove(W.q, 1); W.dropped = W.dropped + 1 end
    W.q[#W.q + 1] = hd; W.queued = W.queued + 1
  else N.heal[nm] = h end
end
function N.debt_drain()   -- main thread only
  local W = N.WQ
  if #W.q == 0 then return end
  local q = W.q; W.q = {}
  for _, hd in ipairs(q) do
    W.drained = W.drained + 1
    local ok, ch = pcall(function() return hd:isValid() and hd:getCharacter() end)
    if ok and ch then pcall(N.debt, ch, "healed") else W.gone = W.gone + 1 end
  end
end
function N.on_lockpick(stats, lvl, ok)   -- worker-safe: one plain number
  N.wcount("lockpick")
  if N.dn() or not ok then return end
  local okm, me = pcall(function() return stats.me end)
  if okm and me and N.is_player(me) then N.lock_t = os.clock() end
end
function N.on_chained(ch, on)
  if N.dn() or N.is_player(ch) then return end
  local C = rawget(_G, "KMM_Conductor")
  local okc, sc = pcall(function() return C and C.self_chaining and C.self_chaining() end)
  if okc and sc then return end   -- chained by the conductor itself (materialization of a rumour), not the player and not the world nearby
  if on == true then
    if N.cfg().leaders ~= false then N.chained_leader(ch) end
    N.captive_in(ch)
  elseif on == false then
    local by_player = N.lock_t and os.clock() - N.lock_t <= N.cfg().lockpick_window
    local was = N.captive_out(ch)
    if by_player then N.debt(ch, "freed")
    elseif was then N.escaped(was) end
  end
end
function N.captive_key(ch)
  local id = N.ident(ch)
  return id and (id.fid .. "|" .. id.n), id
end
function N.captive_in(ch)   -- chained near the player: remember the captive (in the conductor save)
  local cfg = N.cfg()
  if not cfg.captives then return end
  local C = rawget(_G, "KMM_Conductor")
  local S = C and C.state()
  if not S then return end
  local key, id = N.captive_key(ch)
  local px, pz = N.player_pos()
  if not (key and px and id.x) or (px - id.x) ^ 2 + (pz - id.z) ^ 2 > cfg.captive_r ^ 2 then return end
  local okpf, pf = pcall(function() return C.cfg().player_faction end)
  if okpf and pf == id.fid then return end
  local X = N.state(S)
  X.captives = X.captives or {}
  if X.captives[key] then return end
  local n, oldest = 0, nil
  for k, v in pairs(X.captives) do n = n + 1; if not oldest or v.day < X.captives[oldest].day then oldest = k end end
  if n >= cfg.max_captives and oldest then X.captives[oldest] = nil end
  X.captives[key] = { n = id.n, fid = id.fid, x = id.x, z = id.z, day = N.day(C) }
  N.log("captive: " .. id.n .. " (" .. id.fid .. ")")
end
function N.captive_out(ch)
  local C = rawget(_G, "KMM_Conductor")
  local S = C and C.state()
  if not S then return nil end
  local X = N.state(S)
  local key = N.captive_key(ch)
  local v = key and X.captives and X.captives[key]
  if v then X.captives[key] = nil end
  return v
end
function N.rescue_step(C, S)   -- a captive in chains longer than rescue_after_h: one attempt by his faction per captive
  local cfg = N.cfg()
  if not cfg.rescue then return end
  local X = N.state(S)
  if not X.captives then return end
  local day = N.day(C)
  for key, v in pairs(X.captives) do
    if not v.rt and (day - v.day) * 24 >= cfg.rescue_after_h then
      v.rt = day
      if math.random() < cfg.rescue_p and day - (X.rescue_day or -1000) >= cfg.rescue_cd_days then
        if N.rescue(C, S, v) then X.rescue_day = day; return end
      end
    end
  end
end
function N.rescue(C, S, v)
  local T = rawget(_G, "KMM_Traces")
  local M, O, D = N.outlaws()
  if not (T and T.request and M and D) then return false end
  local px, pz = N.player_pos()
  if not px then return false end
  local sid = M.tier_sid(D, v.fid, 1)
  if not sid then return false end
  local cfg = N.cfg()
  local a = math.random() * 6.2832
  local base = N.base_name(v.n)
  local job = { tag = "rescue", fid = v.fid, sid = sid, n = 1, size = 4, from_x = px + math.cos(a) * 2500, from_z = pz + math.sin(a) * 2500, to_x = px, to_z = pz,
                persist = true,   -- T-004 (concept rule 2): ext pool, ages out
                on_spawn = function(pls)
                  local pl = pls and pls[1]
                  local okl, leader = pcall(function() return pl:getSquadLeader() end)
                  if not (okl and leader) then return end
                  N.say_q(leader, { line = string.format(N.pick(N.SAY.rescue), base), t = os.clock() + cfg.say_delay_s,
                                          ev = "EV_KIDNAPPING_MY_ALLY" })   -- the vanilla cause "ours is being taken away"
                end }
  local okq, acc = pcall(T.request, job)
  if not (okq and acc) then return false end
  local okn, fname = pcall(C.name, v.fid)
  N.emit(C, nil, "nemesis_rescue", string.format("%s sent men to take back %s from the Nameless.", okn and fname or "a band", base),
         { leader_name = base, a = v.fid })
  return true
end
function N.escaped(v)   -- broke free not through the player's lockpick: a rival with the deed "escaped"
  local cfg = N.cfg()
  if math.random() >= cfg.escape_p then return end
  local C = rawget(_G, "KMM_Conductor")
  local M, O, D = N.outlaws()
  if not (C and M and O and D) then return end
  local S = C.state()
  local c = { n = v.n, fid = v.fid, x = v.x, z = v.z, lead = false, hits = 0 }
  N.make(M, O, D, C, S, c, "escaped")
end
function N.chained_leader(ch)   -- a town leader is chained (by the player nearby or by someone): the world model learns
  local C = rawget(_G, "KMM_Conductor")
  if not (C and C.leader_fell) then return end
  local oks, sid = pcall(function() local gd = ch:getGameData(); return gd and gd.stringID end)
  if not (oks and sid) then return end
  local px, pz = N.player_pos()
  local okp, p = pcall(function() return ch:getPosition() end)
  local near = px and okp and p and ((px - p.x) ^ 2 + (pz - p.z) ^ 2) < 1500 ^ 2
  local okl, lev = pcall(C.leader_fell, sid, nil, "captured", near and true or false)
  if okl and lev then N.log("leader_fell: " .. tostring(lev.text)); if near then N.banter("leader_fell"); N.deed_add(C, "leader_fell", lev.leader_name, p.x, p.z); pcall(function() N.count(C.state(), "leaders") end) end end
end
function N.on_player_attacked(attacker_fid)   -- called by the conductor: the player was attacked - a debtor may come
  if N.dn() then return end
  local cfg = N.cfg()
  local C = rawget(_G, "KMM_Conductor")
  local T = rawget(_G, "KMM_Traces")
  local M, O, D = N.outlaws()
  if not (C and T and T.request and M) then return end
  local S = C.state()
  local X = N.state(S)
  local day = N.day(C)
  if not X.debts or day - (X.help_day or -1000) < cfg.help_cd_days then return end
  local pf = C.cfg().player_faction
  local px, pz = N.player_pos()
  if not px then return end
  for key, d in pairs(X.debts) do
    if not d.paid and day - d.day >= cfg.help_min_days and d.fid ~= attacker_fid and (C.rel(d.fid, pf) or 0) >= 0
       and (C.rel(d.fid, attacker_fid) or 0) <= 0 then
      local sid = M.tier_sid(D, d.fid, 1)
      if sid then
        local a = math.random() * 6.2832
        local job = { tag = "debt", fid = d.fid, sid = sid, n = 1, size = 3, from_x = px + math.cos(a) * 2500, from_z = pz + math.sin(a) * 2500,
                      to_x = px, to_z = pz, persist = true,   -- T-004 (concept rule 2): ext pool, ages out
                      on_spawn = function(pls)
                        local pl = pls and pls[1]
                        local okl, leader = pcall(function() return pl:getSquadLeader() end)
                        if not (okl and leader) then return end
                        pcall(function() leader:setName(d.n) end)
                        local line = string.format(N.pick(N.SAY[d.deed] or N.SAY.healed), d.place)
                        N.say_q(leader, { line = line, t = os.clock() + cfg.say_delay_s })
                        N.remember(leader, d.deed == "freed" and "LT_FREED_ME" or "LT_MY_LIFESAVER")
                      end }
        local okq, acc = pcall(T.request, job)
        if okq and acc then
          d.paid = day; X.help_day = day; X.repaid = (X.repaid or 0) + 1
          N.emit(C, nil, "debt_repaid", string.format("%s came running to help the Nameless: %s.", d.n,
                 d.deed == "freed" and "a debt for broken chains" or "a debt of blood"), { leader_name = d.n, a = d.fid, deed = d.deed })
          return true
        end
      end
    end
  end
end
function N.debts_day(C, S, day)   -- a debt not repaid by a fight - by good word
  local cfg = N.cfg()
  local X = N.state(S)
  local pf = C.cfg().player_faction
  for key, d in pairs(X.debts or {}) do
    if d.paid and day - d.paid > 60 then X.debts[key] = nil
    elseif not d.paid and day - d.day >= cfg.word_days then
      d.paid = day
      pcall(C.add_rel, d.fid, pf, cfg.word_rel)
      N.emit(C, nil, "debt_word", string.format("%s tells anyone who will listen that the Nameless %s near %s.", d.n,
             d.deed == "freed" and "broke his chains" or "saved his life", d.place), { leader_name = d.n, a = d.fid, deed = d.deed })
    end
  end
end
-- core deeds (Q3) -------------------------------------------------------------------------------------------------------------
-- The KMM_Deeds bus: a - who did it, b - to whom (whose attitude the core changes); by_player = a is the player, to_player = b is the player. The core itself
-- has already corrected relations (affectRelations), the deed text is already in the chronicle - here only the consequences among people: memory, line, debt, town.
function N.helper(fid, x, z, cfg)   -- a live NPC of faction fid near the player (KMM_Gov snapshot) or nil
  if not x then x, z = N.player_pos() end
  if not x then return nil end
  local G = rawget(_G, "KMM_Gov")
  local okS, snap = pcall(function() return G and G.snapshot and G.snapshot(5) end)
  if not (okS and snap and snap.list) then return nil end
  local best, bd = nil, cfg.aid_r ^ 2
  for _, r in ipairs(snap.list) do
    if r.fid == fid and not r.dead and r.x then
      local d2 = (r.x - x) ^ 2 + (r.z - z) ^ 2
      if d2 < bd then
        local okd, dn = pcall(function() return r.ch:isDead() or r.ch:isDown() end)
        if okd and not dn then best, bd = r.ch, d2 end
      end
    end
  end
  return best
end
function N.fname(C, fid) local ok, n = pcall(C.name, fid); return (ok and type(n) == "string" and n ~= "") and n or "a band" end
function N.fthe(C, fid)
  local ok, n = pcall(C.the or function(f) return "the " .. C.name(f) end, fid)
  return (ok and type(n) == "string" and n ~= "") and n or "a band"
end
function N.deed_aid(C, S, ev, cfg)   -- a faction helped the player: the debt to the player is closed or the player now owes
  local X = N.state(S)
  local day = N.day(C)
  local fid, fname = ev.a, N.fname(C, ev.a)
  X.owe = X.owe or {}
  local dd
  for _, d in pairs(X.debts or {}) do
    if d.fid == fid and not d.paid and day - d.day >= cfg.help_min_days and (not dd or d.day < dd.day) then dd = d end
  end
  local o = X.owe[fid]
  local fresh = dd or not (o and math.floor(o.last or -1) == math.floor(day))   -- a line/memory - once per faction per day
  local helper = fresh and N.helper(fid, ev.x, ev.z, cfg)
  local hn
  if helper then pcall(function() hn = helper:getName() end) end
  local line
  if dd then   -- an existing debt to the player was repaid by a deed, without a Traces squad
    dd.paid = day; X.repaid = (X.repaid or 0) + 1
    N.emit(C, nil, "debt_repaid", string.format("%s stood by the Nameless in a fight: %s.", fname,
           dd.deed == "freed" and "a debt for broken chains" or "a debt of blood"), { leader_name = dd.n, a = fid, deed = dd.deed, via = ev.kind })
    line = string.format(N.pick(N.SAY.aid_even), dd.n, dd.place)
  else
    if not o then
      local n, old = 0, nil
      for k, v in pairs(X.owe) do n = n + 1; if not old or v.day < X.owe[old].day then old = k end end
      if n >= cfg.max_debts and old then X.owe[old] = nil end
      o = { fid = fid, day = day, n = 0 }
      X.owe[fid] = o
    end
    o.n = o.n + 1; o.day = day; o.kind = ev.kind; o.place = ev.town_name or o.place; o.who = hn or o.who
    N.log(string.format("deed_owed: %s (%s) %s for the Nameless, helper %s", fname, fid, tostring(ev.kind), tostring(hn or "not loaded")))
    if fresh then
      o.last = day
      line = N.pick(N.SAY.aid_owe)
      N.deed_add(C, "deed_owed", fname, ev.x, ev.z, { fid = fid })
    end
  end
  if helper then
    N.remember(helper, "LT_FRIENDLY_AQUAINTANCE")   -- the core's native memory: this squad knows the player from a common fight
    if line then N.say_q(helper, { line = line, t = os.clock() + 2, aid = true }) end
  end
end
function N.deed_by_player(C, S, ev, cfg)   -- the player did to faction b: ingratitude / repaid a debt / the town remembers
  local X = N.state(S)
  local day = N.day(C)
  local fid, fname = ev.b, N.fname(C, ev.b)
  if ev.witnessed == false then   -- Y1: deeds without witnesses are not remembered by a town, ingratitude is not seen (nil/true - as before)
    N.log(string.format("deed_unseen: %s against %s - no witnesses, town does not remember", tostring(ev.kind), fname))
    return
  end
  local o = X.owe and X.owe[fid]
  local ingrate = false
  if o and ev.tone == "harm" then
    X.owe[fid] = nil; ingrate = true
    N.log(string.format("deed_ingrate: the Nameless %s %s, who had helped them", tostring(ev.kind), fname))
  elseif o and ev.tone == "help" then
    X.owe[fid] = nil
    N.log(string.format("deed_owed_repaid: the Nameless repaid %s (%s)", fname, tostring(ev.kind)))
  end
  local g = N.DEED_G[ev.kind]
  local owner
  if ev.town_sid and C.town_mood then
    local okm, mood = pcall(C.town_mood, ev.town_sid)
    owner = okm and type(mood) == "table" and mood.owner or nil
  end
  if ingrate then
    N.deed_add(C, "deed_ingrate", fname, ev.x, ev.z, { fid = fid, tsid = owner == fid and ev.town_sid or nil, gk = "ingrate" })
    return
  end
  if not (g and owner and owner == fid and ev.x) then return end   -- a town remembers only deeds against/for its owner
  for _, d in ipairs(X.deeds or {}) do   -- the town leader has already gone down by the player - this deed is remembered anyway (leader_fell)
    if d.k == "leader_fell" and day - d.day < 1 and (d.x - ev.x) ^ 2 + (d.z - ev.z) ^ 2 < cfg.talk_r ^ 2 then return end
  end
  if N.deed_add(C, "deed_" .. g, fname, ev.x, ev.z, { fid = fid, tsid = ev.town_sid, gk = g }) then
    N.log(string.format("deed_town: %s %s at %s", g, fid, tostring(ev.town_name or ev.town_sid)))
  end
end
function N.on_deed(ev)
  if N.dn() or N.hlive(N, "deeds_off", "KMM_Nemesis.deeds") or type(ev) ~= "table" then return end
  local cfg = N.cfg()
  if not cfg.deeds then return end
  local ok, err = pcall(function()
    local C = rawget(_G, "KMM_Conductor")
    local S = C and C.state and C.state()
    if type(S) ~= "table" then return end
    if ev.to_player and ev.tone == "help" and ev.a then N.deed_aid(C, S, ev, cfg)
    elseif ev.by_player and ev.b then N.deed_by_player(C, S, ev, cfg) end
  end)
  if not ok then N.hbad(N, "deeds_off", "KMM_Nemesis.deeds", "deeds", err) else N.hdone("KMM_Nemesis.deeds") end
end
function N.sub_deeds()   -- subscription to the conductor bus (from the tick, once)
  local C = rawget(_G, "KMM_Conductor")
  if not (C and C.subscribe) then return end
  N.deeds_sub = true
  local ok, id = pcall(C.subscribe, "deed", function(ev) N.on_deed(ev) end)
  N.log(ok and "deeds: subscribed to deed bus" or ("deeds: subscribe failed: " .. tostring(id)))
end
function N.owe_day(S, day)   -- the player's debt to a faction is forgotten
  local X = N.state(S)
  for fid, o in pairs(X.owe or {}) do if day - (o.day or 0) > N.cfg().owe_days then X.owe[fid] = nil end end
end
-- P4 (B2): the core's native long memory. The numbers are CharacterPerceptionTags_LongTerm from Character.h:87-101 (verified in code), not from the Lua enum.
-- We write only through the plugin (KMM_Native.remember_lt -> Character::rememberCharacter(LT), RVA 0x6732A0): the Lua method
-- rememberCharacter has two overloads (ST/LT) with numeric enums and may write a ShortTerm tag. No plugin - we do not write.
N.LT = { LT_MY_INTRUDER = 1, LT_MY_LIFESAVER = 2, LT_FREED_ME = 3, LT_STOLE_FROM_ME = 4, LT_MY_CAPTOR = 5,
         LT_FRIENDLY_AQUAINTANCE = 6, LT_DEFEATED_MY_SQUAD_ONCE = 7, LT_SQUAD_LOST_TO_ME_ONCE = 8,
         LT_KILLED_MY_FRIEND = 9, LT_I_SCREWED_THIS_GUY = 10 }
N.REMEMBER_MAX = 16   -- the whole player squad remembers (the dialogue checks the speaker), but no more than this many characters
function N.remember(leader, tagname)
  if leader == nil or N.cfg().native_memory == false then return end
  local tag = N.LT[tagname]
  if not tag then N.log("remember: unknown tag " .. tostring(tagname)); return end
  local KN = rawget(_G, "KMM_Native")
  local okh, has = pcall(function() return KN and KN.has_memory and KN.has_memory() end)
  if not (okh and has == true) then
    if not N.mem_nonative then N.mem_nonative = true; N.log("remember: no native (KMM_Native.remember_lt missing), core memory not written") end
    return
  end
  local okw, err = pcall(function()
    local n, bad, why = 0, 0, nil
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      if n + bad >= N.REMEMBER_MAX then break end
      local r, w = KN.remember_lt(leader, pc, tag)
      if r == true then n = n + 1 else bad = bad + 1; why = why or w end
    end
    local nm = "?"
    pcall(function() nm = tostring(leader:getName()) end)
    if n > 0 then N.log(string.format("remember: %s=%d written for %d player chars by %s", tagname, tag, n, nm))
    else N.log(string.format("remember: %s failed for %s: %s", tagname, nm, tostring(why or "no player chars"))) end
  end)
  if not okw then N.log("remember: error " .. tostring(err)) end
end
function N.hooks()   -- new core callbacks (not _NV_): registered from the first tick, each under guarded
  if N.hooked or not (Events and Events.on) or N.cfg().debts == false then return end
  N.hooked = true
  N.hook_off = N.hook_off or {}
  local function guarded(name, fn)   -- a failure of a new callback disables only it (nemesis, hunters, leaders by blows live on)
    return function(...)
      if N.dn() or N.hlive(N.hook_off, name, "KMM_Nemesis.hook_" .. name) then return end
      local ok, err = pcall(fn, ...)
      if not ok then N.hbad(N.hook_off, name, "KMM_Nemesis.hook_" .. name, "hook " .. name, err) else N.hdone("KMM_Nemesis.hook_" .. name) end
    end
  end
  pcall(function() Events.on("CharStats::xpFirstAid", guarded("first_aid", function(st, pt, dt) N.on_first_aid(st, pt, dt) end), { workerThread = true }) end)
  pcall(function() Events.on("CharStats::xpLockpicking", guarded("lockpick", function(st, lvl, ok) N.on_lockpick(st, lvl, ok) end), { workerThread = true }) end)
  pcall(function() Events.on("Character::setChainedMode", guarded("chained", function(ch, on) local GVb = rawget(_G, "KMM_Gov"); if GVb and GVb.busy and GVb.busy() then return end; N.on_chained(ch, on) end)) end)
  pcall(function() Events.on("ForgottenGUI::showTradeWindow", guarded("trade", function(gui, a, b) local GVb = rawget(_G, "KMM_Gov"); if GVb and GVb.busy and GVb.busy() then return end; N.on_trade(a, b) end)) end)
  N.log("debt hooks registered")
end

-- tick ------------------------------------------------------------------------------------------------------------------------
function N.tick()
  if N.dn() then return end
  local cfg = N.cfg()
  if cfg.enabled == false or os.clock() - N.last < cfg.tick_s then return end
  N.last = os.clock()
  do   -- another save or world in the same session: the line queue and candidates of the previous world are forgotten
    local okc, Cc = pcall(function() return rawget(_G, "KMM_Conductor") end)
    local okS, Sc = pcall(function() return okc and Cc and Cc.state and Cc.state() end)
    if okS and Sc then N.sync(Sc) end
  end
  if not N.hooked then N.hooks() end
  if not N.deeds_sub then N.sub_deeds() end
  do local GVb = rawget(_G, "KMM_Gov"); if not (GVb and GVb.busy and GVb.busy()) then N.debt_drain() end end
  if #N.said > 0 then N.flush_said() end
  local M, O, D, C, S = N.outlaws()
  if not M then return end
  if not N.hlive(N, "beat_off", "KMM_Nemesis.beat") and cfg.rival_p_beat ~= false then
    local okb, eb = pcall(N.beat_scan, C, S)
    if not okb then N.hbad(N, "beat_off", "KMM_Nemesis.beat", "beat memory", eb) else N.hdone("KMM_Nemesis.beat") end
  end
  if next(N.cand) then N.resolve(M, O, D, C, S) end
  if N.nf_n > 0 and not N.hlive(N, "npc_off", "KMM_Nemesis.npc") then
    local okn, en = pcall(N.npc_step, C, S, D)
    if not okn then N.hbad(N, "npc_off", "KMM_Nemesis.npc", "npc brain", en) else N.hdone("KMM_Nemesis.npc") end
  end
  if N.appr and next(N.appr) and not N.hlive(N, "appr_off", "KMM_Nemesis.appraise") then
    local oka, ea = pcall(N.appraise_step, C, S)
    if not oka then N.appr_stop(C, nil, ea) else N.hdone("KMM_Nemesis.appraise") end
  end
  if N.regroup_now and not N.hlive(N, "regroup_off", "KMM_Nemesis.regroup") then N.regroup_now = nil; N.regroup_safe(M, O, math.floor(N.day(C))) end
  if not N.hlive(N, "scars_off", "KMM_Nemesis.scars") then
    local oks, es = pcall(N.scars, C, S, D)
    if not oks then N.hbad(N, "scars_off", "KMM_Nemesis.scars", "scars", es) else N.hdone("KMM_Nemesis.scars") end
  end
  if not N.hlive(N, "rescue_off", "KMM_Nemesis.rescue") then
    local okr, er = pcall(N.rescue_step, C, S)
    if not okr then N.hbad(N, "rescue_off", "KMM_Nemesis.rescue", "rescue", er) else N.hdone("KMM_Nemesis.rescue") end
  end
  if not N.hlive(N, "talk_off", "KMM_Nemesis.talk") then
    local okt, et = pcall(N.town_talk, C, S)
    if not okt then N.hbad(N, "talk_off", "KMM_Nemesis.talk", "town_talk", et) else N.hdone("KMM_Nemesis.talk") end
  end
  if not N.hlive(N, "chron_off", "KMM_Nemesis.chronicle") then
    local okh, eh = pcall(N.chronicle, C, S)
    if not okh then N.hbad(N, "chron_off", "KMM_Nemesis.chronicle", "chronicle", eh) else N.hdone("KMM_Nemesis.chronicle") end
  end
  if not N.hlive(N, "greet_off", "KMM_Nemesis.greet") then
    local okg, eg = pcall(N.greet, C, S)
    if not okg then N.hbad(N, "greet_off", "KMM_Nemesis.greet", "greet", eg) else N.hdone("KMM_Nemesis.greet") end
  end
  if not N.hlive(N, "amb_off", "KMM_Nemesis.ambient") then
    local oka, ea = pcall(N.ambient, C, S)
    if not oka then N.hbad(N, "amb_off", "KMM_Nemesis.ambient", "ambient", ea) else N.hdone("KMM_Nemesis.ambient") end
  end
  local X = N.state(S)
  local day = math.floor(N.day(C))
  if day <= 0 then return end
  if not X.day then X.day = day end
  if day > X.day then
    for d = X.day + 1, math.min(day, X.day + 3) do
      N.day_step(M, O, D, C, S, d); N.debts_day(C, S, d); N.owe_day(S, d)
      if not N.hlive(N, "regroup_off", "KMM_Nemesis.regroup") then N.regroup_safe(M, O, d) end   -- and with the assessment off: the "wander" package does not stay forever
      if not N.hlive(N, "co_off", "KMM_Nemesis.company") then
        local okc, ec = pcall(N.co_day, M, O, D, C, S, d)
        if not okc then N.hbad(N, "co_off", "KMM_Nemesis.company", "company", ec) else N.hdone("KMM_Nemesis.company") end
      end
    end
    X.day = day
  end
end
function N.regroup_safe(M, O, d, force)   -- regroup under its own flag: an error disables only it
  local ok, e = pcall(N.regroup_day, M, O, d, force)
  if not ok then N.hbad(N, "regroup_off", "KMM_Nemesis.regroup", "regroup", e) else N.hdone("KMM_Nemesis.regroup") end
end
function N.guarded()
  local ok, err = pcall(function()
    local G = rawget(_G, "KMM_Gov")
    if G and G.run then return G.run("nemesis", N.tick) end
    return N.tick()
  end)
  if not ok then N.fail("tick", err) else N.hdone("KMM_Nemesis.module") end
end

KMM_Nemesis = {
  on_player_hit = function(v, a) return N.on_player_hit(v, a) end,
  on_npc_hit = function(v, a) return N.on_npc_hit(v, a) end,   -- NPC brain: an NPC's blow on an NPC of another faction
  npcs = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state(); return S and N.npc_reg(S) or {} end,
  on_spawn = function(o, leader) return N.on_spawn(o, leader) end,
  on_dead = function(o, how) return N.on_dead(o, how) end,
  on_player_attacked = function(fid) return N.on_player_attacked(fid) end,
  on_hunt = function(pl, hfid, client, amount) return N.on_hunt(pl, hfid, client, amount) end,
  hunt_bonus = function(hfid) return N.hunt_bonus(hfid) end,
  hunters = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state(); return S and N.hunters(S) or {} end,
  on_first_aid = function(st, pt, dt) return N.on_first_aid(st, pt, dt) end,
  on_lockpick = function(st, lvl, ok) return N.on_lockpick(st, lvl, ok) end,
  on_chained = function(ch, on) return N.on_chained(ch, on) end,
  banter = function(typ, deed) return N.banter(typ, deed) end,
  hook_off = function() return N.hook_off or {} end,
  deeds = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state(); return S and N.state(S).deeds or {} end,
  town_talk_off = function() return N.talk_off end,
  ambient_off = function() return N.amb_off end,
  trait_of = function(nm) return N.trait_of(nm) end,
  greet_off = function() return N.greet_off end,
    -- an event of the conductor chronicle (ev.id) is already written by the Nemesis chronicle into the messages tab (addMessage ok): true; the second value - it stands in the queue
  chronicled = function(id)
    if id == nil then return false, false end
    local sent = N.chron_sent ~= nil and N.chron_sent[id] == true
    local q = false
    for _, x in ipairs(N.chron_qi or {}) do if x == id then q = true end end
    return sent, q
  end,
    -- greet for the CURRENT visit to town tsid: said = a resident already spoke (the line is queued/said); pending = the player is in this town and greet may still
    -- speak (waits for greet_delay_s or a resident nearby). A visit ends when the player left the town. For KMM_Rumors: do not speak second in a row.
  greet_said = function(tsid)   -- Nemesis is off (error/greet_off) - greet will not speak: false, false (otherwise "waiting" forever silences Rumors' small talk)
    if N.off or N.greet_off then return false, false end
    return N.greet_visit ~= nil and N.greet_visit == tsid, (N.greet_town == tsid and N.greet_at ~= nil and N.greet_visit == nil) end,
  chronicle_off = function() return N.chron_off end,
  on_trade = function(a, b) return N.on_trade(a, b) end,
  player_title = function() local C = rawget(_G, "KMM_Conductor"); return C and N.title(C) end,
  base_fail = function() return N.base_fail end,
  counts = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state(); return S and N.state(S).cnt or {} end,
  company = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state(); return S and N.state(S).co end,
  captives = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state(); return S and N.state(S).captives or {} end,
  debts = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state(); return S and N.state(S).debts or {} end,
  owe = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state(); return S and N.state(S).owe or {} end,
  on_deed = function(ev) return N.on_deed(ev) end,
  deeds_off = function() return N.deeds_off end,
  rivals = function() local M, O = N.outlaws(); return O and N.rivals(O) or {} end,
  remember = function(leader, tagname) return N.remember(leader, tagname) end,
  disabled = function() return N.off and { nemesis = true } or {} end,
  appraisals = function() return N.appr_n or {} end,
  worth = function() local ok, W = pcall(N.worth, rawget(_G, "KMM_Conductor")); return ok and W or nil end,   -- the player's wealth/fame (vanilla numbers)
  poor = function() return N.poor(rawget(_G, "KMM_Conductor")) end,   -- nothing to take and nobody to fear (contempt, Traces gate, Herds predators)
  appraise_off = function() return N.appr_off end,
  withdrew_recent = function(x, days) local ok, r = pcall(N.withdrew_recent, x, days); return ok and r == true end,
  _tick = function() N.last = -1000; N.tick() end,
  _N = N,
}
if Events and Events.on then pcall(Events.on, "GameWorld::charsUpdate", N.guarded) end

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Nemesis ~= nil then rawset(_G, "KMM_Nemesis", KMM_Nemesis) end
