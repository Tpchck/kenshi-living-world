"""DIPLO stream: player diplomacy through dialogues with leaders, diplomats and chiefs of factions (rules/streams/diplo.json).

New records (existing ones are untouched, except ONE category of references):
- DIALOGUE "KMM Diplomacy" (PLAYER_TALK_TO_ME) - available only if the speaking player character holds an "Envoy's Seal"
  (condition "target has item"), so vanilla leader conversations are not overridden;
- DIALOGUE_LINE tree: greeting -> submenu "treaties" / "tribute" / farewell; player offers: non-aggression, trade, alliance,
  tribute demand. Wave 3 (2026-11-19): oath, submission demand, vassal tribute payment/collection and treaty break removed
  from the parent lines (CLOSED_KINDS; records stay for the save), letter items are no longer issued;
  faction answers: consent / counter tribute demand (2 tiers) / refusal - by token items that Lua issues
  (condition "target has item"); fallback answer without a token - "not today";
- the outcome changes relations through the vanilla line effect DA_AFFECT_RELATIONS (rules rel_effects); the Lua decision reads vanilla
  relations (FactionRelations) and faction data (strength, neighbours from rules/conductor.json) - it has no model of its own;
- DIALOG_ACTION: conditions (DC_PLAYERMONEY) and actions (DA_TAKE_MONEY / DA_GIVE_MONEY / DA_AFFECT_RELATIONS) - amounts in data;
- ITEM: envoy seal, tokens (letters are records for the save);
- LUA_SCRIPT (type 322 KenshiLua): "run lua script" on lines -> scripts/dialogue/kmm_diplo_line.lua (dialogue bridge).
Existing CHARACTER: only the "dialogue" reference category (extra PLAYER_TALK_TO_ME) - no other stream changes it.
S4 (world conditions, rules/streams/diplo.json "world"): one reserved condition DC_FACTION_VARIABLE "KMM_WORLD" = base+code,
answered by the Dialogue::_checkCondition hook in kmm_diplo.lua (O(1) by the flag table). With it:
- envoy answers are duplicated by "twins" without a token (a condition instead of "target has item"; with a live Lua hook no tokens are issued);
- monologue lines of traders/barmen/guards (EV_I_SEE_NEUTRAL_SQUAD) by the town where the player stands: the owner is hostile to the player
  (vanilla relations) / the owner changed; the player bounty - by vanilla DC_BOUNTY_AMOUNT_ACTUAL; codes of the former model
  (DEAD_WORLD_CODES: hunger, abundance, siege, unrest, nickname, rival) are not attached to packages;
  existing DIALOGUE_PACKAGE: only extra "dialogs" references.
X3 (duel challenge, rules "duel"): DIALOGUE for addConversation at runtime to leaders of rival squads (EV_PLAYER_TALK_TO_ME), condition
duel_open; player challenge -> leader answer by condition duel_accept / duel_refuse (decided by Lua); acceptance - vanilla attack effects
DA_FLAG_TEMP_ENEMY + DA_ATTACK_CHASE_FOREVER (like the vanilla "Beat him down. Strip his stuff."); without the hook - a fallback refusal.
Map of lines/tokens/envoys, factions (strength, neighbours), town owners and prospector templates for Lua -> build/KMM_Diplo/scripts/kmm_diplo_data.lua."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os
import re

import kmod
from kmod import F32, FilePath, Ref

ROOT = KMM_ROOT
OUT_DIR = os.path.join(ROOT, "build", "KMM_Diplo", "scripts")
LUA_SCRIPT_TYPE = 322          # itemType.LUA_SCRIPT (KenshiLua fcs.def)
SCRIPT_FILE = "dialogue/kmm_diplo_line.lua"
T_ME, T_TARGET = 0, 1          # TalkerEnum
DC_PLAYERMONEY, CE_EQUALS, CE_LESS_THAN, CE_MORE_THAN = 2, 0, 1, 2
DC_TARGET_IN_TALKING_RANGE, DC_IN_MY_BUILDING, DC_IS_ENEMY, DC_IS_PLAYER, DC_BOUNTY_AMOUNT_ACTUAL = 16, 17, 25, 36, 47   # DialogConditionEnum
DA_TAKE_MONEY, DA_GIVE_MONEY = 8, 9
DA_ATTACK_CHASE_FOREVER, DA_FLAG_TEMP_ENEMY = 6, 21   # DialogActionEnum (X3: duel challenge)
DA_AFFECT_RELATIONS = 4        # DialogActionEnum: vanilla edit of the speaker faction relation with the listener faction (v0)

KINDS = ["nonaggression", "trade", "alliance", "fealty", "submission", "tribute"]
# Wave 3 (ARCH): there are no conductor treaties any more. Oath and submission (vassalage), vassal tribute, treaty break, letters and
# world lines from conductor modules are closed: the records stay (sid), the references to them from the tree and packages are removed.
CLOSED_KINDS = {"fealty", "submission", "liege_tribute", "vassal_tribute", "renounce"}
DEAD_WORLD_CODES = {"town_hungry", "town_plenty", "town_siege", "town_unrest", "town_emptied", "player_title", "rival_alive", "rival_here"}
COUNTER_KINDS = {"nonaggression", "trade", "alliance", "fealty"}
TOKENS = ["accept", "refuse", "counter_s", "counter_l", "liege_due", "vassal_due", "has_pact"]

TXT = {
    "greet": ["You carry an envoy's seal. Speak, then. What do the Nameless want of us?",
              "An envoy? Hm. Say your piece, and say it quickly.",
              "So the Nameless send words instead of blades. I'm listening."],
    "propose": {
        "nonaggression": ["Let there be no blood between us. A pact of non-aggression."],
        "trade": ["Open your markets to us, and ours to you. A trade agreement."],
        "alliance": ["We share enemies. Stand with us: an alliance."],
        "fealty": ["We would swear fealty to you. Take the Nameless as your vassals."],
        "submission": ["Bend the knee. Become our vassals and we will shield you."],
        "tribute": ["Pay us tribute, and we'll leave you in peace."],
    },
    "accept": {
        "nonaggression": ["Agreed. Our blades stay sheathed, so long as yours do.", "Very well. No war between us. Do not make me regret it."],
        "trade": ["Agreed. Your caravans will find our gates open.", "Trade, then. Profit makes better friends than blood."],
        "alliance": ["Then we stand together. Your enemies are ours.", "An alliance it is. Call, and we will answer, if we can."],
        "fealty": ["Kneel, then. You serve us now. Pay your dues and we will guard your back.",
                   "Accepted. The Nameless are ours. Do not forget your tribute."],
        "submission": ["...We have no choice. We are yours. Spare our people.", "So be it. We bend the knee. Our tribute will be ready."],
        "tribute": ["Take it, and be gone.", "Here. May it choke you."],
    },
    "refuse": {
        "nonaggression": ["No. We do not bargain with the likes of you.", "Peace with you? Not today."],
        "trade": ["We have no use for your trade.", "Our markets are closed to you."],
        "alliance": ["An alliance? You are not worth the risk.", "We do not bind ourselves to strangers."],
        "fealty": ["We have no need of vassals like you.", "Serve someone else."],
        "submission": ["Never. Come and take it, if you can.", "You mistake us for cowards."],
        "tribute": ["Tribute? Come and collect it with a sword.", "Not a single cat. Get out."],
    },
    "counter": ["Words are cheap. {n} cats, and you have your pact.", "It can be done, for {n} cats."],
    "pay": "Done. ({n} cats)",
    "decline": "Too steep. Forget it.",
    "paid_ack": ["Then it is agreed.", "Good. We have a pact."],
    "declined_ack": ["Then we have nothing more to discuss.", "Your loss."],
    "consider": ["I cannot answer that today. Come back another time.",
                 "Not today. Ask us again when the dust settles."],
    "pay_tribute": "Our tribute, as agreed. ({n} cats)",
    "pay_tribute_ack": ["Your loyalty is noted.", "Good. You keep your word."],
    "collect": "I've come for the tribute you owe us.",
    "collect_ack": ["Here. Count it if you must.", "Take it. As agreed."],
    "renounce": "Our pact is over.",
    "renounce_ack": ["So be it. Remember that we remember.", "Then go. We will not forget this."],
    "menu_treaty": "Let us talk about treaties.",
    "menu_tribute": "Let us talk about tribute.",
    "sub_treaty": ["What manner of pact do you have in mind?", "Treaties, then. Name your terms."],
    "sub_tribute": ["Tribute. Go on.", "Ah, the matter of dues. Speak."],
    "nevermind": "Never mind.",
    "anything_else": ["As you wish. Is there anything else?", "Very well. Anything more?"],
    "bye": "Farewell.",
    "bye_ack": ["Go, then.", "Safe roads."],
}

# S4: world lines. Key - condition code (rules "world".codes) or "bounty" (vanilla player bounty condition); (score, texts).
TXT_WORLD = {
    "trade": {
        "town_siege": (30, ["Gates shut, roads cut. Prices only go one way now.", "You came in through that? Brave or stupid. Buy something either way.",
                            "Nothing comes in, nothing goes out. What's on the shelf is all there is."]),
        "owner_captured": (25, ["New masters, new taxes. Same empty bellies.", "Different flag over the gate. The prices noticed before we did."]),
        "town_hungry": (20, ["Food's dear. Half this town eats once a day.", "No grain worth the name left. Buy it or don't, but don't haggle.",
                             "Hungry folk get desperate. Keep your pack close in here."]),
        "town_emptied": (18, ["Used to be busy here. Then the raids came. Now it's me and the flies.",
                              "Half the houses stand empty. Nobody's coming back for them."]),
        "town_unrest": (16, ["Keep your voice down. The streets are angry and the guards are jumpy.",
                             "Trouble brewing out there. Spend your cats and get off the street."]),
        "owner_hostile": (15, ["Your kind isn't welcome here. Your cats are. Be quick.", "I'll trade. The guards won't be so friendly. Don't linger."]),
        "rival_here": (14, ["Someone was in here asking after you. Didn't leave a name. Left a look.",
                            "A hard type's been around, asking where you drink. I said I didn't know."]),
        "bounty": (12, ["There's paper on your head. Pay, drink, leave. I never saw you.", "Bounty hunters shop here too, you know. Be quick."]),
        "player_title": (10, ["I know that face. They talk about you from here to the Hub.", "You're the one from the stories. Thought you'd be taller."]),
        "town_plenty": (8, ["Shelves are full for once. Enjoy it. It never lasts.", "Good season. Prices are down, for now."]),
        "rival_alive": (4, ["Word is somebody's hunting you. Not my business. Pay first."]),
    },
    "guard": {
        "town_siege": (30, ["Move along. Everyone on the walls has a job. Find one or get out of the way.",
                            "Stay off the gate. If they break through, you're on your own."]),
        "owner_captured": (25, ["This town has new masters. Their law now. Learn it fast.",
                                "Old banners came down. Don't ask who put up the new ones."]),
        "town_unrest": (20, ["Trouble in the streets. Step wrong and you'll be part of it.", "Riots last night. Give me a reason. Any reason."]),
        "town_hungry": (18, ["Hungry folk steal. Thieves get the cage. Don't be hungry here.",
                             "Food's short. Anyone caught with a stolen sack hangs. Remember that."]),
        "owner_hostile": (15, ["I'm watching you, outsider. One wrong move.", "Your people and mine are no friends. Keep your hands where I can see them."]),
        "rival_here": (12, ["Somebody's been asking at the gate about you. Settle it outside the walls."]),
        "player_title": (10, ["I've heard of you. Don't make me prove the stories wrong.", "So you're the famous one. Keep the fame outside the walls."]),
    },
    "rival": {
        "player_title": (20, ["So you're the one they tell stories about. Let's see how this one ends.", "Big name. Small grave."]),
        "bounty": (10, ["Your head's worth more than mine now. Funny how that goes.", "Every hunter in the land wants you. I just want you first."]),
        None: (0, ["There you are. I've been walking your tracks for days.", "You should have finished it when you had the chance.",
                   "Stand still. This won't take long."]),
    },
}

# X3: duel challenge (leader of a rival squad, the conversation is added at runtime)
TXT_DUEL = {
    "greet": ["What do you want?", "You're in my way. Talk.", "Hm. You again, or someone like you. Speak."],
    "challenge": "I challenge you. You and me, until one of us is in the dirt. No blood feud after.",
    "accept": ["Ha! Finally, someone with a spine. Come on, then.", "Done. When you wake up, your purse will be lighter.",
               "One on one? Gladly. Try to stay standing."],
    "refuse": ["Not worth my time. Come back some other day.", "No. Not today, not with you.", "Find someone else to lose to."],
    "busy": ["Not today."],
    "never": "Never mind.",
    "never_ack": ["Then get out of my way.", "Thought so."],
}


def lua_lit(v, ind=""):
    """Python -> Lua literal (dict/list/str/num/bool)."""
    if v is None:
        return "nil"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(v, list):
        return "{ " + ", ".join(lua_lit(x, ind) for x in v) + " }"
    if isinstance(v, dict):
        inner = ind + " "
        parts = [f"{inner}[{lua_lit(str(k))}] = {lua_lit(x, inner)}" for k, x in v.items()]
        return "{\n" + ",\n".join(parts) + "\n" + ind + "}"
    raise TypeError(v)


LORE_FILE = os.path.join(ROOT, "rules", "lore", "diplo_lore.json")


def lore_build(ctx, s, M, T_ME, T_TARGET, line, child, trader_why, extra_dlg):
    """Branch "What is the word on the world?" for uniques (chronicle "Twilight of Relics"): a separate DIALOGUE per character, an extra entry in "dialogue"
    (PLAYER_TALK_TO_ME), without the envoy seal, without overriding trade conversations; vanilla references are untouched."""
    if not os.path.exists(LORE_FILE):
        return
    L = json.load(open(LORE_FILE, encoding="utf-8"))
    by_name = collections.defaultdict(list)
    for ch in ctx.all("CHARACTER"):
        if ch.values.get("unique") and not ch.values.get("dumb") and not ch.values.get("slave"):
            by_name[ch.name].append(ch)
    linked, skipped, missing = [], [], []
    for i, e in enumerate(L["entries"]):
        hits = [c for c in by_name.get(e["name"], []) if not e.get("mod") or ctx.origin.get(c.sid) == e["mod"]]
        if not hits:
            missing.append(e["name"])
            continue
        dl = s.new("DIALOGUE", "KMM Lore: " + e["name"], values={
            "for enemies": False, "locked": False, "monologue": False, "one at a time": False,
            "chance permanent": F32(L["chance"]), "chance temporary": F32(100.0), "repetition limit": 0,
            "score bonus": 0, "target is type": 0, "tag": "KMM_Lore"})
        hook = child(dl, line(T_ME, e["hook"]))
        q1 = child(hook, line(T_TARGET, L["q_world"]))
        a1 = child(q1, line(T_ME, e["world"]))
        q2 = child(a1, line(T_TARGET, L["q_relics"]))
        a2 = child(q2, line(T_ME, e["relics"]))
        q3 = child(a2, line(T_TARGET, L["q_thanks"]))
        child(q3, line(T_ME, L["close"][i % len(L["close"])]))
        qb = child(hook, line(T_TARGET, L["q_bye"]))
        child(qb, line(T_ME, L["bye_ack"]))
        for ch in hits:
            if trader_why(ch):
                skipped.append(ch.name)
                continue
            extra_dlg[ch.sid].append(Ref(dl.sid, 0, 0, 0))
            linked.append(ch.sid)
    s.report["lore_dialogues"] = len(L["entries"]) - len(missing)
    s.report["lore_characters"] = len(linked)
    ctx.lore_linked = linked
    ctx.lore_missing = missing
    ctx.lore_skipped = skipped


VOICES_FILE = os.path.join(ROOT, "rules", "lore", "faction_voices.json")


def voices_build(ctx, s, M, T_ME, T_TARGET, line, child, trader_why):
    """VOICES (2026-11-17): the same «What is the word on the world?» branch as lore_build for factions that had no voice
    (rules/lore/faction_voices.json). named: a unique character matched by name and source mod; generic: non-unique
    characters by sid, every instance speaks the lines. Shared lines (questions, farewells, chance) come from diplo_lore.json.
    Runs as the last record-creating step of the stream, so the ids of all earlier records never move."""
    if not os.path.exists(VOICES_FILE):
        return
    V = json.load(open(VOICES_FILE, encoding="utf-8"))
    L = json.load(open(LORE_FILE, encoding="utf-8"))
    by_name = collections.defaultdict(list)
    for ch in ctx.all("CHARACTER"):
        if ch.values.get("unique") and not ch.values.get("dumb") and not ch.values.get("slave"):
            by_name[ch.name].append(ch)
    entries = []
    for e in V.get("named", []):
        hits = [c for c in by_name.get(e["name"], []) if not e.get("mod") or ctx.origin.get(c.sid) == e["mod"]]
        entries.append((e["name"], e, hits))
    for e in V.get("generic", []):
        hits = [M[x] for x in e["characters"] if x in M and M[x].type_name == "CHARACTER" and ctx.in_game(x)
                and not M[x].values.get("dumb") and not M[x].values.get("slave")]
        entries.append((e["faction"], e, hits))
    for i, (title, e, hits) in enumerate(entries):
        hits = [c for c in hits if not trader_why(c)]
        if not hits:
            s.report["voices_missing:" + title] = 1
            continue
        dl = s.new("DIALOGUE", "KMM Voice: " + title, values={
            "for enemies": False, "locked": False, "monologue": False, "one at a time": False,
            "chance permanent": F32(L["chance"]), "chance temporary": F32(100.0), "repetition limit": 0,
            "score bonus": 0, "target is type": 0, "tag": "KMM_Lore"})
        hook = child(dl, line(T_ME, e["hook"]))
        q1 = child(hook, line(T_TARGET, L["q_world"]))
        a1 = child(q1, line(T_ME, e["world"]))
        q2 = child(a1, line(T_TARGET, L["q_relics"]))
        a2 = child(q2, line(T_ME, e["relics"]))
        q3 = child(a2, line(T_TARGET, L["q_thanks"]))
        child(q3, line(T_ME, L["close"][i % len(L["close"])]))
        qb = child(hook, line(T_TARGET, L["q_bye"]))
        child(qb, line(T_ME, L["bye_ack"]))
        for ch in hits:
            s.add_refs(ch.sid, "dialogue", [Ref(dl.sid, 0, 0, 0)])
            s.report["voices_characters"] += 1
        s.report["voices_dialogues"] += 1


def astartes_build(ctx, s, M, T_ME, T_TARGET, line, child, extra_dlg, A):
    """A1 (2026-11-15, docs/LORE_ASTARTES.md): conversation with a space-marine order - a separate DIALOGUE "KMM Order: <faction>" per order,
    extra entry in CHARACTER "dialogue" (PLAYER_TALK_TO_ME, as lore_build) for members of order squads (leader/squad/squad2; squads and ranks
    are created by the relics stream, astartes_chapters); condition "my faction" = the order - attached mod uniques speak this way only in an order squad.
    Chain without cycles: greeting -> who are you -> what do you want -> enemies of the faith -> farewell (and a short farewell at once)."""
    if not A or not A.get("enabled"):
        return
    import lorefit   # folded stub factions do not speak for a name
    folded = lorefit.folded_factions()
    facs = {}
    for f in ctx.all("FACTION"):
        if f.sid not in folded:
            facs.setdefault(f.name, f)
    for e in A["orders"]:
        f = facs.get(e["faction"])
        if f is None:
            s.report["astartes_order_missing:" + e["faction"]] = 1
            continue
        mem = sorted({r.target for q in ctx.all("SQUAD_TEMPLATE") if q.refs.get("faction") and q.refs["faction"][0].target == f.sid
                      for c in ("leader", "squad", "squad2") for r in q.refs.get(c, []) if r.target in M and M[r.target].type_name == "CHARACTER"})
        dl = s.new("DIALOGUE", "KMM Order: " + e["faction"], values={
            "for enemies": False, "locked": False, "monologue": False, "one at a time": False,
            "chance permanent": F32(A["chance"]), "chance temporary": F32(100.0), "repetition limit": 0,
            "score bonus": 0, "target is type": 0, "tag": "KMM_Order"})
        dl.refs["my faction"] = [Ref(f.sid, 0, 0, 0)]
        hook = child(dl, line(T_ME, e["hook"]))
        q1 = child(hook, line(T_TARGET, A["q_who"]))
        a1 = child(q1, line(T_ME, e["who"]))
        q2 = child(a1, line(T_TARGET, A["q_goal"]))
        a2 = child(q2, line(T_ME, e["goal"]))
        q3 = child(a2, line(T_TARGET, A["q_foe"]))
        a3 = child(q3, line(T_ME, e["foe"]))
        q4 = child(a3, line(T_TARGET, A["q_bye"]))
        child(q4, line(T_ME, e["bye"]))
        qb = child(hook, line(T_TARGET, A["q_bye"]))
        child(qb, line(T_ME, e["bye"]))
        for sid in mem:
            extra_dlg[sid].append(Ref(dl.sid, 0, 0, 0))
        s.report["astartes_order_dialogues"] += 1
        s.report["astartes_order_speakers"] += len(mem)
        s.report[f"astartes_order:{e['faction']}"] = len(mem)


def build(ctx, s, rules):
    M = ctx.M
    cond = __import__("conductor_data").load()   # rules/conductor_params.json + rules/conductor_world.json
    pf = cond["player_faction"]
    money = rules["money"]
    E = rules["envoys"]
    lines_map = {}

    # ---- helper records -------------------------------------------------------------------------------
    def texts(lst, **fmt):
        lst = [lst] if isinstance(lst, str) else lst
        return {f"text{i}": t.format(**fmt) for i, t in enumerate(lst)}

    def line(speaker, text, score=0, **fmt):
        v = {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": score,
             "speaker": speaker, "target is type": 0}
        v.update(texts(text, **fmt))
        return s.new("DIALOGUE_LINE", "DIALOGUE_LINE", values=v)

    def child(parent, ln):
        parent.refs.setdefault("lines", []).append(Ref(ln.sid, 0, 0, 0))
        return ln

    def cond_money(ln, amount):
        a = s.new("DIALOG_ACTION", "DIALOG_ACTION", values={"compare by": CE_MORE_THAN, "condition name": DC_PLAYERMONEY, "tag": -1,
                                                           "who": 0, "stringvar": ""})
        ln.refs.setdefault("conditions", []).append(Ref(a.sid, amount - 1, 0, 0))

    def cond_below(ln, amount):   # the purse is less than amount
        a = s.new("DIALOG_ACTION", "DIALOG_ACTION", values={"compare by": CE_LESS_THAN, "condition name": DC_PLAYERMONEY, "tag": -1,
                                                           "who": 0, "stringvar": ""})
        ln.refs.setdefault("conditions", []).append(Ref(a.sid, amount, 0, 0))

    def tiers(base):
        """The sum grows with the purse (economy-map 2): the base sum for a small purse, then money.share of each band of money.bands
        (the player's purse reaches the band) when that is more than the base. Returns [(purse from, cats)]."""
        up = [(int(b), int(round(b * float(money["share"])))) for b in sorted(money["bands"])]
        return [(0, int(base))] + [x for x in up if x[1] > base]

    W = rules["world"]
    WCODE = W["codes"]
    acts = {}

    def dcond(ln, cname, cmp, who, val, stringvar=""):   # one DIALOG_ACTION per condition kind; the value is in the reference (v0), as in vanilla
        key = (cname, cmp, who, stringvar)
        if key not in acts:
            acts[key] = s.new("DIALOG_ACTION", "DIALOG_ACTION", values={"compare by": cmp, "condition name": cname, "tag": -1,
                                                                       "who": who, "stringvar": stringvar})
        ln.refs.setdefault("conditions", []).append(Ref(acts[key].sid, val, 0, 0))

    def world_cond(ln, code):   # reserved world condition: the answer is given by the _checkCondition hook in kmm_diplo.lua
        dcond(ln, W["condition"], CE_EQUALS, T_ME, W["base"] + WCODE[code], W["stringvar"])

    def effect(ln, action, value):
        a = s.new("DIALOG_ACTION", "DIALOG_ACTION", values={"action name": action})
        ln.refs.setdefault("effects", []).append(Ref(a.sid, value, 0, 0))

    def needs(ln, token_sid):
        ln.refs.setdefault("target has item", []).append(Ref(token_sid, 0, 0, 0))

    script = kmod.Item(LUA_SCRIPT_TYPE, 0, "KMM Diplo line script", s.mb._sid(), kmod.CHANGE_NEW | (1 << 4),
                       {"file": FilePath(SCRIPT_FILE), "description": "KMM_Diplo: dialogue line -> KMM_Diplo.on_line (scripts/init/kmm_diplo.lua)"})
    s.mb.items[script.sid] = script

    def run(ln, role, **meta):
        ln.refs.setdefault("run lua script", []).append(Ref(script.sid, 0, 0, 0))
        lines_map[ln.sid] = dict(role=role, **meta)
        return ln

    # ---- items: seal, tokens, letters -----------------------------------------------------------------
    tmpl = ctx.find(*rules["template_item"][:2], sid=rules["template_item"][2])

    def item(name, desc):
        return s.new("ITEM", name, template=tmpl.sid, values={"description": desc, "value": 0, "weight kg": F32(0.1), "trade item": False})

    seal = item("Envoy's Seal", "The seal of an envoy of the Nameless. Whoever carries it speaks for the band: lords, envoys and chiefs "
                                "will hear terms of non-aggression, trade, alliance, vassalage or tribute. Put it away to talk as usual.")
    tok = {k: item(f"Envoy's token ({k.replace('_', ' ')})", "A scrap of the talks. It is gone when the talk is over.") for k in TOKENS}
    letters = {k: item(f"Sealed terms: {k}", "Your terms, sealed and left with their envoy. The answer will come by word of mouth.") for k in KINDS}
    s.report["items"] = 1 + len(tok) + len(letters)

    # ---- dialogue tree ----------------------------------------------------------------------------------
    dlg = s.new("DIALOGUE", "KMM Diplomacy", values={"for enemies": True, "locked": False, "monologue": False, "one at a time": False,
                                                   "chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0,
                                                   "score bonus": 100, "target is type": 0, "tag": "KMM_Diplo"})
    needs(dlg, seal.sid)
    greet = run(child(dlg, line(T_ME, TXT["greet"], score=100)), "open")
    # root: at most 4 player lines; offers are in two submenus (the Lua line position does not matter: it looks up by id in D.lines)
    m_treaty = child(greet, line(T_TARGET, TXT["menu_treaty"]))
    m_tribute = child(greet, line(T_TARGET, TXT["menu_tribute"]))
    sub_treaty = child(m_treaty, line(T_ME, TXT["sub_treaty"]))
    sub_tribute = child(m_tribute, line(T_ME, TXT["sub_tribute"]))
    props = {}
    twins = []   # (line with a token, parent, condition code) - twins are created after the tree is built

    def back(sub):   # "Never mind" - no cycles in the tree: the NPC asks whether there is anything else and says goodbye
        nm = child(sub, line(T_TARGET, TXT["nevermind"]))
        more = child(nm, line(T_ME, TXT["anything_else"]))
        b2 = run(child(more, line(T_TARGET, TXT["bye"])), "close")
        child(b2, line(T_ME, TXT["bye_ack"]))

    for k in KINDS:
        parent = sub_treaty if k in COUNTER_KINDS else sub_tribute
        p = run(child(parent, line(T_TARGET, TXT["propose"][k])), "propose", kind=k)
        props[k] = (parent, p)
        acc = run(child(p, line(T_ME, TXT["accept"][k], score=100)), "commit", kind=k, outcome="accept")
        needs(acc, tok["accept"].sid)
        twins.append((acc, p, "dec_accept"))
        if k == "tribute":
            effect(acc, DA_GIVE_MONEY, money["demand_tribute"])
        if k in COUNTER_KINDS:
            for tier, base in (("counter_s", money["counter_small"]), ("counter_l", money["counter_large"])):
                tt = tiers(base)
                for i, (lo, amount) in enumerate(tt):   # one counter line per purse band; each with its own pay line and cats
                    c = child(p, line(T_ME, TXT["counter"], score=100, n=amount))
                    needs(c, tok[tier].sid)
                    if i:
                        cond_money(c, max(lo, amount))
                    if i + 1 < len(tt):
                        cond_below(c, tt[i + 1][0])
                    twins.append((c, p, "dec_" + tier))
                    pay = run(child(c, line(T_TARGET, TXT["pay"], n=amount)), "commit", kind=k, outcome="paid", tier=tier, cats=amount)
                    cond_money(pay, amount)
                    effect(pay, DA_TAKE_MONEY, amount)
                    child(pay, line(T_ME, TXT["paid_ack"]))
                    dec = run(child(c, line(T_TARGET, TXT["decline"])), "commit", kind=k, outcome="declined", tier=tier)
                    child(dec, line(T_ME, TXT["declined_ack"]))
                    s.report["purse_tiers"] += 1
        ref = run(child(p, line(T_ME, TXT["refuse"][k], score=100)), "commit", kind=k, outcome="refuse")
        needs(ref, tok["refuse"].sid)
        twins.append((ref, p, "dec_refuse"))
        cons = child(p, line(T_ME, TXT["consider"], score=0))   # fallback answer without a token/condition: the dialogue bridge did not fire
        run(cons, "deferred", kind=k)   # S4: if it sounded on an answer by condition - Lua returns to the tokens
    pts = []
    tt = tiers(money["liege_tribute"])
    for i, (lo, amount) in enumerate(tt):   # the liege's due grows with the purse as the counters do (the path is closed below)
        pt = run(child(sub_tribute, line(T_TARGET, TXT["pay_tribute"], n=amount)), "commit", kind="liege_tribute", outcome="paid", cats=amount)
        needs(pt, tok["liege_due"].sid)
        twins.append((pt, sub_tribute, "liege_due"))
        cond_money(pt, max(lo, amount))
        if i + 1 < len(tt):
            cond_below(pt, tt[i + 1][0])
        effect(pt, DA_TAKE_MONEY, amount)
        child(pt, line(T_ME, TXT["pay_tribute_ack"]))
        pts.append(pt)
    col = child(sub_tribute, line(T_TARGET, TXT["collect"]))
    needs(col, tok["vassal_due"].sid)
    twins.append((col, sub_tribute, "vassal_due"))
    cack = run(child(col, line(T_ME, TXT["collect_ack"])), "commit", kind="vassal_tribute", outcome="collected", cats=money["vassal_tribute"])
    effect(cack, DA_GIVE_MONEY, money["vassal_tribute"])
    back(sub_treaty)
    back(sub_tribute)
    ren = run(child(greet, line(T_TARGET, TXT["renounce"])), "commit", kind="renounce", outcome="renounce")
    needs(ren, tok["has_pact"].sid)
    twins.append((ren, greet, "has_pact"))
    child(ren, line(T_ME, TXT["renounce_ack"]))
    bye = run(child(greet, line(T_TARGET, TXT["bye"])), "close")
    child(bye, line(T_ME, TXT["bye_ack"]))
    s.report["root_player_lines"] = len(greet.refs["lines"])

    # ---- S4: twins of answers without a token (world condition instead of "target has item"); the subtree is copied, not shared -----------
    def clone(ln):
        t = s.new("DIALOGUE_LINE", "DIALOGUE_LINE", values=dict(ln.values))
        for cat, rs in ln.refs.items():
            if cat == "lines":
                t.refs["lines"] = [Ref(clone(s.mb.items[r.target]).sid, r.v0, r.v1, r.v2) for r in rs]
            else:
                t.refs[cat] = [Ref(r.target, r.v0, r.v1, r.v2) for r in rs]
        if ln.sid in lines_map:
            lines_map[t.sid] = dict(lines_map[ln.sid])
        return t

    twin_of = {}
    for orig, parent, code in twins:
        t = clone(orig)
        twin_of[orig.sid] = t.sid
        t.refs.pop("target has item", None)
        world_cond(t, code)
        lst = parent.refs["lines"]
        lst.insert(next(i for i, r in enumerate(lst) if r.target == orig.sid) + 1, Ref(t.sid, 0, 0, 0))
        lines_map.setdefault(t.sid, {"role": "reply"})["twin"] = True
        s.report["twin_lines"] += 1
    def unlink(parent, ln):   # wave 3: the path is closed, the record stays (sid)
        gone = {ln.sid, twin_of.get(ln.sid)}
        parent.refs["lines"] = [r for r in parent.refs["lines"] if r.target not in gone]
        s.report["closed_lines"] += 1

    for k in ("fealty", "submission"):
        unlink(*props[k])
    for pt in pts:
        unlink(sub_tribute, pt)
    unlink(sub_tribute, col)
    unlink(greet, ren)
    s.report["root_player_lines_visible"] = len([r for r in greet.refs["lines"] if not lines_map.get(r.target, {}).get("twin")])

    # ---- S4: world lines of traders/barmen/guards (monologues on EV_I_SEE_NEUTRAL_SQUAD) + rival threats ------------------
    def world_dialogue(role, code, score, txts, monologue=True, enemies=False, chance=100):
        dl = s.new("DIALOGUE", f"KMM World: {role} {code or 'base'}", values={
            "for enemies": enemies, "locked": False, "monologue": monologue, "one at a time": True,
            "chance permanent": F32(100.0), "chance temporary": F32(float(chance)), "repetition limit": W["repetition_limit"],
            "score bonus": score, "target is type": 0, "tag": "KMM_World"})
        dcond(dl, DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1)
        dcond(dl, DC_TARGET_IN_TALKING_RANGE, CE_EQUALS, T_TARGET, 1)
        if not enemies:
            dcond(dl, DC_IS_ENEMY, CE_EQUALS, T_TARGET, 0)
        if role == "trade":
            dcond(dl, DC_IN_MY_BUILDING, CE_EQUALS, T_TARGET, 1)   # like vanilla "shop welcome customer": the player is at the counter
        if code == "bounty":
            dcond(dl, DC_BOUNTY_AMOUNT_ACTUAL, CE_MORE_THAN, T_TARGET, W["bounty_cats"][role])
        elif code:
            world_cond(dl, code)
        child(dl, line(T_ME, txts))
        return dl

    world_dlg = collections.defaultdict(list)
    for role in ("trade", "guard"):
        for code, (score, txts) in TXT_WORLD[role].items():
            wd = world_dialogue(role, code, score, txts, chance=W["chance"][role])
            if code not in DEAD_WORLD_CODES:   # wave 3: nobody sets the codes from Stock/conductor/Nemesis any more - they do not go into packages
                world_dlg[role].append(wd)
    pk_ok, pk_bad = [], []
    for role, pks in W["packages"].items():
        for psid, pname in pks.items():
            it = ctx.M.get(psid)
            if it is None or it.type_name != "DIALOGUE_PACKAGE" or it.name != pname:
                pk_bad.append((role, psid, pname))
                continue
            s.add_refs(psid, "dialogs", [Ref(d.sid, W["event"], 0, 0) for d in world_dlg[role]])
            pk_ok.append(psid)
    s.report["world_dialogues"] = sum(len(v) for v in world_dlg.values())
    s.report["world_packages"] = len(pk_ok)
    s.report["world_packages_missing"] = len(pk_bad)
    ctx.diplo_world_missing = pk_bad
    rival = s.new("DIALOGUE", "KMM World: rival threat", values={
        "for enemies": True, "locked": False, "monologue": True, "one at a time": True, "chance permanent": F32(100.0),
        "chance temporary": F32(100.0), "repetition limit": W["repetition_limit"], "score bonus": 50, "target is type": 0, "tag": "KMM_World"})
    dcond(rival, DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1)
    for code, (score, txts) in TXT_WORLD["rival"].items():
        ln = child(rival, line(T_ME, txts, score=score))
        if code == "bounty":
            dcond(ln, DC_BOUNTY_AMOUNT_ACTUAL, CE_MORE_THAN, T_TARGET, W["bounty_cats"]["rival"])
        elif code:
            world_cond(ln, code)
    s.report["dialogue_lines"] = sum(1 for it in s.mb.items.values() if it.type_name == "DIALOGUE_LINE")

    # ---- envoys: whom to attach a conversation to ---------------------------------------------------------------
    F = cond["factions"]
    excl = set(E["exclude_factions"])
    eligible = {fid for fid, f in F.items() if fid != pf and not f.get("player") and f["name"] not in excl and fid in M
                and (f.get("towns") or f.get("relic") or (f.get("strength") or 0) >= E["min_strength"])}
    squad_fac = collections.defaultdict(list)   # character -> [(faction, role in squad)]
    for q in ctx.all("SQUAD_TEMPLATE"):
        fr = q.refs.get("faction") or []
        f = fr[0].target if fr else None
        if not f:
            continue
        for cat in ("leader", "squad", "squad2", "squad3"):
            for r in q.refs.get(cat, []):
                squad_fac[r.target].append((f, cat))

    def faction_of(ch):
        fr = ch.refs.get("faction") or []
        if fr and fr[0].target in eligible:
            return fr[0].target
        lead = sorted({f for f, c in squad_fac.get(ch.sid, []) if c == "leader" and f in eligible})
        if lead:
            return lead[0]
        mem = sorted({f for f, c in squad_fac.get(ch.sid, []) if f in eligible})
        return mem[0] if mem else None

    leaders = {p["leader_sid"] for p in cond.get("towns", [])}
    excl_name = re.compile(E["exclude_name_regex"], re.I)
    ACT_TRADE = 1   # DialogActionEnum.DA_TRADE

    def pkg_dialogs(psid, seen):   # dialogues of a package with inheritsFrom
        if psid in seen or psid not in M:
            return []
        seen.add(psid)
        out = []
        for cat, rs in M[psid].refs.items():
            if cat == "dialogs":
                out += [(r.target, r.v0) for r in rs]
            elif cat == "inheritsFrom":
                for r in rs:
                    out += pkg_dialogs(r.target, seen)
        return out

    def has_trade(dsid, seen):   # the line tree has a DA_TRADE effect
        if dsid in seen or dsid not in M:
            return False
        seen.add(dsid)
        for r in M[dsid].refs.get("effects", []):
            a = M.get(r.target)
            if a is not None and a.values.get("action name") == ACT_TRADE:
                return True
        return any(has_trade(r.target, seen) for r in M[dsid].refs.get("lines", []))

    def trader_why(ch):
        """Why a character is a trader/generic (its own conversation must not be overridden); None - it can be."""
        if excl_name.search(ch.name):
            return "name"
        if E.get("exclude_trade_dialog"):
            ds = [d for r in ch.refs.get("dialogue package", []) for d, v0 in pkg_dialogs(r.target, set()) if v0 == 1]
            ds += [r.target for r in ch.refs.get("dialogue", []) if r.target in M and M[r.target].name != "KMM Diplomacy"]
            if any(has_trade(d, set()) for d in ds):
                return "trade dialogue"
        return None
    excluded = []
    name_re = re.compile(E["name_regex"], re.I)
    cands = collections.defaultdict(list)   # faction -> [(priority, sid)]
    for ch in ctx.all("CHARACTER"):
        v = ch.values
        if v.get("dumb") or v.get("slave"):
            continue
        fid = faction_of(ch) or ""   # "" = the faction is set by the placement in the world (levels), Lua learns it through getFaction()
        uniq = bool(v.get("unique"))
        cls = v.get("NPC class")
        is_leader_squad = any(f == fid and c == "leader" for f, c in squad_fac.get(ch.sid, []))
        if ch.sid in leaders:
            pr = 0
        elif name_re.search(ch.name):
            pr = 1
        elif uniq and cls == E["diplomat_class"]:
            pr = 2
        elif uniq and is_leader_squad and cls in E["boss_classes"]:
            pr = 3
        elif not uniq and cls == E["diplomat_class"]:
            pr = 4
        else:
            continue
        if not fid and pr > 2:   # without a faction in data - only leaders, envoys by name and unique OT_DIPLOMAT
            continue
        why = trader_why(ch)
        if why:   # traders/generics are never envoys: the faction stays without them (the report lists them)
            excluded.append((ch.sid, ch.name, fid, pr, why))
            continue
        cands[fid].append((pr, ch.sid))
    envoys = {}
    extra_dlg = collections.defaultdict(list)   # character -> extra conversations (envoy + "What is the word?"), written by one add_refs
    for fid, lst in sorted(cands.items()):
        lst.sort()
        n_nonuniq = 0
        picked = []
        for pr, sid in lst:
            if len(picked) >= (E["max_per_faction"] if fid else E["max_unknown_faction"]):
                break
            if pr == 4:
                if n_nonuniq >= E["max_nonunique_per_faction"]:
                    continue
                n_nonuniq += 1
            picked.append((pr, sid))
        for pr, sid in picked:
            extra_dlg[sid].append(Ref(dlg.sid, 0, 0, 0))
            envoys[sid] = fid
            s.report[f"envoys_p{pr}"] += 1
    lore_build(ctx, s, M, T_ME, T_TARGET, line, child, trader_why, extra_dlg)
    astartes_build(ctx, s, M, T_ME, T_TARGET, line, child, extra_dlg, rules.get("astartes_orders"))
    for sid, rs in extra_dlg.items():
        s.add_refs(sid, "dialogue", rs)
    s.report["envoys"] = len(envoys)
    s.report["envoys_excluded_traders"] = len(excluded)
    ctx.diplo_excluded = excluded   # for the offline check (tools/streams/_diplo_check.py)
    s.report["envoy_factions"] = len(set(envoys.values()) - {""})
    s.report["envoys_faction_at_runtime"] = sum(1 for f in envoys.values() if not f)

    # ---- X3: duel challenge (addConversation at runtime to leaders of rival squads; at the end: ids of earlier records do not shift)
    duel = s.new("DIALOGUE", "KMM Duel: challenge", values={
        "for enemies": False, "locked": False, "monologue": False, "one at a time": False, "chance permanent": F32(100.0),
        "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0, "target is type": 0, "tag": "KMM_Duel"})
    # score bonus 0 (review batch6 H3): the challenge does not override vanilla hiring/trade conversations, it is chosen on a par with them
    dcond(duel, DC_IS_ENEMY, CE_EQUALS, T_TARGET, 0)
    world_cond(duel, "duel_open")
    dg = child(duel, line(T_ME, TXT_DUEL["greet"], score=100))
    ask = run(child(dg, line(T_TARGET, TXT_DUEL["challenge"])), "duel_ask")
    acc = run(child(ask, line(T_ME, TXT_DUEL["accept"], score=100)), "duel_start")
    world_cond(acc, "duel_accept")
    effect(acc, DA_FLAG_TEMP_ENEMY, 0)
    effect(acc, DA_ATTACK_CHASE_FOREVER, 0)
    rf = run(child(ask, line(T_ME, TXT_DUEL["refuse"], score=100)), "duel_refused")
    world_cond(rf, "duel_refuse")
    run(child(ask, line(T_ME, TXT_DUEL["busy"], score=0)), "duel_refused")   # fallback: the hook answered none of the conditions
    nv = child(dg, line(T_TARGET, TXT_DUEL["never"]))
    child(nv, line(T_ME, TXT_DUEL["never_ack"]))
    s.report["duel_dialogue"] = 1
    voices_build(ctx, s, M, T_ME, T_TARGET, line, child, trader_why)   # last records of the stream: ids of earlier ones stay
    # ---- wave 3: the outcome of a conversation changes relations by a vanilla line effect (written at the end of the stream: earlier sids stay in place)
    lines_map = {sid: m for sid, m in lines_map.items() if m.get("kind") not in CLOSED_KINDS}
    RE = rules["rel_effects"]
    rel_act = s.new("DIALOG_ACTION", "DIALOG_ACTION", values={"action name": DA_AFFECT_RELATIONS})
    for sid, m in sorted(lines_map.items()):
        v = (RE.get(m.get("kind")) or {}).get(m.get("outcome")) if m.get("role") == "commit" else None
        if v:
            s.mb.items[sid].refs.setdefault("effects", []).append(Ref(rel_act.sid, v, 0, 0))
            s.report["rel_effect_lines"] += 1
    # ---- data for Lua -----------------------------------------------------------------------------------
    fx = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
    prospectors = sorted((fx.get("rivals") or {}).get("prospectors") or {})   # X3: prospector squad templates (as rivals.json of the fix stream)
    data = {
        "version": 1,
        "dialogue": dlg.sid,
        "script": script.sid,
        "items": {"seal": seal.sid, **{k: t.sid for k, t in tok.items()}},
        "letters": {k: t.sid for k, t in letters.items()},
        "counter_kinds": {k: True for k in sorted(COUNTER_KINDS)},
        "money": {k: v for k, v in money.items() if not k.startswith("_")},
        "lines": lines_map,
        "envoys": envoys,
        "params": {k: v for k, v in rules["lua"].items() if not k.startswith("_")},
        "world": {"cond": W["condition"], "base": W["base"], "codes": dict(WCODE), "rival_dialogue": rival.sid,
                  "rival_events": list(W["rival_events"]), "duel_dialogue": duel.sid, "duel_events": list(W["duel_events"])},
        "duel": {"rival_factions": list(rules["duel"]["rival_factions"]), "prospectors": prospectors},
        "player_faction": pf,
        "factions": {fid: {"name": f["name"], "strength": f.get("strength") or 0, "near": [list(x) for x in f.get("near") or []]}
                     for fid, f in sorted(F.items()) if fid != pf},
        "town_owner": {tsid: fid for fid, f in sorted(F.items()) for tsid in (f.get("towns") or [])},
    }
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "kmm_diplo_data.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("-- generated by tools/streams/diplo.py — do not edit (rules/streams/diplo.json)\nreturn " + lua_lit(data) + "\n")
