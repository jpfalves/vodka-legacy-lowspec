#!/usr/bin/env python3
"""Backport public Legacy promoted-root zero-resource failure and bounded SRV.

Apply only exact, uniquely matched public hunks to the verified root-CBV/SRV
candidate. This does not integrate the absent mesh-emulation caller or WARP
host fixtures and never exports the authorized private source.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

PIN = "e71f45ab581e2a6e4562e3dd4413ee72a29add5b"
REFERENCE = "999b5fc01317b5707a6a39b80f1923bd3f9de746"
# Verified root-SRV adaptation from CI 51957627347.
SRV_DRAW = "8524d02790c7ea72fcec386362a5acdeade307d3"
DRAW = Path("crates/larp-gpu/src/draw.rs")
PUBLIC = Path(__file__).resolve().parent / "vodka092_candidate"
PATCHES = {
    "promoted-root-zero-fail-closed.patch": "e026923f6e796960df44bad2f4e3aa8ce123036ae983cf5ac3447226c4dfa546",
    "promoted-short-srv-upload-bound.patch": "1d1238c4d032921309d0a8b287c745c69c9af1354a44fc904e21db8141a4a979",
}


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def read_patch(name):
    raw = (PUBLIC / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PATCHES[name]:
        raise ValueError("Pinned public promoted-root patch digest mismatch")
    return raw


def hunks(patch):
    return [
        [line for line in part.splitlines()[1:] if line[:1] in (b" ", b"+", b"-")]
        for part in re.split(rb"\n(?=@@ )", patch)[1:]
    ]


def apply_hunk(raw, lines):
    before = b"\n".join(line[1:] for line in lines if line[:1] != b"+") + b"\n"
    after = b"\n".join(line[1:] for line in lines if line[:1] != b"-") + b"\n"
    if raw.count(before) != 1:
        raise ValueError("Promoted-root exact hunk anchor is not unique")
    return raw.replace(before, after, 1)


def adapt(raw, fail_closed, short_srv):
    zero = hunks(fail_closed)
    if len(zero) != 21:
        raise ValueError("Unexpected public fail-closed patch shape")
    for hunk in zero:
        raw = apply_hunk(raw, hunk)

    short = hunks(short_srv)
    if len(short) != 4:
        raise ValueError("Unexpected public short-SRV patch shape")
    # Hunk 0 (half-open upload bounds) and the pure part of hunk 3
    # already entered in the native root-SRV stage. Adapt only the
    # promoted constant copy length and allocation-failure behavior;
    # the original WARP regression needs an unavailable host helper.
    for index in (1, 2):
        raw = apply_hunk(raw, short[index])
    markers = (
        b"fn promoted_zero_va(",
        b"fn missing_zero_resource_refuses_root_binding_and_retries_without_cache(",
        b"fn upload_block_left(",
        b"fn root_srv_upload_padding(",
    )
    if any(raw.count(marker) != 1 for marker in markers):
        raise ValueError("Unexpected promoted-root function/test coverage")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    root = parser.parse_args().source.resolve()
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                   text=True).strip()
    if head != PIN:
        raise SystemExit("Expected pinned original 0.9.0 source")
    dest = root / DRAW
    raw = dest.read_bytes()
    if blob(raw) != SRV_DRAW:
        raw = raw.replace(b"\r\n", b"\n")
    if blob(raw) != SRV_DRAW:
        raise SystemExit("Verified native root-SRV prerequisite digest mismatch")
    adapted = adapt(raw, read_patch("promoted-root-zero-fail-closed.patch"),
                    read_patch("promoted-short-srv-upload-bound.patch"))
    dest.write_bytes(adapted)
    print(json.dumps({
        "base": PIN, "legacy_wrapper": REFERENCE,
        "previous_draw": SRV_DRAW, "adapted_draw": blob(adapted),
        "public_patch_sha256": PATCHES,
        "promoted_zero_fail_closed_adapted": True,
        "promoted_short_srv_adapted": True, "warp_test_adapted": False,
        "mesh_integrated": False, "final_v2": False,
    }))


if __name__ == "__main__":
    main()
