"""Q402 per-plane structure skin-follow: for structures still outside in sh_flex / sh_abd with the helper rig, the structure's
FLEXION (or ABDUCTION) field takes the skin's field over it (barycentric, depth blend, muscle ends protected); composed with the
helpers; kept only if no state of the census is worse and the total falls.
   python3 follow402.py PAGE RIG.json ABD.pkl OUT.pkl [STATES] [ONLY]"""
import sys, os, json, time, pickle
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
T = Path(__file__).resolve().parent
sys.path.insert(0, str(T))
import common_q402 as C
sys.path.insert(0, str(C.WT / "scripts/anatomy/q402"))
sys.path.insert(0, str(C.WT / "scripts/anatomy/q400"))
import helper_rig_q402 as H
import rig_q400 as RQ4
EV = C.EV; U = C.U; RQ = C.RQ; R = C.R
import pose_replica_q384 as PR

page, abdp, outp = sys.argv[1:4]
states = sys.argv[4].split(",") if len(sys.argv) > 4 and sys.argv[4] else ["rest", "sh_abd", "sh_flex", "arm_elbow", "trunk"]
only = sys.argv[5].split(",") if len(sys.argv) > 5 and sys.argv[5] else None
part = tuple(int(x) for x in sys.argv[6].split("/")) if len(sys.argv) > 6 else (0, 1)      # worker i of n: every n-th target
VARIANTS = ((3.0, 10.0), (6.0, 20.0), (10.0, 30.0))
PROT_MM = 20.0
NO_RIG = ("bone", "cartilage", "skin")
key = "m" if "zan_atlas" in page else "f"
t0 = time.time()
rig0p = C.rig0_path(f"base_{key}")
pg0 = U.Page(Path(page), str(rig0p), None)
r0, Wd0, _ = pg0.rig()
abd_skin = C.load_field(abdp, pg0, r0, Wd0) if abdp != "-" else {}
reg = H.Helpers(r0)
names0 = [x[0] for x in r0["segs"]]
hum = {s: names0.index("hum_" + s) for s in "rl"}
gird = {s: [names0.index("scap_" + s), names0.index("clav_" + s)] for s in "rl"}
nseg0 = reg.n0


def full(W):
    """dense with the current helper columns"""
    return H.pad(W, reg.n0 + len(reg.kinds))


chF = {}
for k in abd_skin:
    n = pg0.idx[k]; old = RQ.dense_of(Wd0[n], len(pg0.V[k]), nseg0)
    if np.abs(abd_skin[k] - old).max() > H.TOL:
        chF[n] = H.composite(abd_skin[k][:, :nseg0], old, hum, gird, reg)[0]
rigF, _ = reg.rig_with()
chF = {n: H.pad(W, len(rigF["segs"])) for n, W in chF.items()}
rigp = Path(outp).with_suffix(".rig.json")
H.write_rig(json.loads(rig0p.read_text(encoding="utf-8")), rigF, pg0, Wd0, chF, rigp, dict(note="helper set for the evaluation"))
E = EV.Eval(Path(page), str(rigp), states=states, cache=str(Path(os.environ.get("Q402_CACHE", str(T / "_cache")))))
pg = E.pg
rig, Wd, _ = pg.rig()
rig0, blob0 = PR.load_rig(rig0p)
Wst = PR.decode_all(rig0, blob0, [dict(idx=i, id=k, v=pg.V[k]) for i, k in enumerate(pg.ids)])   # stored (pre-helper) weights
jid0 = {j["id"]: j for j in rig0["joints"]}


def sync_mats():
    """append the matrices of helpers made since (every state) so E.M[s][reg.col[kind]] exists"""
    for st in list(states) + list(Mq):
        M = E.M[st] if st in states else Mq[st]
        if M is None:
            continue
        pose = U.STATES[st].get("j", {}) if st in states else RQ4.Q384_POSES[st]
        qof = lambda j: [pose.get(j["id"], {}).get(d["k"], d["q0"]) for d in j["dof"]]
        while len(M) < reg.n0 + len(reg.kinds):
            c = len(M); kind = reg.kinds[c - reg.n0]
            _, h = reg.spec(kind, c)
            M.append(PR.helper_M(rig0, h, jid0, qof, M, jid0[h["src"]]["par"]))


Mq = {pn: U.fk(rig, {"j": p}) for pn, p in RQ4.Q384_POSES.items()}
sync_mats()
dense0 = lambda k: RQ.dense_of(Wst[pg.idx[k]], len(pg.V[k]), nseg0)
skin_field = {"flex": {}, "abd": {}}
for k in pg.skin_ids:
    d = dense0(k); skin_field["flex"][k] = d; skin_field["abd"][k] = abd_skin.get(k, d)
offs = np.r_[0, np.cumsum([len(pg.V[k]) for k in pg.skin_ids])]


def skin_rows(gidx, plane):
    out = np.zeros((len(gidx), nseg0))
    piece = np.searchsorted(offs, gidx, "right") - 1
    for p in np.unique(piece):
        k = pg.skin_ids[p]; m = piece == p
        out[m] = skin_field[plane][k][gidx[m] - offs[p]]
    return out


prot = {}
try:
    import attach_q384 as AT
    import model as MD
    os.environ["Q241_SRC_" + pg.key] = str(pg.d)
    S = MD.Model(pg.key).S
    for s_ in AT.sites(pg.key, S, rig0):
        prot.setdefault(s_["mid"], []).append(np.asarray(s_["verts"]))
except Exception as ex:  # noqa: BLE001
    print("attach sites unavailable:", ex, flush=True); AT = None


def score(new, cur):
    worse = sum(1 for s in states if s != "rest" and (new[s][0] > cur[s][0] + max(2, int(0.05 * cur[s][0])) or new[s][1] > cur[s][1] + 0.25))
    return worse, sum(new[s][0] for s in states)


sk = E.sk["rest"]
cen = {}
targets = []
for k in (only or [k for k in pg.tested()[0] if pg.sys.get(k) not in NO_RIG]):
    if k not in pg.idx or pg.sys.get(k) in NO_RIG or Wd[pg.idx[k]][0] == "rigid" or k in RQ4.MONITORED:
        continue
    v = pg.V[k]
    if min(np.linalg.norm(v - np.array(J["c"]), axis=1).min() for J in rig["joints"] if J["id"].startswith("shoulder_")) > 320:
        continue
    cur = E.struct(k)
    if any(cur[s][0] for s in ("sh_abd", "sh_flex", "arm_elbow") if s in cur):
        targets.append((k, cur))
print(f"{pg.d.name}: {len(targets)} structures outside in an arm state; {time.time() - t0:.0f}s", flush=True)
kept, report = {}, {}
if Path(outp).exists():          # resume: structures already judged keep their verdict; kept ones are put back in place
    kept, report = pickle.load(open(outp, "rb"))
    for k, d in kept.items():
        Wc, _ = H.composite(d["abd"], d["flex"], hum, gird, reg); sync_mats()
        kept[k]["W"] = Wc; Wd[pg.idx[k]] = C.entry_from_dense(Wc)
    print(f"resumed: {len(report)} judged, {len(kept)} kept", flush=True)
for i, (k, cur) in enumerate(sorted(targets, key=lambda kc: -sum(kc[1][s][0] for s in states))):
    if k in report or i % part[1] != part[0]:
        continue
    n = pg.idx[k]; v = pg.V[k]
    if pg.sys[k] == "muscle" and AT is None:
        continue
    W0 = dense0(k); A0 = abd_skin.get(k, W0)
    si, q, ti, _ = sk.inner.query(v)
    F = sk.inner.F[ti]
    b = RQ.bary(q, sk.inner.V[F[:, 0]], sk.inner.V[F[:, 1]], sk.inner.V[F[:, 2]])
    Ws = {pl: sum(b[:, j:j + 1] * skin_rows(F[:, j], pl) for j in range(3)) for pl in ("flex", "abd")}
    pr = np.ones(len(v))
    if k in prot:
        pr = np.clip(cKDTree(v[np.unique(np.concatenate(prot[k]))]).query(v)[0] / PROT_MM, 0, 1)
    # the structure's own current fields: decompose the current composite back is not needed -- abd / flex fields start as W0
    tube = pg.sys[k] in ("vessel", "nerve", "muscle")
    m0 = RQ4.tube_metrics(E, k, Wd[n], Mq) if tube else None
    best = None; tried = {}
    for planes in (("flex",), ("abd",), ("flex", "abd")):
        for sn, sf in VARIANTS:
            s = (np.clip((sf - si) / (sf - sn), 0, 1) * pr)[:, None]
            Wf = s * Ws["flex"] + (1 - s) * W0 if "flex" in planes else W0
            Wa = s * Ws["abd"] + (1 - s) * A0 if "abd" in planes else A0
            Wc, _ = H.composite(Wa, Wf, hum, gird, reg); sync_mats()
            o = C.entry_from_dense(Wc)
            new = E.struct(k, v, o)
            sc = score(new, cur)
            ok = True
            if tube and sc[0] == 0 and (best is None or sc[1] < best[0]):
                ok, why = RQ4.tube_ok(m0, RQ4.tube_metrics(E, k, o, Mq), pg.sys[k] == "muscle")
            tried["+".join(planes) + f":{sn:g}-{sf:g}"] = sc + (() if ok else ("tube",))
            if ok and sc[0] == 0 and (best is None or sc[1] < best[0]):
                best = (sc[1], Wc, new, "+".join(planes) + f":{sn:g}-{sf:g}", Wa, Wf)
    tot0 = sum(cur[s][0] for s in states)
    keep = best is not None and best[0] < tot0
    report[k] = dict(sys=pg.sys[k], before={s: list(cur[s][:2]) for s in states}, tried=tried, kept=bool(keep))
    if keep:
        kept[k] = dict(W=best[1], abd=best[4], flex=best[5], variant=best[3])
        report[k].update(variant=best[3], after={s: list(best[2][s][:2]) for s in states})
        Wd[n] = C.entry_from_dense(best[1])      # later structures are judged with this one in place (no skin depends on it)
    print(f"  [{i + 1}/{len(targets)}] {k:55s} {pg.sys[k]:8s} {tot0:6d} -> " + (f"{best[0]:6d} {best[3]} KEPT" if keep else "refused"), flush=True)
    if i % 10 == 0:
        pickle.dump((kept, report), open(outp, "wb"))
pickle.dump((kept, report), open(outp, "wb"))
print(f"Q402_FOLLOW {pg.d.name}: kept {len(kept)} of {len(targets)} [{time.time() - t0:.0f}s]")
