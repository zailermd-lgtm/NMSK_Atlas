#!/usr/bin/env bash
# Q510: full pose-rig chain for one Base page, joint axes first.
#   scripts/anatomy/q510/chain_q510.sh KEY PAGE_DIR IN_RIG OUT_RIG WORKDIR [--no-axes]
# env AXES_JOINTS=elbow re-fits the elbows only (knee hinge as before). env KNEE_KIN=q514 then adds the Q514 knee (tibial rotation +
# roll-back with flexion, hinge re-placed on it: scripts/anatomy/q514/knee_kin_q514.py) before every rule that solves on the knee. KEY base_m|base_f; PAGE_DIR the built page (viewer_zan_atlas | viewer_base_female); IN_RIG = the Q408 rig
# (git show aecbf5c5:data/anatomy/pose_rig_base_<m|f>.json - the Q408 rig, input of Q478 - so the elbow glide is solved on the
# re-fitted elbow axis; the older start 25001fea (Q478 rig) still works and skips the Q478 step).
# Order: Q510 axes -> [Q514 knee] -> [Q478 elbow/hip glide] -> [Q514 thigh twist] -> Q497 knee glide -> Q502 popliteus (drops Q500) -> Q504 adductors / pes -> Q503 anchors
# -> [Q514 late hamstring glide] -> Q507 ligaments.
# The rule scripts are idempotent and skip structures they already list, so the chain must start from the pre-Q497 rig.
set -euo pipefail
KEY=$1; PAGE=$2; IN=$3; OUT=$4; W=$5; AX=${6:-}
cd "$(dirname "$0")/../../.."
mkdir -p "$W"
# resume: a step whose output already exists in WORKDIR is not run again (delete WORKDIR for a fresh chain)
step(){ local out=$1; shift; if [ -s "$out" ]; then echo "skip (exists) $out"; else "$@"; fi; }
if [ "$AX" = "--no-axes" ]; then cp "$IN" "$W/0_axes.json"
else step "$W/0_axes.json" python3 scripts/anatomy/q510/joint_axes_q510.py "$KEY" --page-dir "$PAGE" --rig "$IN" --out "$W/0_axes.json" --json "$W/0_axes_rep.json" --joints "${AXES_JOINTS:-knee,elbow}"; fi
A0="$W/0_axes.json"
if [ "${KNEE_KIN:-}" = "q514" ]; then
  step "$W/0k_q514.json" python3 scripts/anatomy/q514/knee_kin_q514.py "$KEY" --page-dir "$PAGE" --rig "$A0" --out "$W/0k_q514.json" --json "$W/0k_q514_rep.json"
  A0="$W/0k_q514.json"
fi
# Q478 (elbow / hip glide) must be solved on the final elbow axis: if IN is the Q408 rig (git aecbf5c5, no rig.q478), run it here
if python3 -c "import json,sys; sys.exit(0 if 'q478' in json.load(open('$A0'))['rig'] else 1)"; then cp -n "$A0" "$W/0b_q478.json"
else step "$W/0b_q478.json" python3 scripts/anatomy/q478/glide_q478.py "$KEY" --page-dir "$PAGE" --rig "$A0" --out "$W/0b_q478.json" --cache "$W/cache"; fi
B0="$W/0b_q478.json"
if [ "${KNEE_KIN:-}" = "q514" ]; then   # Q514 soft-tissue follow: the tibia's own turn kept off the thigh side of the knee's skin blend
  step "$W/0t_q514tw.json" python3 scripts/anatomy/q514/thigh_twist_q514.py "$KEY" --page-dir "$PAGE" --rig "$B0" --out "$W/0t_q514tw.json" --json "$W/0t_q514tw_rep.json"
  B0="$W/0t_q514tw.json"
fi
step "$W/1_q497.json" python3 scripts/anatomy/q497/knee_glide_q497.py "$KEY" --page-dir "$PAGE" --rig "$B0" --out "$W/1_q497.json" --cache "$W/cache"
step "$W/2_q502.json" python3 scripts/anatomy/q502/popliteus_rule_q502.py "$KEY" --page-dir "$PAGE" --rig "$W/1_q497.json" --out "$W/2_q502.json" --cache "$W/cache"
step "$W/3_q504.json" python3 scripts/anatomy/q504/adductor_pes_q504.py "$KEY" --page-dir "$PAGE" --rig "$W/2_q502.json" --out "$W/3_q504.json" --cache "$W/cache"
step "$W/4_q503.json" python3 scripts/anatomy/q503/anchor_rule_q503.py "$KEY" --page-dir "$PAGE" --rig "$W/3_q504.json" --out "$W/4_q503.json"
A4="$W/4_q503.json"
if [ "${KNEE_KIN:-}" = "q514" ]; then   # Q514 late pass: biceps femoris knee glide solved again on the anchored rig (footprints kept)
  step "$W/4l_q514late.json" python3 scripts/anatomy/q514/late_glide_q514.py "$KEY" --page-dir "$PAGE" --rig "$A4" --out "$W/4l_q514late.json" --cache "$W/cache_late" --json "$W/4l_q514late_rep.json"
  A4="$W/4l_q514late.json"
fi
step "$W/5_q507.json" python3 scripts/anatomy/q507/ligament_anchor_q507.py "$KEY" --page-dir "$PAGE" --rig "$A4" --out "$W/5_q507.json"
cp "$W/5_q507.json" "$OUT"
echo "CHAIN_Q510_OK $KEY $OUT"
# AFTER the chain, and after the nerve / septum bindings made on its result (Q527, Q529, Q539): the Q543 late pass
#   python3 scripts/anatomy/q543/knee_late_q543.py base_m|base_f --page-dir PAGE --rig IN --out OUT
# only appends knee correctives for semimembranosus, sartorius, popliteus and vastus lateralis; weights and earlier correctives stay.
# AFTER Q543, and last of the knee (after any pass that moves the skin or a muscle at the knee, e.g. Q562): the Q569 late pass
#   python3 scripts/anatomy/q569/knee_under_skin_q569.py base_m|base_f --page-dir PAGE --rig IN --out OUT
# only appends knee correctives: the skin of the fold back over the calf and the distal thigh, the tissue under it pressed in where they touch.
