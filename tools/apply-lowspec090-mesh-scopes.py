#!/usr/bin/env python3
"""Integrate the real NoMesh translation scope and packing primitives.

The public overlay hunk supplies the scoped compute/index/vertex decisions,
RAII restoration and layout state. It does not yet wire the lowerer's exports
or activate NoMesh at runtime; those must follow with the real callers.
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
HUNK_SHA = "e6b62907da94c47ef7ab428d9e2cf66b15396103e1a17c244ddb9e56176001d5"
LOWER = "crates/larp-shader/src/emit/lower.rs"
PIN = "b01a7a9a0a64c87db8599cf1c070e0df3609f0c5"
HERE = Path(__file__).resolve().parent

# Regression is in the real lowerer, not a stand-in for mesh shader lowering.
REGRESSION = b"""
#[test]
fn mesh_scope_restoration_after_unwind() {
    assert!(!mesh_fast_translation());
    with_mesh_index_only(|| {
        assert!(MESH_INDEX_ONLY.get());
        assert!(mesh_fast_translation());
        let failed = std::panic::catch_unwind(|| {
            with_mesh_fused_index(|| {
                assert!(MESH_FUSED_INDEX.get());
                assert!(MESH_VS_INDEXED.get());
                with_mesh_depth_pack(|| {
                    assert!(MESH_DEPTH_PACK.get());
                    panic!("intentional scope restoration test");
                });
            });
        });
        assert!(failed.is_err());
        assert!(!MESH_FUSED_INDEX.get());
        assert!(!MESH_VS_INDEXED.get());
        assert!(!MESH_DEPTH_PACK.get());
        assert!(MESH_INDEX_ONLY.get());
        assert!(mesh_fast_translation());
    });
    assert!(!MESH_INDEX_ONLY.get());
    assert!(!mesh_fast_translation());
    assert_eq!(with_mesh_depth_pack(|| mesh_fast_translation()), true);
    assert!(!mesh_fast_translation());
}
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def hunk_pair(patch):
    prefix = b"diff --git a/" + LOWER.encode() + b" b/"
    sections = [s for s in re.split(rb"(?m)(?=^diff --git )", patch) if s.startswith(prefix)]
    assert len(sections) == 1
    matches = [h for h in re.split(rb"(?m)(?=^@@ )", sections[0])[1:]
               if b"+pub(super) fn with_mesh_index_only" in h]
    assert len(matches) == 1 and sha(matches[0]) == HUNK_SHA
    parts = [l for l in matches[0].splitlines()[1:] if l[:1] in (b" ", b"+", b"-")]
    before = b"\n".join(l[1:] for l in parts if l[:1] != b"+") + b"\n"
    after = b"\n".join(l[1:] for l in parts if l[:1] != b"-") + b"\n"
    return before, after


def apply(raw, patch):
    if blob(raw) != PIN:
        raw = raw.replace(b"\r\n", b"\n")
    assert blob(raw) == PIN, "Expected shader-ABI-stage lowerer"
    before, after = hunk_pair(patch)
    assert raw.count(before) == 1 and b"fn mesh_fast_translation(" not in raw
    assert b"fn mesh_scope_restoration_after_unwind(" not in raw
    return raw.replace(before, after, 1).rstrip(b"\r\n") + b"\n" + REGRESSION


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
                      "hunk_sha256": HUNK_SHA, "lowerer_blob": blob(result),
                      "scopes_staged": True, "runtime_mesh_lowering_integrated": False,
                      "executable_package": False}))


if __name__ == "__main__":
    main()
