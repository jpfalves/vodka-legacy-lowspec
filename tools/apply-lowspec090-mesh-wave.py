#!/usr/bin/env python3
"""Stage the physical-wave prerequisite for the real NoMesh shader selection."""
import argparse
import gzip
import hashlib
import json
import subprocess
from pathlib import Path

BASE = "e71f45ab581e2a6e4562e3dd4413ee72a29add5b"
LEGACY = "999b5fc01317b5707a6a39b80f1923bd3f9de746"
HOST = "crates/larp-gpu/src/host.rs"
EMIT = "crates/larp-shader/src/emit/mod.rs"
MODULE = "crates/larp-shader/src/emit/mesh_wave.rs"
PINS = {
    HOST: "6ee77af77d153a8c88f37386aa533c083a37126e",
    EMIT: "46e3d5a7852801be191420df7e56f4b3eed6342e",
}
HERE = Path(__file__).resolve().parent
PUBLIC_GZIP = "12544aea7f655f6275cbeb43bd6f0dc24921d2be5f392efe9a0864956c21181c"
PUBLIC_PATCH = "8c42606e4a0e7fd97db903914c4a2d73bed21c91eb654d3b8866f75d8fbeb1e8"


def blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


class StageError(Exception):
    """Only fixed identifiers are allowed in the sanitized receipt."""


def require(condition, code):
    if not condition:
        raise StageError(code)


def read_pinned(root, path):
    raw = (root / path).read_bytes()
    # Windows checkout may set core.autocrlf. Normalize only if that
    # recovers the exact pinned Git blob, never accept an arbitrary edit.
    if blob(raw) != PINS[path]:
        raw = raw.replace(b"\r\n", b"\n")
    require(blob(raw) == PINS[path], "host_blob_mismatch" if path == HOST else "emit_blob_mismatch")
    return raw


def once(data, old, new):
    require(data.count(old) == 1, "native_anchor_mismatch")
    return data.replace(old, new, 1)


GETTER = b"pub(crate) fn host_if_initialized() -> Option<&'static Host> {\n    HOST.get().and_then(|h| h.as_ref().ok())\n}\n\n"
HOST_ANCHOR = b"/// The host GPU, created on first use. Optional hooks can probe this.\n"
WAVE_ANCHOR = b"        if let Some(max) = wave {\n"
WAVE_CALL = b"            larp_shader::emit::set_host_physical_wave_range(o1.WaveLaneCountMin, max);\n"
EMIT_APPEND = b"""
mod mesh_wave;
pub use mesh_wave::host_wave64_only;

/// Record queried physical bounds without changing the translation wave override.
pub fn set_host_physical_wave_range(min: u32, max: u32) {
    mesh_wave::set_physical_wave_range(min, max);
    key::settings_changed();
}
"""


def apply(root, rust):
    host = read_pinned(root, HOST)
    emit = read_pinned(root, EMIT)
    require(not ((root / MODULE).exists() or b"host_if_initialized" in host or b"set_host_physical_wave_range" in host or b"mod mesh_wave;" in emit),
            "already_staged")
    host = once(host, HOST_ANCHOR, GETTER + HOST_ANCHOR)
    host = once(host, WAVE_ANCHOR, WAVE_ANCHOR + WAVE_CALL)
    emit = emit.rstrip(b"\r\n") + b"\n" + EMIT_APPEND
    changes = {HOST: host, EMIT: emit, MODULE: rust}
    for path, data in changes.items():
        (root / path).write_bytes(data)
    return {path: blob(data) for path, data in changes.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    root = args.source.resolve()
    require(subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == BASE, "base_head_mismatch")
    parts = [HERE / "vodka092_candidate" / f"legacy-overlay.patch.gz.{i:02}" for i in range(13)]
    require(all(p.is_file() for p in parts), "public_overlay_parts_missing")
    packed = b"".join(p.read_bytes() for p in parts)
    require(hashlib.sha256(packed).hexdigest() == PUBLIC_GZIP, "public_overlay_digest_mismatch")
    patch = gzip.decompress(packed)
    require(hashlib.sha256(patch).hexdigest() == PUBLIC_PATCH, "public_patch_digest_mismatch")
    require(b"+fn fixed_wave64(min: u32, max: u32) -> bool {\n+    min == 64 && max == 64\n }" in patch, "public_wave_predicate_mismatch")
    require(b"+pub(crate) fn host_if_initialized() -> Option<&'static Host> {\n+    HOST.get().and_then(|h| h.as_ref().ok())\n+}" in patch, "public_host_getter_mismatch")
    rust = (HERE / "lowspec090-mesh-wave.rs").read_bytes().replace(b"\r\n", b"\n")
    require(b"fn fixed_wave64(min: u32, max: u32) -> bool {\n    min == 64 && max == 64\n}" in rust, "wave_module_predicate_mismatch")
    result = apply(root, rust)
    print(json.dumps({"base": BASE, "legacy_wrapper": LEGACY, "public_overlay_sha256": PUBLIC_GZIP,
                      "physical_wave_staged": True, "adapted_files": result,
                      "translation_override_changed": False, "executable_package": False}))


if __name__ == "__main__":
    try:
        main()
    except StageError as err:
        print(json.dumps({"physical_wave_staged": False, "code": str(err)}))
        raise SystemExit(1)
    except (OSError, subprocess.SubprocessError, ValueError):
        # Do not expose private paths, source, traceback or stderr.
        print(json.dumps({"physical_wave_staged": False, "code": "stage_io_or_value_error"}))
        raise SystemExit(1)
