#!/usr/bin/env python3
"""Integrate the shader-side NoMesh binding ABI and observed shader dependencies.

The initial public overlay and final public archive are independently pinned.
All modifications to original 0.9.0 files are exact one-time hunks or narrow
insertions. This is a compiler-integration stage, not a functional renderer.
"""
import argparse
import gzip
import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path

BASE = "e71f45ab581e2a6e4562e3dd4413ee72a29add5b"
LEGACY = "999b5fc01317b5707a6a39b80f1923bd3f9de746"
ARCHIVE_SHA = "e89ff4acd5aa9f2ef1ec01fa97a94baba40411dbb10c20211395bb3898006fc4"
OVERLAY_SHA = "12544aea7f655f6275cbeb43bd6f0dc24921d2be5f392efe9a0864956c21181c"
PATCH_SHA = "8c42606e4a0e7fd97db903914c4a2d73bed21c91eb654d3b8866f75d8fbeb1e8"
PATCH_DIR = Path(__file__).resolve().parent / "vodka092_candidate"
EMIT = Path("crates/larp-shader/src/emit")
PINS = {
    "shader.rs": "4be8416996647045bb01e9346b5e3b28a8b976a0",
    "mod.rs": "758ba83dba46b018c6f05c92cf9e7a58897dc0f4",
    "lower.rs": "86d724b4ab5d8f498ad77fd84e7b7c30476262c8",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def read_original(root, name):
    raw = (root / EMIT / name).read_bytes()
    if blob(raw) != PINS[name]:
        raw = raw.replace(b"\r\n", b"\n")
    if blob(raw) != PINS[name]:
        raise ValueError("Pinned original shader file mismatch")
    return raw


def once(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError("Shader ABI insertion anchor not unique")
    return raw.replace(old, new, 1)


def file_hunks(patch, name):
    prefix = b"diff --git a/" + str(EMIT / name).replace("\\", "/").encode() + b" b/"
    files = [part for part in re.split(rb"(?m)(?=^diff --git )", patch)
             if part.startswith(prefix)]
    if len(files) != 1:
        raise ValueError("Public shader overlay path not unique")
    return re.split(rb"(?m)(?=^@@ )", files[0])[1:]


def apply_hunk(raw, hunk):
    lines = [line for line in hunk.splitlines()[1:] if line[:1] in (b" ", b"+", b"-")]
    before = b"\n".join(line[1:] for line in lines if line[:1] != b"+") + b"\n"
    after = b"\n".join(line[1:] for line in lines if line[:1] != b"-") + b"\n"
    return once(raw, before, after)


def additions(hunk):
    return b"\n".join(line[1:] for line in hunk.splitlines()[1:] if line[:1] == b"+") + b"\n"


def unique_hunk(hunks, needle):
    chosen = [h for h in hunks if needle in h]
    if len(chosen) != 1:
        raise ValueError("Public shader overlay hunk not unique")
    return chosen[0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--legacy-zip", type=Path, required=True)
    a = p.parse_args()
    root = a.source.resolve()
    if subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() != BASE:
        raise SystemExit("Expected pinned authorized original")
    compressed = b"".join((PATCH_DIR / f"legacy-overlay.patch.gz.{i:02}").read_bytes() for i in range(13))
    if sha(compressed) != OVERLAY_SHA:
        raise SystemExit("Public overlay SHA256 mismatch")
    patch = gzip.decompress(compressed)
    if sha(patch) != PATCH_SHA:
        raise SystemExit("Decompressed public overlay SHA256 mismatch")
    archive = a.legacy_zip.read_bytes()
    if sha(archive) != ARCHIVE_SHA:
        raise SystemExit("Final public archive SHA256 mismatch")

    raw = read_original(root, "shader.rs")
    all_hunks = file_hunks(patch, "shader.rs")
    # Binding-space ID, state/defaults, all five mesh resource handles, and
    # all matching DXIL resource metadata + Binding declarations as one ABI.
    # The separate heap-first-lane optimization is intentionally not applied.
    for marker in (
        b"@@ -21,6 +21,9",
        b"@@ -416,11 +419,22",
        b"@@ -511,10 +529,18",
        b"@@ -676,6 +827,109",
        b"@@ -1105,6 +1401,11",
        b"@@ -1155,11 +1456,34",
        b"@@ -1248,10 +1572,21",
        b"@@ -1338,6 +1673,52",
    ):
        raw = apply_hunk(raw, unique_hunk(all_hunks, marker))
    for symbol in (b"pub const MESH_EMU_SPACE: u32 = 3;", b"fn emu_srv_handle(",
                   b"fn emu_srv1_handle(", b"fn emu_uav_handle(",
                   b"fn emu_uav1_handle(", b"fn emu_cbv_handle("):
        if raw.count(symbol) != 1:
            raise ValueError("Mesh resource handle ABI incomplete")

    # The public GS/unpack stage uses these semantic names. Keep them
    # identical to the reference; pixel-lower callers are not enabled yet.
    lower = read_original(root, "lower.rs")
    sem = additions(unique_hunk(file_hunks(patch, "lower.rs"), b"+pub const EMULATED_BARYCENTRICS:"))
    constants = b"\n".join(line for line in sem.splitlines()
                          if line.startswith((b"pub const EMULATED_BARYCENTRICS:", b"pub const EMULATED_CORNER:"))) + b"\n\n"
    if constants.count(b"pub const ") != 2:
        raise ValueError("Unexpected barycentric semantic count")
    anchor = b"/// Whether lowering uses the forms for an adapter limited to 32 lanes.\n"
    lower = once(lower, anchor, constants + anchor)

    mod = read_original(root, "mod.rs")
    win = additions(unique_hunk(file_hunks(patch, "mod.rs"), b"+fn on_wine()"))
    wine = re.search(rb"(?ms)^fn on_wine\(\) -> bool \{.*?^\}\n", win)
    if wine is None:
        raise ValueError("Public Wine detection function missing")
    loop = b"pub const DEFAULT_LOOP_LIMIT: u32 = lower::LOOP_LIMIT;\n"
    mod = once(mod, loop, loop + b"\n" + wine.group(0))
    mod = once(mod, b"mod container;\n",
               b"mod container;\nmod bary_gs;\npub use bary_gs::{barycentric_gs, mesh_position_guard_gs, reads_emulated_barycentrics};\n")

    with zipfile.ZipFile(a.legacy_zip) as z:
        paths = z.namelist()
        path = str(EMIT / "bary_gs.rs").replace("\\", "/")
        matches = [name for name in paths if name.endswith("/" + path) or name == path]
        if len(matches) != 1:
            raise ValueError("Unique final public barycentric geometry module missing")
        bary = z.read(matches[0])
        if any(s not in bary for s in (b"fn barycentric_gs(", b"fn mesh_position_guard_gs(", b"fn reads_emulated_barycentrics(")):
            raise ValueError("Public barycentric GS interface mismatch")
    if (root / EMIT / "bary_gs.rs").exists():
        raise ValueError("Unexpected existing barycentric GS")
    for name, data in (("shader.rs", raw), ("lower.rs", lower), ("mod.rs", mod), ("bary_gs.rs", bary)):
        (root / EMIT / name).write_bytes(data)
    print(json.dumps({
        "base": BASE, "legacy_wrapper": LEGACY, "public_archive_sha256": ARCHIVE_SHA,
        "public_overlay_sha256": OVERLAY_SHA, "shader_binding_space": 3,
        "adapted_files": {name: blob(data) for name, data in
                          (("shader.rs", raw), ("lower.rs", lower), ("mod.rs", mod), ("bary_gs.rs", bary))},
        "resource_handles": ["u0", "u1", "t0", "t1", "b0"],
        "shader_abi_staged": True, "pixel_lowering_integrated": False,
        "mesh_callers_integrated": False, "executable_package": False,
    }))


if __name__ == "__main__":
    main()
