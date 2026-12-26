#!/usr/bin/env python3
"""Adapt Legacy's native root-SRV bounded upload padding after the CBV backport.

The pinned originals are verified, and only the public native-path hunks
are used. Promoted-mesh and WARP-only dependencies remain pending.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

PIN = "e71f45ab581e2a6e4562e3dd4413ee72a29add5b"
REFERENCE = "999b5fc01317b5707a6a39b80f1923bd3f9de746"
# Verified result of run 51950989757; the CBV backport is a prerequisite.
CBV_DRAW = "9ea897b156bdbcd8d4072eef23936eca5b6baecd"
DRAW = Path("crates/larp-gpu/src/draw.rs")
PUBLIC = Path(__file__).resolve().parent / "vodka092_candidate"
PATCHES = {
    "promoted-short-srv-upload-bound.patch": "1d1238c4d032921309d0a8b287c745c69c9af1354a44fc904e21db8141a4a979",
    "root-srv-upload-padding.patch": "694c9b9167296f90802178662d1ff5abc15e68e6bb8a98bab8248531042b3d96",
}


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def checked_patch(name):
    raw = (PUBLIC / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PATCHES[name]:
        raise ValueError("Pinned public Legacy patch digest mismatch")
    return raw


def hunks(patch):
    return [
        [line for line in part.splitlines()[1:] if line[:1] in (b" ", b"+", b"-")]
        for part in re.split(rb"\n(?=@@ )", patch)[1:]
    ]


def replace_once(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError("Root-SRV backport anchor is not unique")
    return raw.replace(old, new, 1)


def apply_hunk(raw, lines):
    old = b"\n".join(line[1:] for line in lines if line[:1] != b"+") + b"\n"
    new = b"\n".join(line[1:] for line in lines if line[:1] != b"-") + b"\n"
    return replace_once(raw, old, new)


def adapt(raw, dependency, srv):
    dep = hunks(dependency)
    # The reference also changes promoted constants and contains a WARP test
    # with a host helper missing from this base. Do not silently apply those.
    if len(dep) != 4:
        raise ValueError("Unexpected public upload-bound dependency shape")
    raw = apply_hunk(raw, dep[0])
    draw_only = srv.split(b"\ndiff --git a/crates/larp-gpu/src/host.rs", 1)[0] + b"\n"
    h = hunks(draw_only)
    if len(h) != 3:
        raise ValueError("Unexpected public root-SRV patch shape")
    raw = apply_hunk(raw, h[0])  # bounded padding and pure regression
    raw = apply_hunk(raw, h[1])  # native root_srv, preserving known-block failure
    tests = b"\n".join(line[1:] for line in dep[3] if line[:1] == b"+")
    pure = tests.split(b"    #[cfg(windows)]", 1)[0]
    if b"fn upload_block_bounds_are_half_open_and_ordered()" not in pure:
        raise ValueError("Public upload-bound test missing")
    anchor = b"    #[test]\n    fn promoted_cbv_scratch_expires_on_indirect_epoch_change() {"
    raw = replace_once(raw, anchor, pure + anchor)
    for marker in (b"fn upload_block_left(", b"fn root_srv_upload_padding(",
                   b"fn root_srv_upload_padding_preserves_bias_and_zeros_only_the_tail(",
                   b"fn upload_block_bounds_are_half_open_and_ordered(",
                   b"zero_root_srv_padding(to, bias, copy, need)"):
        if raw.count(marker) != 1:
            raise ValueError("Unexpected native root-SRV coverage")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    root = args.source.resolve()
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                   text=True).strip()
    if head != PIN:
        raise SystemExit("Expected pinned original 0.9.0 source")
    dest = root / DRAW
    raw = dest.read_bytes()
    if blob(raw) != CBV_DRAW:
        raw = raw.replace(b"\r\n", b"\n")
    if blob(raw) != CBV_DRAW:
        raise SystemExit("Verified root-CBV prerequisite digest mismatch")
    adapted = adapt(raw, checked_patch("promoted-short-srv-upload-bound.patch"),
                    checked_patch("root-srv-upload-padding.patch"))
    dest.write_bytes(adapted)
    print(json.dumps({
        "base": PIN, "legacy_wrapper": REFERENCE,
        "previous_draw": CBV_DRAW, "adapted_draw": blob(adapted),
        "public_patch_sha256": PATCHES,
        "native_root_srv_adapted": True, "promoted_srv_adapted": False,
        "warp_test_adapted": False, "mesh_integrated": False, "final_v2": False,
    }))


if __name__ == "__main__":
    main()
