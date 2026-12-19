# Decisions: current choices

The latest decision wins. Status: yes (in force), proposed, written (not built). Each line says what holds today.

- [0001](0001-fix-modules-do-not-disable.md) yes: a module with no or a bad effect gets a root-cause fix; a switch is a one-session emergency stop with a repair task; module and data on one loop merge (module decides, data executes).
- [0002](0002-plan-first-run-chosen-blocks.md) yes: new ideas and large tasks start as a plan in blocks; only approved blocks run, each as a task file; course changes are new ADRs.
- [0003](0003-pillars-and-signs.md) yes: docs/concept.md pillars (P5 added by 0004) and their save signs; every module names its pillar; a part serving none is revised.
- [0004](0004-town-shelter-gear-by-place.md) yes: towns are shelters under pressure (P5); bars and town staff carry no RELIC, T5 or power armour; hostile squads stop outside the walls; gear by place and role on one arms scale.
- [0005](0005-save-compat-lowest-priority.md) yes: save compatibility is the lowest priority until the build is finished; signs are read from a new game; build output stays deterministic.
- [0006](0006-warbands-postapocalypse-cyberpunk.md) yes: tone is warbands, post-apocalypse and cyberpunk as one layer; new content must give a warband a reason to fight, trade, hunt, hide or remember; off-world relics stay rare.
- [0007](0007-definition-of-done.md) proposed: the build is ready after 3 ordinary sessions without crash, with pillar signs, a loading save and every module on; then freeze, a new ADR returning save compatibility, publication on the owner's word.
- [0008](0008-mechanics-first-vanilla-base.md) yes (amended: vanilla combat returns and the Astartes numbers of points 3-4 withdrawn; the attacker slot count stays 5 as the player's own setting; Elite race has 1.5x part health): mechanics and NPC behaviour before news and texts; no logic over the player's orders; no surrender or mercy.
- [0009](0009-grimdark-world-psychology.md) yes: cruelty is behaviour under scarcity, the same law for NPCs and the player, no scaling to the player, defeat is a continuation with a way out; the player's own fighting, healing and gear settings change only on the owner's word.
- [0010](0010-own-system.md) proposed (recheck against docs/vanilla/ before building; the player-side numbers are withdrawn): one own system of flesh, hunger, defeat as a trade, faction temper, gear by place, growth from risk, money, recruitment, races.
- [0011](0011-understand-the-game-first.md) yes: describe the mechanic from player guides and game files, map the pipeline, only then design; no change for a topic not yet covered.
- [0012](0012-raids-by-base-crown-xp.md) yes: no raid copies sized by the player's base; Crown caps (attack 25, defence 15, unarmed 10, multipliers 1.35); experience curve stays 5 / 30.
- [0013](0013-criminal-world.md) proposed (stages marked pending wait for research files): living bounties, hunters, robbery and circulation of goods; one price of a head (vanilla bounty topped up, never doubled); one law for the player and NPCs; staged install by passive signs.
- [0014](0014-gang-fates.md) yes; written, not built (amended: generalised by 0015; the state-power exclusion and the host rule are replaced there): gang fates after the chief falls, a gang without a chief makes no organised raid, a vanished gang stays gone.
- [0015](0015-faction-fates.md) yes; written, not built (amended 04.12: a fallen power revives only while it holds a town, money or a living squad; the succession crisis ends by state, 45-120 days only the cap): one fate pattern for every organised faction by level, outcomes reach the player through the environment.
- [0016](0016-asked-questions-decided.md) yes; written, not built: the lead decides development questions by the logic of the world; widen the world and NPC side, take nothing from the player, repair data defects.
- [0017](0017-model-entry-mechanic-exit.md) yes (audit docs/ideas/exit-audit.md): every decision is a chain decision -> lever -> what the player sees; a decision without a lever is Next, not done; signs: the decision line and `acted <lever>`.
- [0018](0018-open-world-from-the-start.md) yes (amended: world events start at about day 2, every actor exists from day one): one open world, no acts or calendar turnover, the world may end in any state, people refill, start-only content lives in the world (docs/ideas/open-world.md, start-content.md).
- [0019](0019-move-to-meitou.md) yes: Meitou is the only engine; data mods plus one C# code mod; nothing the engine already does is built again, no crutch of the old engine moves over, a feature without a visible result after one fix goes. Where an older decision names a Lua module or the plugin, its intent holds and its means do not.
- [0020](0020-mod-set-is-settled.md) yes: the mod set is settled on 19.12.2026 for Meitou v0.36.0; rules/engine_register.json has a verdict for every mod, feature and stream; a mod is reopened only by a new engine, a changed mod or a fault seen in a run.

## Refused or impossible (do not propose again)
| item | why |
|---|---|
| surrender, mercy, consequences of a finishing blow | no engine action or killer event |
| scaling enemies to the player, squads spawned only for the player | concept rules 2, 6 |
| ore depletion | no data field; the ore module was removed on the playtest word (26.11) |
| changing the attacker slot count | the player's own setting (27.11) |
| returning combat balance to vanilla by default, weakening Astartes | playtest word 27.11 (own system) |
| changing damage multiplier, limb recovery and decay, hunger for balance | game settings (playtest word 27.11) |
| alliance campaigns, tribute campaigns for every faction, an heir to a dead boss (overridden by 0014 for gangs and by 0015 for every level) | audit of 27.11 (task T-022, git history) |
| night windows as a way to make nights stronger | data only gives a day rest |
| script logic over the player's orders to the squad | the player's orders have priority |
| new dependency, reproducibility and doc-check infrastructure for its own sake | playtest word 27.11 |
| wages for the player's recruits and any charge taken from the player's squad by itself (upkeep, timed tax, timed wear) | playtest word 04.12: "no wages, never such mechanics" |
