"""Number of a group name in English text ("United Cities" are, "Holy Nation" is). One owner for the generator of the conductor
world (the "plural" flag per faction) and for the stream texts (synergy._plural). Lua reads the flag (KC.plural)."""

# the name says otherwise than its last word does
OVERRIDE = {
    "Fogmen": True,
    "Fishmen": True,
    "Kral's Chosen": True,
    "Band of Bones": False,
}


def is_plural(name):
    if name in OVERRIDE:
        return OVERRIDE[name]
    words = (name or "").split()
    last = words[-1] if words else ""
    return last.endswith("s") and not last.endswith(("ss", "us", "is"))
