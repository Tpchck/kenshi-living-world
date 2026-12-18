"""Dialogue effect of the paying lines (docs/ideas/economy-map.md 3, docs/modules/meitou/diplomacy.md): a paying line carries one
DIALOG_ACTION with a mod effect code of KMM_Meitou, next to its DA_TAKE_MONEY. The reference value is the cats; the taker is the
speaker's faction (the engine side credits it). Codes: 1200 a faction was paid (kinds "faction", "debt"), 1201 a pact was paid (kind "pact")."""
CODE_PAY, CODE_PACT = 1200, 1201
CODE_OF = {"faction": CODE_PAY, "debt": CODE_PAY, "pact": CODE_PACT}


def item(s, sid, kind, key, cats):
    """Register the effect record under the fixed sid and return the sid; the line adds Ref(sid, cats, 0, 0) to its "effects"."""
    s.new("DIALOG_ACTION", "DIALOG_ACTION", sid=sid, values={"action name": CODE_OF[kind]})
    return sid
