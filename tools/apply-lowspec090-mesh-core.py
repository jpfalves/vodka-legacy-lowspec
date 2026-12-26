#!/usr/bin/env python3
"""Apply the verified public NoMesh emitters and route their actual call sites.

The core compute/index/vertex operations are staged together with their
inputs, output dispatch, prologue and state. The 0.9.0 constructor keeps
the emulation state disabled until stage conversion and result propagation
are integrated; this is an actual lowering implementation, not a fake
fallback or runtime-ready mesh emulation.
"""
import argparse
import gzip
import hashlib
import json
import re
import subprocess
from pathlib import Path

BASE = "e71f45ab581e2a6e4562e3dd4413ee72a29add5b"
LEGACY = "999b5fc01317b5707a6a39b80f1923bd3f9de746"
OVERLAY_SHA = "12544aea7f655f6275cbeb43bd6f0dc24921d2be5f392efe9a0864956c21181c"
PATCH_SHA = "8c42606e4a0e7fd97db903914c4a2d73bed21c91eb654d3b8866f75d8fbeb1e8"
LOWER = "crates/larp-shader/src/emit/lower.rs"
PIN = "5160a1101490921e2e0a14e11652a3cd87e75018"
HERE = Path(__file__).resolve().parent
HUNKS = {
    20: "86c6864be73cf904674bcea5f80ababb6f8a8f1f020e47726b53e8a814c4faa2",
    21: "e649e20adc2a445db61aa9566da9d2f3a3982a321166b2d9dec4cc570e5d82bc",
    24: "a0d58ee8b78aa4b2e90f12ac0c310299c0d196928666428660dc4e757360b1ea",
    34: "c63ccd8d681ba9de05eabec0f7c5105c8b3a6896cb1ec513cff209eb2fe8ef90",
    35: "dc1929bdf80d052c3f8bce43d61e9ca6446e78fcfd07e5722a8ec9fb4932e2ea",
    36: "107c52fa9d645d9eb4e7f2a71b0de43f9336f7255c31c52c71f77e188f156066",
    37: "ed9af4b94f09bb98086e74261587afa0c27c3c9b0304ae309c63079c78e3a026",
    39: "51fae1d618bc81a28efdd24808d5510b4ded6fe1332a94b938e5144d322161b5",
    43: "2d7a2ece1759a9f529ff961a512762157bc717270f1a7e72f60871d3a6db2adc",
    46: "ac74cee51a8ccaab024559e2819baad772764fa17ec9f88b44ca547ad974161a",
    56: "9901beee74fbaae607766c39d1bc89f491da21da2bc288a52a3725d97e64c8e4",
    58: "55a25dbe656e64066cfe6a42d5a3160d035b57f27fe3f135427a41b4c8c29fca",
    59: "bc2bdab9d7888d10caf2e8479560ec95de718cb1f2798e0753181240c229c31a",
    60: "ce064b2f53d7c5cbc3536fbddd181e0802e1f7eba1d514427c4de50c558d80f8",
    61: "b65fe714930b4b827d48715e77b39d1521ba7ae10800a9d0be9b0c0b34d80591",
    62: "84402bf4a6fa1824edd9f3d80de1b242fdb74eb0b0714205e9b687a8e36a3239",
    64: "5b8cf7c86668305af0f308ef67f3c73fe4f2078798c0cedc43316e8cdbaed200",
    65: "6862d4c723381bf0af1f6632338b6401d11afcd2a0686f7dcf9528d71968fc2a",
}
# The original 0.9.0 lacks the upstream rr-raw comments immediately
# preceding these locations. Match the stable field/constructor anchors.
FIELDS = b"    s: Shader,\n    x: &'a Parts<'a>,\n    shared: &'a Shared,\n    bad: &'a HashMap<Value, Why>,\n"
FIELD_STATE = b"    s: Shader,\n    mesh_emu: Option<MeshEmuState>,\n    vs: Option<VsState>,\n    x: &'a Parts<'a>,\n    shared: &'a Shared,\n    bad: &'a HashMap<Value, Why>,\n"
INIT = b"            s,\n            x,\n            shared,\n            bad,\n"
INIT_STATE = b"            s,\n            mesh_emu: None,\n            vs: None,\n            x,\n            shared,\n            bad,\n"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def once(raw, old, new):
    assert raw.count(old) == 1, "Unique core lowering anchor required"
    return raw.replace(old, new, 1)


def pairs(patch):
    prefix = b"diff --git a/" + LOWER.encode() + b" b/"
    files = [s for s in re.split(rb"(?m)(?=^diff --git )", patch) if s.startswith(prefix)]
    assert len(files) == 1
    hunks = re.split(rb"(?m)(?=^@@ )", files[0])[1:]
    for pos, expected in HUNKS.items():
        h = hunks[pos]
        assert sha(h) == expected, "Mismatch in selected public lowering hunk"
        lines = [l for l in h.splitlines()[1:] if l[:1] in (b" ", b"+", b"-")]
        old = b"\n".join(l[1:] for l in lines if l[:1] != b"+") + b"\n"
        new = b"\n".join(l[1:] for l in lines if l[:1] != b"-") + b"\n"
        yield old, new


def apply(raw, patch):
    if blob(raw) != PIN:
        raw = raw.replace(b"\r\n", b"\n")
    assert blob(raw) == PIN, "Expected scope-stage native lowerer"
    raw = once(raw, FIELDS, FIELD_STATE)
    raw = once(raw, INIT, INIT_STATE)
    for old, new in pairs(patch):
        raw = once(raw, old, new)
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    root = args.source.resolve()
    assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == BASE
    packed = b"".join((HERE / "vodka092_candidate" / f"legacy-overlay.patch.gz.{i:02}").read_bytes()
                      for i in range(13))
    assert sha(packed) == OVERLAY_SHA
    patch = gzip.decompress(packed)
    assert sha(patch) == PATCH_SHA
    path = root / LOWER
    result = apply(path.read_bytes(), patch)
    path.write_bytes(result)
    print(json.dumps({"base": BASE, "legacy_wrapper": LEGACY, "public_overlay_sha256": OVERLAY_SHA,
                      "hunks_applied": len(HUNKS), "lowerer_blob": blob(result),
                      "core_emitters_staged": True, "stage_conversion_integrated": False,
                      "result_propagation_integrated": False, "executable_package": False}))


if __name__ == "__main__":
    main()
