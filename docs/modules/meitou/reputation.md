# Reputation (`kmm.reputation`)

Living-world memory of player deeds, faction standings, coalitions, and diplomatic interactions (`config/reputation.json`).

- Implements `IBountyPaymentObserver`, `ICrimeObserver`, `IRelationChangeObserver`, `IWarObserver`, `ICoalitionObserver`, `IBedFilter`, `ICarryObserver`, `IDialogueChoiceObserver`, `IWorldReady`, `IModSaveData`, and `IStateHashed`.
- Tracks per-faction `Trusted Hunter` (3+ bounties: `0.90x` shop discount, faction bed hospitality, town heat relief) and `Notorious Outlaw` (3+ crimes: `1.35x` buy / `0.50x` sell penalty, faction bed refusal).
- Opens free beds at public player outposts to friendly visiting squads via `IBedFilter`.
- Logs war outbreaks (`war_started`), coalition formations (`coalition_formed`), notable unique captures (`target_captured`), unique audiences (`audience_held`), and watch/pacifier bribery (`watch_bribed` -> faction-distinct heat relief in `Economy`).
- Publishes live faction standings snapshot to `Chronicle` (`FAME` tab).
