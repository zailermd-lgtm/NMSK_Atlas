"""Q402: the axillary helper segments -- viewer/pose/pose.js (NMSKPoseCore.fk / helperR) against the python reference
(scripts/anatomy/q241/fk.py helper_R, used by the pose replica and the under-skin verifier); a rig without helpers behaves as
before, bit for bit; the rest pose stays the identity; the helper follows its plane."""
import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")
for _p in ("q241", "q384", "q394", "q392", "q398", "q399", "q402"):
    sys.path.insert(0, str(REPO / "scripts/anatomy" / _p))
import fk as FK  # noqa: E402

HARNESS = r"""
const fs = require('fs');
const C = new Function(fs.readFileSync(process.argv[1], 'utf8') + '; return NMSKPoseCore;')();
const job = JSON.parse(fs.readFileSync(0, 'utf8'));
const P = C.prepare(job.rig);
const out = job.poses.map(function(pp){ const M = []; C.fk(P, {j: pp.joints, r: pp.regions, l: pp.levels}, M); return M.map(function(m){ return Array.from(m); }); });
console.log(JSON.stringify(out));
"""


def js_fk(src, rig, poses):
    p = subprocess.run([NODE, "-e", HARNESS, str(src)], input=json.dumps({"rig": rig, "poses": poses}), capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


def rig_of(key):
    return json.loads((REPO / ("data/anatomy/pose_rig_%s.json" % key)).read_text(encoding="utf-8"))["rig"]


def without_helpers(rig):
    hs = {h["seg"] for h in rig.get("helpers") or []}
    r = {k: v for k, v in rig.items() if k not in ("helpers", "skin", "rigid")}
    r["segs"] = [s for i, s in enumerate(rig["segs"]) if i not in hs]
    return r


def with_helpers(rig):
    """a test set of helpers on the rig's skeleton (any committed helpers removed first)"""
    rig = without_helpers(rig)
    import helper_rig_q402 as H
    reg = H.Helpers(rig)
    ref = next(j for j in rig["joints"] if j["id"] == "shoulder_r")["ref"]
    for s in "rl":
        for dom in ("abd", "flex"):
            for k in (0, 5, 9):
                for rho in (0.0, 0.5, 1.0):
                    reg.get((dom, k, rho, ref, s))
        reg.get(("abd", 3, 0.25, ref - 2, s))                          # a helper on another vertebra
    return reg.rig_with()[0]


def ref_rig(rig):
    return dict(segments=[dict(id=s[0], par=s[1], side=s[2]) for s in rig["segs"]], joints=rig["joints"], regions=rig["regions"],
                helpers=rig.get("helpers") or [])


def poses_for(rig, n=6, seed=3):
    r = ref_rig(rig)
    P = FK.default_pose(r)
    rng = np.random.default_rng(seed)
    poses = [P]
    for k in range(n):
        Q = copy.deepcopy(P)
        for j in r["joints"]:
            if not j.get("driven"):
                Q["joints"][j["id"]] = [float(rng.uniform(d["lo"], d["hi"])) for d in j["dof"]]
        if k % 2:
            for g in r["regions"]:
                Q["regions"][g["id"]] = [float(rng.uniform(d["lo"], d["hi"])) for d in g["dof"]]
        poses.append(Q)
    for jv in ({"flex": 120.0}, {"abd": 120.0}, {"flex": 179.0}, {"abd": 180.0}, {"flex": -60.0}, {"rot": 74.0}, {"abd": 90.0, "flex": 30.0}):
        Q = copy.deepcopy(P)
        for s in "rl":
            j = next(x for x in r["joints"] if x["id"] == "shoulder_" + s)
            Q["joints"][j["id"]] = [jv.get(d["k"], d["q0"]) for d in j["dof"]]
        poses.append(Q)
    return r, poses


@pytest.mark.parametrize("key", ["base_m", "base_f"])
def test_helper_fk_matches_python_and_rest_is_identity(key):
    rig = with_helpers(rig_of(key))
    r, poses = poses_for(rig)
    got = js_fk(REPO / "viewer/pose/pose.js", rig, poses)
    hs = {h["seg"] for h in rig["helpers"]}
    err = 0.0
    for p, G in zip(poses, got):
        E = FK.fk(r, p)
        for i, m in enumerate(E):
            err = max(err, float(np.abs(np.asarray(G[i]).reshape(3, 4) - m[:3]).max()))
    assert err < 1e-8, err
    rest = np.asarray(got[0])
    assert np.abs(rest - np.array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0])).max() < 1e-9          # rest = the built geometry
    assert len(hs) == len(rig['helpers']) > 0


def test_helper_follows_its_plane():
    """an abduction-plane helper with other-plane share 0 is its base in flexion and the humerus in abduction (and the reverse);
    base 0 = the trunk reference, base 1 = the scapula"""
    import helper_rig_q402 as H
    rig = with_helpers(rig_of("base_m"))
    r, poses = poses_for(rig)
    names = [s[0] for s in rig["segs"]]
    ang = lambda A, B: float(np.degrees(np.arccos(np.clip((np.trace(A[:3, :3].T @ B[:3, :3]) - 1) / 2, -1, 1))))
    far = lambda A, B, c: float(np.linalg.norm((A[:3, :3] @ c + A[:3, 3]) - (B[:3, :3] @ c + B[:3, 3])))
    flex, abd = poses[-7], poses[-6]
    for s in "rl":
        J = next(j for j in rig["joints"] if j["id"] == "shoulder_" + s)
        x = np.array(J["c"]) + np.array([0.0, -150.0, 0.0])              # a point below the joint
        for p, follows in ((flex, "flex"), (abd, "abd")):
            M = FK.fk(r, p)
            hm, tr, sc = M[names.index("hum_" + s)], M[12], M[names.index("scap_" + s)]
            assert ang(hm, tr) > 100
            for dom in ("abd", "flex"):
                for rho, base in ((0.0, tr), (1.0, sc)):
                    h = M[next(x["seg"] for x in rig["helpers"] if x["src"] == "shoulder_" + s and x["f"] == ([0.0, 1.0] if dom == "abd" else [1.0, 0.0])
                               and x["rho"] == rho and "tref" not in x)]
                    tgt = hm if dom == follows else base
                    assert ang(h, tgt) < 3 and far(h, tgt, x) < 8, (s, follows, dom, rho, ang(h, tgt), far(h, tgt, x))


def test_rig_without_helpers_is_unchanged_bit_for_bit(tmp_path):
    """the shared pose.js with the Q402 code reproduces the previous pose.js exactly on a rig that has no helpers"""
    old = subprocess.run(["git", "-C", str(REPO), "show", "d7f9513:viewer/pose/pose.js"], capture_output=True, text=True)
    if old.returncode:
        pytest.skip("previous pose.js not in this checkout's history")
    f = tmp_path / "pose_old.js"; f.write_text(old.stdout, encoding="utf-8")
    for key in ("base_m", "comb_f", "own_m"):
        rig = rig_of(key)
        assert not rig.get("helpers") or key.startswith("base")
        rig = without_helpers(rig)
        # Q549: Q514 (8ea88aad) gave the Base knees a table of glide and turn (`kin`); like the helpers it is absent in an older rig
        rig["joints"] = [{k: v for k, v in j.items() if k != "kin"} for j in rig["joints"]]
        _, poses = poses_for(rig, n=4, seed=7)
        assert js_fk(REPO / "viewer/pose/pose.js", rig, poses) == js_fk(f, rig, poses)


SKIN_HARNESS = r"""
const fs = require('fs');
const C = new Function(fs.readFileSync(process.argv[1], 'utf8') + '; return NMSKPoseCore;')();
const job = JSON.parse(fs.readFileSync(0, 'utf8')), P = C.prepare(job.rig);
const out = job.poses.map(function(pp){
  const M = []; C.fk(P, {j: pp.joints, r: pp.regions, l: pp.levels}, M);
  return job.pieces.map(function(t){
    const o = {nv: t.nv, nc: t.nc, kc: t.kc, pal: Int16Array.from(t.pal), off: 0, blob: Uint8Array.from(Buffer.from(t.blob, 'base64'))};
    const rp = Float32Array.from(t.pos); C.decodeSkin(o, rp);
    const PM = new Float64Array(12 * t.pal.length); t.pal.forEach(function(s, q){ PM.set(M[s], 12 * q); });
    const DQ = new Float64Array(8 * t.pal.length); C.dqPalette(PM, t.pal.length, DQ);
    const op = new Float32Array(rp.length), on = new Float32Array(rp.length); C.skinDQ(o, DQ, rp, null, op, on);
    return Array.from(op);
  });
});
console.log(JSON.stringify(out));
"""


@pytest.mark.parametrize("key", ["base_m", "base_f"])
def test_helper_skinning_matches_the_numpy_port(key):
    """the page's pose (fk + decodeSkin + skinDQ) against pose_replica_q384 (the port the under-skin verifier poses with), on the
    structures of the committed rig that use helpers, in shoulder abduction / flexion / a mixed pose"""
    import base64, zlib
    import model as MD
    import pose_replica_q384 as PR
    import under_skin_q394 as U
    d = json.loads((REPO / ("data/anatomy/pose_rig_%s.json" % key)).read_text(encoding="utf-8"))
    rig = d["rig"]
    if not rig.get("helpers"):
        pytest.skip("rig has no helpers")
    if not MD.page_dir(key).exists():
        pytest.skip("page dir not present")
    S = MD.Model(key).S
    blob = zlib.decompress(base64.b64decode(d["weights_zlib_b64"]))
    hs = {h["seg"] for h in rig["helpers"]}
    use = [e for e in rig["skin"] if hs & set(e[3])][:4]
    pieces = []
    for e in use:
        mb = (e[1] + 7) // 8; ln = mb + e[5] * (2 * e[2] - 1)
        pieces.append(dict(i=e[0], nv=e[1], kc=e[2], pal=e[3], nc=e[5], blob=base64.b64encode(blob[e[4]:e[4] + ln]).decode(),
                           pos=np.asarray(S[e[0]]["v"], np.float32).astype(float).ravel().tolist()))
    r = ref_rig(rig)
    base = FK.default_pose(r)
    states = [{"shoulder_r": {"abd": 120}, "shoulder_l": {"abd": 120}}, {"shoulder_r": {"flex": 120}, "shoulder_l": {"flex": 120}},
              {"shoulder_r": {"abd": 90, "flex": 30}}]
    poses = []
    for st in states:
        Q = copy.deepcopy(base)
        for j in r["joints"]:
            if j["id"] in st:
                Q["joints"][j["id"]] = [st[j["id"]].get(x["k"], x["q0"]) for x in j["dof"]]
        poses.append(Q)
    p = subprocess.run([NODE, "-e", SKIN_HARNESS, str(REPO / "viewer/pose/pose.js")], input=json.dumps({"rig": rig, "poses": poses, "pieces": pieces}),
                       capture_output=True, text=True, timeout=600)
    assert p.returncode == 0, p.stderr
    got = json.loads(p.stdout.strip().splitlines()[-1])
    W = PR.decode_all(dict(rig, skin=use, rigid=[]), blob, {x["i"]: dict(v=np.asarray(x["pos"]).reshape(-1, 3)) for x in pieces})
    err = 0.0
    for st, G in zip(states, got):
        M = U.fk(rig, {"j": st})
        for x, g in zip(pieces, G):
            o = W[x["i"]]
            ref = PR.dqs(np.asarray(x["pos"]).reshape(-1, 3), o[1], o[2], M)
            err = max(err, float(np.abs(np.asarray(g).reshape(-1, 3) - ref).max()))
    assert err < 0.05, err          # mm (float32 positions in the page)
