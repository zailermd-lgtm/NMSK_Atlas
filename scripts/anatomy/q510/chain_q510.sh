#!/usr/bin/env bash
# Q510: full pose-rig chain for one Base page, joint axes first.
#   scripts/anatomy/q510/chain_q510.sh KEY PAGE_DIR IN_RIG OUT_RIG WORKDIR [--no-axes]
# env AXES_JOINTS=elbow re-fits the elbows only (knee hinge as before). KEY base_m|base_f; PAGE_DIR the built page (viewer_zan_atlas | viewer_base_female); IN_RIG = the Q408 rig
# (git show aecbf5c5:data/anatomy/pose_rig_base_<m|f>.json - the Q408 rig, input of Q478 - so the elbow glide is solved on the
# re-fitted elbow axis; the older start 25001fea (Q478 rig) still works and skips the Q478 step).
# Order: Q510 axes -> [Q478 elbow/hip glide] -> Q497 knee glide -> Q502 popliteus (drops Q500) -> Q504 adductors / pes -> Q503 anchors -> Q507 ligaments.
# The rule scripts are idempotent and skip structures they already list, so the chain must start from the pre-Q497 rig.
set -euo pipefail
KEY=$1; PAGE=$2; IN=$3; OUT=$4; W=$5; AX=${6:-}
cd "$(dirname "$0")/../../.."
mkdir -p "$W"
# resume: a step whose output already exists in WORKDIR is not run again (delete WORKDIR for a fresh chain)
step(){ local out=$1; shift; if [ -s "$out" ]; then echo "skip (exists) $out"; else "$@"; fi; }
if [ "$AX" = "--no-axes" ]; then cp "$IN" "$W/0_axes.json"
else step "$W/0_axes.json" python3 scripts/anatomy/q510/joint_axes_q510.py "$KEY" --page-dir "$PAGE" --rig "$IN" --out "$W/0_axes.json" --json "$W/0_axes_rep.json" --joints "${AXES_JOINTS:-knee,elbow}"; fi
# Q478 (elbow / hip glide) must be solved on the final elbow axis: if IN is the Q408 rig (git aecbf5c5, no rig.q478), run it here
if python3 -c "import json,sys; sys.exit(0 if 'q478' in json.load(open('$W/0_axes.json'))['rig'] else 1)"; then cp -n "$W/0_axes.json" "$W/0b_q478.json"
else step "$W/0b_q478.json" python3 scripts/anatomy/q478/glide_q478.py "$KEY" --page-dir "$PAGE" --rig "$W/0_axes.json" --out "$W/0b_q478.json" --cache "$W/cache"; fi
step "$W/1_q497.json" python3 scripts/anatomy/q497/knee_glide_q497.py "$KEY" --page-dir "$PAGE" --rig "$W/0b_q478.json" --out "$W/1_q497.json" --cache "$W/cache"
step "$W/2_q502.json" python3 scripts/anatomy/q502/popliteus_rule_q502.py "$KEY" --page-dir "$PAGE" --rig "$W/1_q497.json" --out "$W/2_q502.json" --cache "$W/cache"
step "$W/3_q504.json" python3 scripts/anatomy/q504/adductor_pes_q504.py "$KEY" --page-dir "$PAGE" --rig "$W/2_q502.json" --out "$W/3_q504.json" --cache "$W/cache"
step "$W/4_q503.json" python3 scripts/anatomy/q503/anchor_rule_q503.py "$KEY" --page-dir "$PAGE" --rig "$W/3_q504.json" --out "$W/4_q503.json"
step "$W/5_q507.json" python3 scripts/anatomy/q507/ligament_anchor_q507.py "$KEY" --page-dir "$PAGE" --rig "$W/4_q503.json" --out "$W/5_q507.json"
cp "$W/5_q507.json" "$OUT"
echo "CHAIN_Q510_OK $KEY $OUT"
