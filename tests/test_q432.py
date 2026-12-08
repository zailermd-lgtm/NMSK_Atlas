"""Q432: the memory library -- synced into both templates, started only by the Z engine's glue (Base pages), no private words in the
public module, the private add-ons register their providers through NMSKLibrary.register / NMSKLibraryQ, and the ZIP / CRC code reads
back with Python's zipfile (node)."""
import base64
import io
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PRIVATE = ("ultrasound", "hounsfield", "t1_se", "imaging_tissues", "tissue table", "nmskultrasound", "acoustic", "mrayl", "b-mode")


def test_library_module_is_synced_into_both_templates():
    for s in ("sync_library_q432.py", "sync_q301.py"):
        r = subprocess.run(["python3", "scripts/" + s, "--check"], cwd=REPO, capture_output=True, text=True)
        assert r.returncode == 0, s + "\n" + r.stdout + r.stderr


def test_private_words_stay_out_of_the_public_module():
    for f in ("viewer/library/library.js", "viewer/library/library.css"):
        low = (REPO / f).read_text(encoding="utf-8").lower()
        for w in PRIVATE:
            assert w not in low, (f, w)
    zan = (REPO / "viewer/zan_atlas.template.html").read_text(encoding="utf-8")
    glue = zan[zan.index("/* Q432 glue begin */"):zan.index("/* Q432 glue end */")].lower()
    for w in PRIVATE:
        assert w not in glue, w


def test_only_the_z_engine_starts_it_and_the_addons_register():
    zan = (REPO / "viewer/zan_atlas.template.html").read_text(encoding="utf-8")
    own = (REPO / "viewer/atlas_viewer.template.html").read_text(encoding="utf-8")
    assert zan.count("NMSKLibrary.start({") == 1 and own.count("NMSKLibrary.start({") == 0
    assert 'NMSKLibrary.register("camera"' in zan
    needle = (REPO / "clinical/needle_tool.js").read_text(encoding="utf-8")
    assert 'q432Register("needle"' in needle
    assert 'register("scan", q432P)' in (REPO / "clinical/ultrasound_tool.js").read_text(encoding="utf-8")
    assert 'register("imaging", q432P)' in (REPO / "clinical/imaging_tool.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_zip_writer_reads_back_with_python_zipfile():
    js = r"""
globalThis.window = globalThis; globalThis.document = {};
require('./viewer/library/library.js');
const L = globalThis.NMSKLibrary;
(async () => {
  const b = await L.zip([{name: 'state.json', data: '{"a":1}'}, {name: 'dir/נתונים.txt', data: 'שלום / hello'}, {name: 'bin.dat', data: new Uint8Array([0, 1, 2, 255])}]);
  const u = new Uint8Array(await b.arrayBuffer());
  const back = await L.unzip(u);
  process.stdout.write(JSON.stringify({zip: Buffer.from(u).toString('base64'), names: Object.keys(back), crc: L.crc32(new TextEncoder().encode('123456789'))}));
})();
"""
    r = subprocess.run(["node", "-e", js], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert o["crc"] == 0xCBF43926                      # the standard CRC-32 check value
    z = zipfile.ZipFile(io.BytesIO(base64.b64decode(o["zip"])))
    assert z.testzip() is None
    assert z.read("state.json") == b'{"a":1}' and z.read("dir/נתונים.txt").decode("utf-8") == "שלום / hello" and z.read("bin.dat") == bytes([0, 1, 2, 255])
    assert sorted(o["names"]) == sorted(["state.json", "dir/נתונים.txt", "bin.dat"])
