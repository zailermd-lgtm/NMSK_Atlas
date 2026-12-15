"""Q241: the Pose fragment in both templates (single source, markers, engine hooks, rig placeholder), its wording, storage guards and syntax."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
OWN = (REPO / "viewer/atlas_viewer.template.html").read_text()
ZAN = (REPO / "viewer/zan_atlas.template.html").read_text()
FR = REPO / "viewer/pose"


def between(text, b, e):
    i = text.index(b) + len(b)
    return text[i:text.index(e, i)].strip("\n")


def test_templates_carry_the_fragment_verbatim_and_sync_is_a_no_op():
    r = subprocess.run([sys.executable, "scripts/sync_pose_q241.py", "--check"], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    for kind, f, (b, e) in (("css", "pose.css", ("/* POSE css begin */", "/* POSE css end */")), ("html", "pose.html", ("<!-- POSE html begin -->", "<!-- POSE html end -->")),
                            ("js", "pose.js", ("/* POSE js begin */", "/* POSE js end */"))):
        frag = (FR / f).read_text().rstrip("\n")
        for t in (OWN, ZAN):
            assert t.count(b) == 1 and t.count(e) == 1 and between(t, b, e) == frag, kind
    for t, g in ((OWN, "glue_own.js"), (ZAN, "glue_zan.js")):
        assert between(t, "/* POSE glue begin */", "/* POSE glue end */") == (FR / g).read_text().rstrip("\n")
    for t in (OWN, ZAN):
        assert t.count("<!-- NMSK-POSE-RIG begin -->") == 1 and 'id="nmsk-pose-rig"' in t


def test_zan_engine_hooks():
    assert "o.vOff = base;" in ZAN and "window.__poseLive && window.__poseLive(i)" in ZAN
    g = (FR / "glue_zan.js").read_text()
    assert "gl.bufferSubData" in g and "capGeomCache = {}" in g and "o.bmin = lo" in g and "labelsCtl.dirty()" in g
    o = (FR / "glue_own.js").read_text()
    assert "computeBoundingBox" in o and "needsUpdate = true" in o and "labelsCtl.dirty()" in o


def test_wording_and_safety():
    js = (FR / "pose.js").read_text(); html = (FR / "pose.html").read_text()
    assert "kinematic approximation, soft tissue not simulated (no collision / volume preservation)" in html
    for w in ("Reset to model pose", "Anatomical position", "Symmetric pose R", "Link left and right", "Save pose", "Load pose", "population averages", "R\u2192L", "L\u2192R"):
        assert w in js, w
    # localStorage only inside try / catch
    for m in re.finditer(r"localStorage\.(getItem|setItem)", js):
        before = js[max(0, m.start() - 160):m.start()]
        assert "try {" in before, before
    # no network: the rig is embedded. The SVG namespace of Q318's rings is an identifier passed to
    # createElementNS, not an address anything is fetched from, so it is the one allowed occurrence.
    bare = js.replace('createElementNS("http://www.w3.org/2000/svg"', "createElementNS(SVGNS")
    assert "http://" not in bare and "https://" not in bare and "fetch(" not in bare
    assert "DecompressionStream" in js


def test_pose_js_parses_and_exports_the_core():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed")
    p = subprocess.run([node, "-e", "const s=require('fs').readFileSync(process.argv[1],'utf8');const r=new Function(s+';return {c:NMSKPoseCore,p:NMSKPose};')();console.log(Object.keys(r.c).sort().join(','), typeof r.p)",
                        str(FR / "pose.js")], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert "fk" in p.stdout and "decodeSkin" in p.stdout and "function" in p.stdout


# ---------------------------------------------------------------- Q318: the rings on the model ------------------
def test_the_rings_read_the_joint_from_the_same_kinematics_that_moved_the_geometry():
    """Q318, owner: "if I have marked POSE then moving over a joint should mark the 3 axis rings on that
       joint, and if I click on them, allow changing it graphically on the model itself, with or without
       the detailed window."

       The ring must not be able to point somewhere the bone is not, so its centre and axes come from the
       SAME segment matrices (st.M) that carried the vertices, and a drag must go through setJoint(), the
       door the slider already uses, so the clamp to the joint's own range and the left/right link apply
       identically. Verified in a browser by scripts/anatomy/q318/verify_rings_q318.py."""
    js = (FR / "pose.js").read_text()
    assert "function jointFrame(" in js
    assert re.search(r"return \{c:m12p\(st\.M\[par\], j\.c\), ax:ax\};", js), \
        "the centre must come from the forward kinematics, not from a separate guess"
    assert "C.mul3(R, C.rotM(j.dof[k].a, q[k]))" in js, \
        "dof k turns about its own axis carried by the dofs before it, as fk composes them"
    assert re.search(r"setJoint\(D\.id, D\.key, D\.q0 \+ dd\)", js), "a drag must go through setJoint"
    # the allowed range is what you can grab, so a turn cannot be started from outside it
    assert 'class:"pz-grab"' in js and "arc.length > 1 ? arc : pts" in js
    # and the panel is not required
    assert "function ringsOn(" in js and "if (st.open && st.ready) ringsOn(true);" in js
    html = (FR / "pose.html").read_text()
    assert 'id="pz-rings-btn"' in html, "there must be a way to switch the rings off again"


def test_reaching_for_a_ring_does_not_hand_the_rings_to_a_neighbouring_joint():
    """Measured before this guard existed: the shoulder's outer ring is 84 px out, and moving the pointer
       onto it passed within reach of the elbow, so the rings jumped to the elbow on the way and the drag
       then started on a joint that was no longer the one drawn. Two things stop it: the pointer over the
       rings never re-picks, and the joint already showing its rings keeps them while the pointer is inside
       them. The drag also takes the joint from the path it started on, not from the hover state."""
    js = (FR / "pose.js").read_text()
    assert 'closest("#pz-rings")' in js, "a pointer over the rings must not re-pick the joint"
    assert re.search(r"if \(ca && Math\.hypot\(ca\[0\] - x, ca\[1\] - y\) <= REACH\) return cur;", js), \
        "the joint showing its rings must keep them while the pointer is within them"
    assert "grab.dataset.j = j.id;" in js and 'e.currentTarget.dataset.j || rg.jid' in js, \
        "the drag must use the joint the ring was drawn for"


def test_both_engines_can_say_where_a_point_of_the_model_is_on_the_screen():
    """The rings are an SVG over the canvas -- nothing enters either 3D scene -- so each engine has to
       answer one question: where does this model-frame point land. The Z engine answers with the same
       model->clip matrix the labels are placed with; the three.js engine projects through its camera."""
    for glue, needle in (("glue_zan.js", "lastMVP"), ("glue_own.js", "project(camera)")):
        src = (FR / glue).read_text()
        assert "toScreen:function(p)" in src, glue
        assert needle in src, (glue, needle)
        assert "canvasRect:function()" in src, glue
    assert "toScreen:function(p)" in OWN and "toScreen:function(p)" in ZAN


def test_the_z_engine_uploads_every_structure_whatever_its_system():
    """Q318: WHY POSE WAS BROKEN ON THE Z PAGES. A structure whose system is not one of the engine's
       fourteen layers was put in perLayer under its own key, which the batching loop -- which walks LK --
       never visits. It was never uploaded and never drawn, and the first pose that touched it threw on its
       missing batch, taking the whole pose update with it. Four structures were in that state on every Z
       page: the knee's anterolateral and the coracoacromial ligament, both sides, system "ligament".
       The page's own systems table already groups ligament WITH joint, which is the layer they are now
       drawn as, and anything still unknown is drawn as bone and counted rather than vanishing."""
    assert 'var SYS_LAYER = {ligament:"joint"}, UNKNOWN_SYS = {};' in ZAN
    assert "if (!gone && perLayer[layer] === undefined){ UNKNOWN_SYS[sys] = (UNKNOWN_SYS[sys] || 0) + 1; layer = \"bone\"; }" in ZAN      # Q464: a superseded shape is never batched
    assert "window.__layerAudit = function()" in ZAN, "the hole must be visible if it ever reopens"
    assert "var NOBATCH = OBJ.filter(function (o) { return !o.batch && !o.gone; })" in ZAN


# ---------------------------------------------------------------- Q384: the held joint, the elbow's rings, the blend ------------------
def test_q384_a_joint_is_held_until_it_is_clicked_again_and_the_elbow_has_its_flexion_ring():
    """Q384, owner: "when a joint is chosen for moving -- stay moving its parts until another click on the joint, then it
       lets go"; "the elbow lacks extension-flexion" (the rig and the panel had it, 0..150; the rings could not reach it,
       because the elbow hinge and the forearm rotation are two joints 3 cm apart and the nearer one kept the rings).
       Verified in a browser by scripts/anatomy/q384/verify_pose_q384.py --part cd."""
    js = (FR / "pose.js").read_text()
    assert "function hold(" in js and "rg.held" in js and "function hubClick(" in js
    assert re.search(r"if \(rg\.held\)\{[^\n]*\n\s*var pk = ", js), "a held joint must keep its rings while the pointer is over another joint"
    assert 'e.key === "Escape" && rg.held' in js, "Escape lets go"
    assert "function mates(" in js and "function ringSet(" in js, "elbow + forearm (and ankle + subtalar) are one ring set"
    # nothing of the hold stops an event in the capture phase: the page history listens there
    esc = [ln for ln in js.splitlines() if 'e.key === "Escape" && rg.held' in ln]
    assert len(esc) == 1 and "stopPropagation" not in esc[0] and "preventDefault" not in esc[0]
    assert js.count("{capture:true, passive:true}") == 1, "the one pointer listener in the capture phase is passive"
    css = (FR / "pose.css").read_text()
    assert ".pz-hit" in css and ".pz-halo" in css


def test_q384_the_dual_quaternion_blend_is_used_only_where_the_rig_asks_for_it():
    """Q384: the Base rigs re-weighted by scripts/anatomy/q384/smooth_rig_q384.py say blend:"dq"; every other rig keeps the
       linear blend it was made and verified with (the four frozen pages)."""
    js = (FR / "pose.js").read_text()
    assert "function skinDQ(" in js and "function dqPalette(" in js
    assert 'rig.blend === "dq" ? new Float64Array(8 * pal.length) : null' in js
    assert "else if (o.DQ){ C.dqPalette(o.PM, o.pal.length, o.DQ); C.skinDQ(" in js and "else C.skin(o, o.PM" in js
    assert "if (home){ l2.pos.set(r2.pos); l2.nrm.set(r2.nrm); }" in js, "the model pose is the built geometry, copied"
    import json as _json
    for key, want in (("base_m", "dq"), ("base_f", "dq"), ("comb_m", None), ("own_m", None)):
        rig = _json.loads((REPO / "data/anatomy" / ("pose_rig_%s.json" % key)).read_text())["rig"]
        assert rig.get("blend") == want, key
        assert bool(rig.get("q384")) == (want == "dq"), key


def test_q384_addendum_rings_reach_every_axis_and_the_hand_has_its_other_motions():
    """Q384 addendum (owner, 2026-11-22). E2: "at the shoulder the rings are very far away ... it must be possible, in every pose,
       to rotate on the permitted axes" -- the scale at a joint is read from all three world axes (it was read along one
       in-plane direction of the ring, which blew the ring up or lost it when that direction pointed at the eye), the ring size
       follows the room the joint has on the screen, and a ring seen edge-on is a bar. E4: the panel's "This joint only" view
       and its tile. E5: finger abduction / adduction, thumb axial rotation, the Opposition control.
       Verified in a browser by scripts/anatomy/q384/verify_pose_q384.py --part rph."""
    js = (FR / "pose.js").read_text()
    assert re.search(r"function mmPerPx\(c\)\{\s*var a = scr\(c\), s = 0, k, p, b;", js), "the scale must not depend on one direction"
    assert "function ringPx(" in js and "function drawBar(" in js and "grab.dataset.bar" in js
    assert "function viewSync(" in js and 'id="pz-solo"' in (FR / "pose.html").read_text() and 'id="pz-min"' in (FR / "pose.html").read_text()
    assert "function setCouple(" in js and "function cplCell(" in js
    import json as _json
    for key in ("base_m", "base_f"):
        rig = _json.loads((REPO / "data/anatomy" / ("pose_rig_%s.json" % key)).read_text())["rig"]
        J = {j["id"]: j for j in rig["joints"]}
        for s in "lr":
            for k in (2, 3, 4, 5):
                d = J["f%d_mcp_%s" % (k, s)]["dof"]
                assert [x["k"] for x in d] == ["flex", "abd"] and d[1]["rk"] == "finger_mcp_abd" and d[1]["q0"] == 0.0, (key, k, s)
                assert [d[1]["lo"], d[1]["hi"]] == rig["rom"]["finger_mcp_abd"][:2]
            t = J["thumb_cmc_" + s]
            assert [x["k"] for x in t["dof"]] == ["flex", "abd", "rot"] and t["dof"][2]["rk"] == "thumb_cmc_rot"
            c = t["couple"][0]
            assert c["id"] == "opp" and c["convention"] is True and [p[0] for p in c["parts"]] == ["flex", "abd", "rot"]
            assert all([p[1], p[2]] == [x["lo"], x["hi"]] for p, x in zip(c["parts"], t["dof"]))
        assert "ASSUMPTION" in rig["rom"]["finger_mcp_abd"][3], "the finger abduction range is an assumption and must say so"
        assert rig["q384"]["pinned_muscles"] > 200, "E3: the muscles' placed origins and insertions are pinned to their bones"
