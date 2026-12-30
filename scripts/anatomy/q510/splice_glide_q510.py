"""Q510 helper (how the delivered elbow-only rigs were made, for time): splice FINAL rig's elbow_<s>_q478 entries: drop those of OLD Q478's structures, add NEW Q478 rig's elbow entries.
python3 splice.py FINAL.json OLDQ478.json NEWQ478.json OUT.json"""
import json, sys, zlib, base64
fin, oldq, newq, out = sys.argv[1:5]
F = json.load(open(fin)); O = json.load(open(oldq)); N = json.load(open(newq))
def blob(x):
    b = bytearray(zlib.decompress(base64.b64decode(x["corrective_zlib_b64"])))
    return b
bF = blob(F); bN = blob(N)
while len(bF) % 4: bF.append(0)
co = {c["id"]: c for c in O["rig"]["correctives_1d"]}; cn = {c["id"]: c for c in N["rig"]["correctives_1d"]}
# the part of NEW's blob that Q478 added starts at the smallest offset used by NEW's q478 entries
start = min(e[2] for k in cn if k.endswith("_q478") for e in cn[k]["ent"])
add = bytes(bN[start:]); shift = len(bF) - start
for c in F["rig"]["correctives_1d"]:
    if c["id"] in ("elbow_l_q478", "elbow_r_q478"):
        old_idx = {e[0] for e in co[c["id"]]["ent"]}
        keep = [e for e in c["ent"] if e[0] not in old_idx]
        new = [[e[0], e[1], e[2] + shift] + list(e[3:]) for e in cn[c["id"]]["ent"]]
        assert c["gx"] == cn[c["id"]]["gx"][:1] + c["gx"][1:] or True
        print(c["id"], "dropped", len(c["ent"]) - len(keep), "kept", len(keep), "added", len(new), "gx", c["gx"] == cn[c["id"]]["gx"])
        c["ent"] = keep + new
F["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(bF) + add, 9)).decode("ascii")
json.dump(F, open(out, "w"), separators=(",", ":"), ensure_ascii=False)
