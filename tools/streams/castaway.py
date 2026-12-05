"""The Castaway start's world flag (rules/streams/fix.json castaway_world): a FACTION with no members and default relation 0
(marker) and a WORLD_EVENT_STATE "player ally: marker". The Castaway NEW_GAME_STARTOFF sets the marker's relation to 100 (faction
relations), no other start and no event touches it, so the state is true only in a game begun as Castaway (tools/session_report.py
reads it to know the start). 26.11 lore check: everything once hung on the flag (the Dust Bandit nest, raid, camp and Hub bar
rivals of the 21.11 start in The Hub; the barge, the magistrate's strongbox, the guards who walked away, the wreck and its talk)
had no support in the game data and is gone. A record keeps its sid (synergy registry, key "cast:")."""
from kmod import Ref


def apply(ctx, s, R, start_sid, syn):
    if not R.get("enabled") or not start_sid:
        return
    reg = syn["reg"]
    sid = lambda k: reg.sid("cast:" + k)   # noqa: E731
    mk = s.new("FACTION", R["marker"]["name"], sid=sid("marker"),
               values={"default relation": 0, "not real": True, "offers bounties": False})
    s.new("WORLD_EVENT_STATE", R["marker"]["state"], sid=sid("state"),
          values={"notes": "true only in a game begun with the Castaway start (its faction relations)", "player involvement": False},
          refs={"player ally": [Ref(mk.sid, 1, 0, 0)]})
    s.mb.items[start_sid].refs["faction relations"] = [Ref(mk.sid, 100, 0, 0)]
    reg.save()
