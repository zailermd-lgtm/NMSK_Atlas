"""Q407 -- the scan kernel does not thicken thin tissues; tendon anisotropy fitted to crass1988; exams in the panel
(node, synthetic rasters; no browser)."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(not NODE, reason="node not installed")
TABLE = json.loads((REPO / "clinical" / "data" / "ultrasound_tissues.json").read_text(encoding="utf-8"))

JS = r"""
require('./clinical/imaging_tool.js'); require('./clinical/ultrasound_tool.js');
const I=globalThis.NMSKImagingLib,U=globalThis.NMSKUltrasoundLib;
const T=require('./clinical/data/imaging_tissues.json'),US=require('./clinical/data/ultrasound_tissues.json');
const C=I.compileTable(T),AC=U.compileAcoustics(US,C),K=k=>C.by[k]._i;
function mk(depth,maxDim,fn){const g=U.fanGeom('linear',44,0,0,depth),pl=U.planRaster(g,maxDim);const lab=new Uint8Array(pl.W*pl.H),sid=new Uint16Array(pl.W*pl.H).fill(65535);
 for(let y=0;y<pl.H;y++)for(let x=0;x<pl.W;x++){const X=pl.xr0+(x+.5)*pl.px,Y=pl.yr0+(y+.5)*pl.px;const r=Y<0?[C.ids.air,65535]:fn(X,Y,pl.px);lab[y*pl.W+x]=r[0];sid[y*pl.W+x]=r[1];}return {g,pl,lab,sid};}
function sim(M,o={}){return U.simulate(Object.assign({AC,geom:M.g,plan:M.pl,lab:M.lab,sid:M.sid,freq:10,depthMm:M.g.depth,gainDb:0,tgcDb:0,focusMm:M.g.depth/2,speckle:false,textures:false,reverb:false,noise:false,seed:5,
  frame:{O:[0,0,0],u:[1,0,0],b:[0,-1,0],e:[0,0,1]},axisOf:null,tgcFixed:true},o));}
function col(r,M,X){const ox=Math.floor((X-M.pl.xo0)/M.pl.px),a=[];for(let oy=0;oy<r.Ho;oy++)a.push([M.pl.yo0+(oy+.5)*M.pl.px,r.db[oy*r.Wo+ox]]);return a;}
const lin=d=>d>-150?Math.pow(10,d/10):0;
const out={};
// A. a 0.9 mm sheet (tendon_ligament class, structure 7) in muscle (structure 3) at 10 mm: fine raster vs a raster whose pixel (1.8 mm) is twice the sheet
const t=0.9, sheetT=new Float32Array(16); sheetT[7]=t;
const band=(x,y,px)=>Math.abs(y-10.45)<=Math.max(t,px)/2?[K('tendon_ligament'),7]:[K('muscle'),3];
function drop(maxDim,useT){const M=mk(30,maxDim,band),r=sim(M,useT?{sheetT}:{}),c=col(r,M,0);   // shadow of the band: muscle level after minus before, both fitted lines at its centre
  const fit=(a,b)=>{const q=c.filter(z=>z[0]>a&&z[0]<b),n=q.length,mx=q.reduce((s,z)=>s+z[0],0)/n,my=q.reduce((s,z)=>s+z[1],0)/n,sl=q.reduce((s,z)=>s+(z[0]-mx)*(z[1]-my),0)/q.reduce((s,z)=>s+(z[0]-mx)*(z[0]-mx),0);return my+sl*(10.45-mx);};
  return {drop:fit(3,9)-fit(12.5,19),px:M.pl.px};}
out.fine=drop(600,true); out.coarse=drop(55,true); out.coarseOld=drop(55,false);
// B. beam floor
out.lat5=sim(mk(30,300,(x,y)=>[K('muscle'),3])).latFw(5);
// C. tendon anisotropy: a tendon half space, its axis at dev degrees off square to the beam (beam = -y in the frame)
function tendon(dev){const a=dev*Math.PI/180,M=mk(20,300,(x,y)=>[y<3?K('muscle'):K('tendon_ligament'),y<3?3:8]);
  const r=sim(M,{axisOf:q=>q===8?{a:[Math.cos(a),Math.sin(a),0],elong:10}:null,sheath:false,tgcFixed:false});
  let s=0,n=0,sm=0,nm=0; for(let X=-8;X<=8;X+=1){col(r,M,X).forEach(q=>{if(q[0]>3.4&&q[0]<5){s+=lin(q[1]);n++;} if(q[0]>0.8&&q[0]<2.4){sm+=lin(q[1]);nm++;}});}
  return {t:10*Math.log10(s/n),m:10*Math.log10(sm/nm)};}
out.aniso=[0,2,4.5,7,10].map(d=>tendon(d));
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def R():
    if not NODE:
        pytest.skip("node not installed")
    p = subprocess.run([NODE, "-e", JS], cwd=REPO, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


@needs_node
def test_subpixel_sheet_keeps_its_echo_energy_and_its_shadow(R):
    f, c, o = R["fine"], R["coarse"], R["coarseOld"]
    tl = TABLE["classes"]["tendon_ligament"]["alpha"] - TABLE["classes"]["muscle"]["alpha"]
    expect = 2 * tl * 10 * 0.9 / 10                                       # two-way excess loss of 0.9 mm of collagen over muscle at 10 MHz (dB)
    assert f["px"] < 0.2 and c["px"] > 0.9 * 1.2, (f["px"], c["px"])     # the coarse pixel is wider than the sheet: it is drawn one pixel wide
    assert abs(f["drop"] - expect) <= 1.0, (f, expect)                   # at a fine pixel the shadow is the physical one
    assert c["drop"] <= o["drop"] + 0.05 and c["drop"] <= expect + 0.5, (c, o, expect)   # one pixel wide, it never shadows more than its 0.9 mm
    # (no closer equality on the coarse raster: one beam sample there is ~1 mm, the kernel's sub-sample interface handling dominates)


@needs_node
def test_array_beam_floor_is_the_receive_diffraction_limit(R):
    lam = 1.54 / 10
    assert abs(R["lat5"] - 1.2 * lam * TABLE["global"]["beam"]["rx_fnumber"]) <= 0.01 * R["lat5"] + 1e-6, R["lat5"]


@needs_node
def test_tendon_anisotropy_fitted_to_crass1988(R):
    an = R["aniso"]; t0 = an[0]["t"]
    assert t0 >= an[0]["m"] + 8                                          # square to the beam: tendon well above muscle
    mid = an[2]                                                          # 4.5 deg, the middle of crass1988's 2-7 deg
    assert abs(mid["t"] - mid["m"]) <= 4, an                             # isoechoic with muscle (within 4 dB)
    assert an[4]["t"] < an[4]["m"], an                                   # 10 deg: hypoechoic
    assert all(an[i]["t"] >= an[i + 1]["t"] - 0.2 for i in range(4)), an  # monotonic
    a = TABLE["classes"]["tendon_ligament"]["aniso"]
    assert "crass1988" in a["src"] and TABLE["references"]["crass1988"]["pmid"] == "3282264"


def test_q407_table_and_tool_sources():
    st = TABLE["sheet_thickness"]["rules"]
    assert any("33219512" in r["src"] for r in st)                       # Pirri 2021 for fascia lata / ITB
    for k in ("crass1988", "garcia2003", "pirri2021", "wang2025skin"):
        assert TABLE["references"][k]["pmid"]
    tx = TABLE["textures"]
    assert tx["muscle"]["line_phys_mm"] == 0 and tx["fat"]["line_phys_mm"] == 0
    src = (REPO / "clinical" / "ultrasound_tool.js").read_text(encoding="utf-8")
    assert "function applyExam(" in src and "axisOf: axisOfSim" in src and "sheetT: sheetMm()" in src
    assert "if (AC.aOn[cls] && bd && a)" in src                          # anisotropy against the local fibre direction
