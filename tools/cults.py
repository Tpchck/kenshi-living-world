"""Cult mods: overlaps of popular Workshop collections. Output: a summary on stdout + data\cults.json."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import json, sys, time, urllib.request, urllib.parse, collections, os

API = "https://api.steampowered.com/ISteamRemoteStorage/"
OUR = "2839009285"
CANDS = sys.argv[1:] or ["2822248814", "2983145281", "3211907381", "3276600292", "2850143028", "3658803602", "2967435666"]


def post(method, data):
    body = urllib.parse.urlencode(data).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(API + method, body), timeout=60))["response"]


def details(ids):
    out = {}
    for i in range(0, len(ids), 100):
        chunk = ids[i:i + 100]
        d = {"itemcount": len(chunk)}
        d.update({f"publishedfileids[{k}]": v for k, v in enumerate(chunk)})
        for it in post("GetPublishedFileDetails/v1/", d).get("publishedfiledetails", []):
            out[it["publishedfileid"]] = it
    return out


def children(cid):
    r = post("GetCollectionDetails/v1/", {"collectioncount": 1, "publishedfileids[0]": cid})
    c = r["collectiondetails"][0]
    return [x["publishedfileid"] for x in c.get("children", [])]


if __name__ != "__main__":
    raise ImportError  # only details() is reused via exec below
meta = details(CANDS + [OUR])
print("== collections")
cols = {}
for c in CANDS + [OUR]:
    m = meta.get(c, {})
    try:
        kids = children(c)
    except Exception:
        kids = []
    cols[c] = set(kids)
    print(f"{c} | {m.get('title','?')[:50]} | subs {m.get('subscriptions','?')} | fav {m.get('favorited','?')} | upd {time.strftime('%Y-%m-%d', time.gmtime(m.get('time_updated',0)))} | mods {len(kids)}")
json.dump({k: sorted(v) for k, v in cols.items()}, open((KMM_ROOT + r"\data\collections.json"), "w"), indent=0)
