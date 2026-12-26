#!/usr/bin/env python3
"""Backport the Legacy root-CBV bound fix to the exact original 0.9.0 native path.

The mesh-emulation caller does not exist on this base; it remains a pending
integration dependency. Never export the private source or a reconstructed diff.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

PIN = "e71f45ab581e2a6e4562e3dd4413ee72a29add5b"
DRAW_BLOB = "f13dd236c3767203d1406794c13f58f05ef90c9a"
REFERENCE = "999b5fc01317b5707a6a39b80f1923bd3f9de746"
PATCH_SHA256 = "e389e5ee2b6602c7ea73014044c3131e5e2cd79f36c1b19d022c13865b0f1be7"
PATCH = Path(__file__).resolve().parent / "vodka092_candidate/root-cbv-bounded-tail.patch"
DRAW = Path("crates/larp-gpu/src/draw.rs")


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def replace_once(raw, before, after):
    if raw.count(before) != 1:
        raise ValueError("Root-CBV backport anchor is not unique")
    return raw.replace(before, after, 1)


def adapt(raw, patch):
    hunks = [
        [line for line in part.splitlines()[1:] if line[:1] in (b" ", b"+", b"-")]
        for part in re.split(rb"\n(?=@@ )", patch)[1:]
    ]
    if len(hunks) != 5:
        raise ValueError("Unexpected pinned patch hunk count")
    # Exact public hunks: span calculation/test, bounded root_view,
    # and upload-block-aware root_cbv_gpu helper.
    for i in (0, 1, 3):
        lines = hunks[i]
        old = b"\n".join(line[1:] for line in lines if line[:1] != b"+") + b"\n"
        new = b"\n".join(line[1:] for line in lines if line[:1] != b"-") + b"\n"
        raw = replace_once(raw, old, new)

    # The original native caller has a different existing null-view fallback.
    # Replace only the outer fast path; preserve its original match arms.
    removed = [line[1:] for line in hunks[2] if line[:1] == b"-"]
    boundary = next(i for i, line in enumerate(removed)
                    if b"None => match root_view(" in line)
    prefix = b"\n".join(removed[:boundary + 1]) + b"\n"
    suffix = b"                        },\n                    };\n"
    if raw.count(prefix) != 1:
        raise ValueError("Native root-CBV caller anchor is not unique")
    start = raw.index(prefix)
    end = raw.index(suffix, start + len(prefix))
    arms = raw[start + len(prefix):end]
    if not all(token in arms for token in
               (b"Ok(Some(gpu)) => gpu", b"Ok(None) =>", b"Err(_) => return false")):
        raise ValueError("Original root-CBV fallback structure changed")
    native = (b"                    let gpu = match self.root_cbv_gpu(list, address, size) {\n"
              + re.sub(rb"(?m)^    ", b"", arms)
              + b"                    };\n")
    raw = raw[:start] + native + raw[end + len(suffix):]
    if (raw.count(b"fn root_cbv_span(") != 1
            or raw.count(b"fn root_cbv_gpu(") != 1
            or raw.count(b"self.root_cbv_gpu(list, address, size)") != 1
            or raw.count(b"root_view(list, &mut self.memo, address, size)") != 1):
        raise ValueError("Unexpected adapted root-CBV call coverage")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    root = args.source.resolve()
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                   text=True).strip()
    if head != PIN:
        raise SystemExit("Expected the pinned original 0.9.0 source")
    patch = PATCH.read_bytes()
    if hashlib.sha256(patch).hexdigest() != PATCH_SHA256:
        raise SystemExit("Public Legacy patch digest mismatch")
    target = root / DRAW
    raw = target.read_bytes()
    if blob(raw) != DRAW_BLOB:
        raw = raw.replace(b"\r\n", b"\n")
    if blob(raw) != DRAW_BLOB:
        raise SystemExit("Pinned original draw blob mismatch")
    adapted = adapt(raw, patch)
    target.write_bytes(adapted)
    print(json.dumps({
        "base": PIN, "legacy_wrapper": REFERENCE,
        "legacy_patch_sha256": PATCH_SHA256,
        "original_draw": DRAW_BLOB, "adapted_draw": blob(adapted),
        "scope": "native root-CBV bounds and aligned initialized upload tail",
        "native_root_cbv_adapted": True, "mesh_root_cbv_adapted": False,
        "final_v2": False,
    }))


if __name__ == "__main__":
    main()
