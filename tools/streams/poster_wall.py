"""Poster wall (docs/decisions/0013 stage 7, playtest word 28.11): a world littered with many old and new WANTED posters.

Posters are decoration: an ITEM with value 0 and a free text, like vanilla. No field links them to a character or a bounty, so
they change nothing in recognition, hunting or rewards. They only make the shelves of the poster vendor lists, the poster boards
and the bars read like a world with a long list of wanted people, most of them small.

Two kinds, both frozen in rules/synergy_poster_wall.json (index -> name, text, lists, class, character):
  real   a unique CHARACTER with a bounty amount and bounty factions that has no poster yet: the real name, race, payers, home
         ("last seen") and amount, in the vanilla format (synergy._poster_text).
  anon   a generic notice of an unnamed person: a crime of CrimeEnum (stealing, murder, smuggling, slave freeing ...), a tier
         of reward (under 4000 / 4000-25000 / over 25000, most small, a few legends) and a faction that pays. No place and no
         person is named, so nothing is invented about the world; the text carries no date.
Generation (tools/gen_poster_wall.py) is offline and append only: a record that is in the file keeps its index, its sid
(`sid_base` + index in KMM_Fix.mod, fixed range) and its text for good, whatever the data does later. The stream only emits what
the file holds. Shelf share: the poster count in a shop is set by the squad's list weight and the list's `items count`, not by how
many entries a list holds, so the new entries get a weight that makes them about `share` times the weight the list already has.
"""
import collections
import json
import os
import random

from paths import ROOT as KMM_ROOT
from kmod import DELETED_REF, Ref

WALL = os.path.join(KMM_ROOT, "rules", "synergy_poster_wall.json")

PAYERS = ("United Cities", "Traders Guild", "The Holy Nation", "Shek Kingdom")
PAYER_W = (34, 10, 30, 26)
RACES = ("Greenlander", "Scorchlander", "Shek")
RACE_W = (45, 30, 25)
TIER_SMALL, TIER_MID = 4000, 25000

# crime key: (nouns, payers allowed, tier weights small/mid/legend, sentences, violent)
CRIMES = {
    "stealing": (("Thief", "Pickpocket", "Cutpurse", "Burglar"), PAYERS, (84, 15, 1),
                 ("Wanted for theft from stalls, storerooms and travellers.", "Stole from honest traders and fled.",
                  "Has been emptying shops and strongboxes."), False),
    "lockpicking": (("Lockpicker", "Lock Breaker", "Housebreaker"), PAYERS, (90, 10, 0),
                    ("Wanted for breaking into locked storerooms.", "Opens locks that are not theirs.",
                     "Broke into a locked building and left it bare."), False),
    "murder": (("Murderer", "Killer", "Cutthroat"), PAYERS, (35, 50, 15),
               ("Wanted for murder.", "Killed a citizen and ran.", "Wanted for the killing of a free person."), True),
    "assault": (("Brawler", "Bully", "Mugger"), PAYERS, (86, 13, 1),
                ("Wanted for assault on citizens.", "Beat a citizen senseless and left the town.",
                 "Attacks travellers on the road."), True),
    "assault_vip": (("Assassin", "Ambusher"), PAYERS, (25, 55, 20),
                    ("Wanted for an attack on an officer of the law.", "Struck down a person of rank.",
                     "Wanted for a violent attack on an official."), True),
    "slave_freeing": (("Slave Freer", "Chain Breaker"), ("United Cities", "Traders Guild", "The Holy Nation"), (45, 45, 10),
                      ("Wanted for freeing slaves from their owners.", "Cut the chains of slaves that were not theirs.",
                       "Wanted for stealing slaves out of the cages."), False),
    "smuggling": (("Smuggler", "Contraband Runner"), PAYERS, (45, 45, 10),
                  ("Wanted for smuggling contraband.", "Caught carrying forbidden goods and escaped.",
                   "Runs banned goods through the gates."), False),
    "terrorism": (("Town Terrorizer", "Menace"), PAYERS, (20, 55, 25),
                  ("Wanted for terrorising a settlement.", "Spread terror among the citizens.",
                   "Wanted for attacks on a town and its people."), True),
    "looting": (("Looter", "Corpse Looter", "Grave Robber"), PAYERS, (90, 10, 0),
                ("Wanted for looting the fallen.", "Strips the dead and the unconscious of everything.",
                 "Wanted for looting."), False),
    "trespassing": (("Trespasser", "Intruder"), PAYERS, (96, 4, 0),
                    ("Wanted for trespass in a restricted building.", "Entered where citizens may not.",
                     "Walks into places that are closed to outsiders."), False),
    "escape_prison": (("Escaped Prisoner", "Jailbreaker", "Runaway Convict"), PAYERS, (74, 24, 2),
                      ("Escaped from custody before the sentence was served.", "Broke out of a cell and fled.",
                       "Wanted for escape from prison."), False),
    "fencing": (("Fence", "Stolen Goods Dealer"), PAYERS, (90, 10, 0),
                ("Wanted for fencing stolen goods.", "Sells what others stole.", "Buys and sells stolen goods."), False),
    "farm_eating": (("Field Thief", "Crop Thief"), PAYERS, (100, 0, 0),
                    ("Wanted for eating from the fields of others.", "Helps themselves to crops that are not theirs.",
                     "Wanted for stealing from the farms."), False),
    "kidnapping": (("Kidnapper", "Abductor"), PAYERS, (25, 58, 17),
                   ("Wanted for kidnapping.", "Carried off a free person.", "Wanted for taking people by force."), True),
    "uniform_theft": (("Impostor", "Uniform Thief"), PAYERS, (84, 15, 1),
                      ("Wanted for wearing a stolen uniform.", "Passes as one of the guards in stolen clothes.",
                       "Wanted for uniform theft."), False),
    "enslaving": (("Slave Taker", "Man Stealer"), ("United Cities", "Traders Guild"), (25, 55, 20),
                  ("Wanted for enslaving free people.", "Sells free people into slavery.",
                   "Wanted for taking free people as slaves."), True),
}
CRIME_ORDER = sorted(CRIMES)
CRIME_W = {"stealing": 14, "lockpicking": 6, "murder": 10, "assault": 10, "assault_vip": 4, "slave_freeing": 6, "smuggling": 8,
           "terrorism": 3, "looting": 8, "trespassing": 6, "escape_prison": 7, "fencing": 4, "farm_eating": 4, "kidnapping": 4,
           "uniform_theft": 4, "enslaving": 4}

FEATURES = (
    ("Limping", "Walks with a limp."), ("One-Eyed", "Blind in one eye."), ("Scarred", "Carries a long scar across the face."),
    ("Hooded", "Keeps a hood up at all times."), ("Toothless", "Has lost most of their teeth."),
    ("Tattooed", "Marked with tattoos on the arms."), ("Masked", "Hides the face behind a cloth."),
    ("Stout", "Short and heavy."), ("Lanky", "Very tall and thin."), ("Bald", "Bald, with a sunburnt scalp."),
    ("Grey-Bearded", "Wears a long grey beard."), ("Missing-Fingered", "Missing two fingers on one hand."),
    ("Crooked-Nosed", "Nose broken more than once."), ("Cross-Eyed", "Hard to look in the eye."),
    ("Gap-Toothed", "Has a wide gap in the front teeth."), ("Broad", "Wide in the shoulders."),
    ("Hunched", "Walks bent over."), ("Wiry", "Thin, quick and strong."), ("Sunburnt", "Skin peeling from the sun."),
    ("Pale", "Unusually pale for the wastes."), ("Bandaged", "Wrapped in dirty bandages."),
    ("Freckled", "Covered in freckles."), ("Loud", "Talks too loudly and too much."),
    ("Quiet", "Speaks rarely and watches everything."), ("Young", "Barely grown."), ("Old", "Past the age of fighting, they say."),
    ("Barefoot", "Goes without boots."), ("Cloaked", "Wears a patched cloak."), ("Dirty", "Never washed, easy to smell."),
    ("Long-Haired", "Hair down to the waist."), ("Red-Eyed", "Eyes always red."), ("Shaven", "Head and face shaven clean."),
    ("Twitchy", "Cannot keep still."), ("Heavy", "Carries a lot of weight."), ("Silver-Tongued", "Talks smoothly, trust none of it."),
)
WANT = ("Wanted dead or alive by {p}.", "Wanted dead or alive by {p}.", "Wanted by {p}.", "Any sighting is to be reported to {p}.")
DANGER = (None, "Considered dangerous.", "Extremely dangerous. Do not approach alone.")
REAL_CAP = 1_000_000


def load():
    """The frozen wall: {"posters": [...]} or an empty one."""
    try:
        d = json.load(open(WALL, encoding="utf-8"))
    except (OSError, ValueError):
        return {"posters": []}
    return d


def chars():
    """Character sids that have a real poster on the wall (the boss posters skip them)."""
    return {p["char"] for p in load()["posters"] if p.get("char")}


def names():
    return [p["name"] for p in load()["posters"]]


def _amount(rng, tier):
    if tier == 0:
        return rng.choice([a for a in range(300, 4000, 100)] + [a for a in range(300, 2000, 100)])   # smaller sums are commoner
    if tier == 1:
        return rng.choice(range(4000, 25001, 500))
    return rng.choice(range(26000, 100001, 1000))


def make_anon(rng, used):
    """One anonymous notice; `used` holds the names taken so far (a name is never repeated)."""
    for _ in range(1000):
        crime = rng.choices(CRIME_ORDER, weights=[CRIME_W[k] for k in CRIME_ORDER])[0]
        nouns, payers, tw, sentences, violent = CRIMES[crime]
        adj, feat = rng.choice(FEATURES)
        noun = rng.choice(nouns)
        name = f"WANTED: {adj} {noun}"
        if name in used:
            continue
        tier = rng.choices((0, 1, 2), weights=tw)[0]
        pw = [PAYER_W[PAYERS.index(p)] for p in payers]
        payer = rng.choices(payers, weights=pw)[0]
        race = rng.choices(RACES, weights=RACE_W)[0]
        sex = rng.choice(("Male", "Female"))
        amount = _amount(rng, tier)
        danger = (DANGER[2] if violent else DANGER[1]) if tier == 2 else DANGER[1] if tier == 1 and violent else None
        parts = [rng.choice(sentences), feat]
        if danger:
            parts.append(danger)
        parts.append(rng.choice(WANT).format(p=payer))
        text = f"Race: {race}\nGender: {sex}\n\n" + " ".join(parts) + "\n\n\nREWARD: c.{:,}".format(amount)
        used.add(name)
        return {"name": name, "text": text, "payer": payer, "cls": ("small", "mid", "legend")[tier], "char": None}
    raise RuntimeError("poster wall: no free name")


def generate(ctx, po, wr, synergy):
    """Offline, append only: extend the frozen wall to wr['generate']['total'] posters; returns the wall dict."""
    g = wr["generate"]
    wall = load()
    posters = wall["posters"]
    used = {p["name"] for p in posters}
    done = {p["char"] for p in posters if p.get("char")}
    total = int(g["total"])
    if len(posters) > total:
        raise RuntimeError("poster wall: the file already holds more than the target")
    M = dict(ctx.M)
    have, texts = [], []
    for it in ctx.all("ITEM"):
        n = (it.name or "").strip()
        if n.upper().startswith("WANTED"):
            have.append(set(synergy.re.sub(r"[^a-z0-9 ]", " ", n.split(":", 1)[-1].lower().replace("-", " ")).split()))
            texts.append(str(it.values.get("description") or "").lower())
    reg_chars = {k.split(":", 1)[1] for k in json.load(open(synergy.REG, encoding="utf-8")).get("sids", {}) if k.startswith("poster:")}
    homes = synergy._homes(ctx)
    lead = collections.defaultdict(list)
    for it in ctx.all("SQUAD_TEMPLATE"):
        for r in synergy._live(it.refs.get("leader", [])):
            lead[r.target].append(it.sid)
    skip_rx = synergy.re.compile(po.get("skip_name_rx", "^$") + "|" + wr["generate"]["skip_name_rx"], synergy.re.I)
    real = []
    for c in sorted(ctx.all("CHARACTER"), key=lambda x: synergy._numkey(x.sid)):
        amount = int(c.values.get("bounty amount") or 0)
        if not (0 < amount <= REAL_CAP) or not c.values.get("unique") or c.sid in reg_chars or c.sid in done:
            continue
        if not ctx.in_game(c.sid):
            continue
        name = synergy._clean(c.name or "").replace('"', "").strip()
        payers = [M[r.target] for r in synergy._live(c.refs.get("bounty factions", []))
                  if r.target in M and M[r.target].type_name == "FACTION" and synergy._plain(M[r.target].name or "")]
        if not payers or not synergy._plain(name) or name[:1].islower() or skip_rx.search(name) or "WANTED: " + name in used:
            continue
        w = set(synergy.re.sub(r"[^a-z0-9 ]", " ", name.lower().replace("-", " ")).split())
        if any(w <= h for h in have):
            continue
        sq = [q for q in lead.get(c.sid, ()) if q in M]
        fname = ""
        for q in sq:
            fr = synergy._live(M[q].refs.get("faction", []))
            if fr and fr[0].target in M:
                fname = (M[fr[0].target].name or "").strip()
                break
        where = sorted({h for q in lead.get(c.sid, ()) for h in homes.get(q, ())})
        text = synergy._poster_text(M, po, c, payers, fname, where, amount, None if fname else "")
        lists = sorted({po["lists"].get(p.name.strip(), po["lists"]["*"]) for p in payers})
        real.append({"name": "WANTED: " + name, "text": text, "lists": lists, "cls": "real", "char": c.sid})
        used.add("WANTED: " + name)
    if not done:   # first run only: the real ones; later runs add anonymous notices alone
        posters.extend(dict(p, i=len(posters)) for p in real[: max(0, total - len(posters))])
    rng = random.Random(int(g["seed"]) + len(posters))
    while len(posters) < total:
        a = make_anon(rng, used)
        pl = po["lists"][a["payer"]]
        lists = [pl] + ([po["lists"]["*"]] if len(posters) % int(wr["misc_every"]) == 0 and pl != po["lists"]["*"] else [])
        posters.append({"i": len(posters), "name": a["name"], "text": a["text"], "lists": lists, "cls": a["cls"], "char": None})
    wall["_doc"] = ("Poster wall (tools/streams/poster_wall.py): index -> frozen poster. Append only; the sid of index i is "
                    "sid_base + i in KMM_Fix.mod. Do not edit by hand; tools/gen_poster_wall.py extends it.")
    return wall


def apply(ctx, s, po, wr):
    """Emit the frozen posters as ITEM records (fixed sids), add them to their vendor lists with a shelf weight and to the boards."""
    wall = load()["posters"]
    if not wall:
        s.report["syn_wall_empty"] = 1
        return
    base, span = int(wr["sid_base"]), int(wr["sid_span"])
    if len(wall) > span:
        raise RuntimeError(f"poster wall: {len(wall)} posters do not fit the sid range of {span}")
    tmpl = next((i for i in ctx.all("ITEM") if i.name == po["template"]), None)
    lists = {}
    for v in ctx.all("VENDOR_LIST"):
        if v.name in po["lists"].values():
            lists.setdefault(v.name, v)
    if tmpl is None:
        s.report["syn_wall_template_missing"] = 1
        return
    M = ctx.M
    boards = []
    for b in ctx.all("BUILDING"):
        n = sum(1 for r in b.refs.get("limit inventory", []) if r.target in M and (M[r.target].name or "").upper().startswith("WANTED"))
        if n >= int(po["board_min_posters"]):
            boards.append(b.sid)
    cw = wr["class_weight"]
    by_list = collections.defaultdict(list)
    sids = []
    for p in wall:
        sid = f"{base + int(p['i'])}-{s.mb.filename}"
        if sid in M:
            raise RuntimeError(f"poster wall: sid {sid} is taken")
        s.new("ITEM", p["name"], template=tmpl.sid, values={"description": p["text"], "value": 0}, sid=sid)
        sids.append(sid)
        placed = False
        for ln in p["lists"]:
            if ln in lists:
                by_list[ln].append((sid, int(cw[p["cls"]])))
                placed = True
        if not placed:
            by_list[po["lists"]["*"]].append((sid, int(cw[p["cls"]])))
        s.report["syn_wall_" + p["cls"]] += 1
    s.report["syn_wall"] = len(sids)
    for ln, rows in sorted(by_list.items()):
        v = lists.get(ln)
        if v is None:
            continue
        have = sum(r.v0 for r in v.refs.get("items", []) if (r.v0, r.v1, r.v2) != DELETED_REF)
        want = float(wr["share"]) * max(have, 100)
        scale = want / max(sum(w for _, w in rows), 1)
        refs = [Ref(sid, max(1, min(100, int(round(w * scale)))), 0, 0) for sid, w in rows]
        s.add_refs(v.sid, "items", refs)
        s.report["syn_wall_weight_" + ln.replace(" ", "_").replace(":", "")] = sum(r.v0 for r in refs)
    for b in boards:
        s.add_refs(b, "limit inventory", [Ref(x, 0, 0, 0) for x in sids])
    s.report["syn_wall_lists"] = len(by_list)
    s.report["syn_wall_boards"] = len(boards)
