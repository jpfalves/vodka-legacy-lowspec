#!/usr/bin/env python3
"""Connect public NoMesh stage conversion and the resulting real MeshEmu ABI.

Only explicit thread-local translation scopes activate it in this stage.
Runtime activation, cache identity, GPU callers and finalization remain gated.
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
HERE = Path(__file__).resolve().parent
EMIT = Path("crates/larp-shader/src/emit")
PINS = {
    "shader.rs": "4437a1788ebc47344bb4473b5ad036cd28511b56",
    "lower.rs": "c1cf1ec1e3ec5abe300a7b797bd94bd88fc64183",
    "mod.rs": "f474fb1ee5c7fba30bed4142cd14a801632ed3af",
}
HUNKS = {
    "shader.rs": {
        2: "2e8dc3f09671f9b1535a84223def89783e309aeeb6b8818440cd54760ee10716",
        4: "e23cb2d1976a9f7ec8b2e10609eceb77c8097abab31f6594b4dbeac09c264de9",
        5: "9e300c3f49fe3aba2dc5b0dfddefce7743b357bd422375871b5b045c82820290",
        14: "5e04f0d781f45c220ee423e77fbdd338d95188ef4c6d3370c7fe35880df90912",
        16: "51e29c27fd21d00580f7dc5e4a1dda5f8c066cb36935b2a85b69f6a5abab196b",
        19: "39a12d771fa7635e7cec65ab64b1db712ac53695bb4bea8c0e64884bf9b039fe",
    },
    "lower.rs": {
        13: "af13ff934bd1dc8dd585d07fd0472f3a716ab7bcb5a6e0c9df6221d8fe22294b",
        14: "a0011b15c41d5af975387d39744f178a4c4c456d816df391247c598447a775e1",
        22: "13f4428e5c0e6758d647eb26ffec3fffc738f92af7f0d7f79bd746b5c720e134",
        23: "ba56ac3067af058033307ad989c9189a4606f3570d7cbde7d3a6c462caa01fe8",
    },
    "mod.rs": {
        6: "08feda63abd8b2419197f83d3cdf105393894fe83942b585bc80f2f329dc1450",
        8: "431c2efb9f57ab24c85aab1d8615e9867842a7bc12a875e57744d42b193857bc",
        14: "1ea3d36c38c928940df932cfdc4e904a3a9ec2a157bbbaf9f964c032fd23042f",
        16: "0dbed4739a22baaddd1680580e6f090cb79191749cab31ad4b7f7dc6d8c056d0",
    },
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def once(raw, old, new):
    assert raw.count(old) == 1, "Unique conversion anchor required"
    return raw.replace(old, new, 1)


def pairs(patch, name):
    prefix = b"diff --git a/crates/larp-shader/src/emit/" + name.encode() + b" b/"
    files = [s for s in re.split(rb"(?m)(?=^diff --git )", patch) if s.startswith(prefix)]
    assert len(files) == 1
    hunks = re.split(rb"(?m)(?=^@@ )", files[0])[1:]
    for pos, expected in HUNKS[name].items():
        h = hunks[pos]
        assert sha(h) == expected
        lines = [l for l in h.splitlines()[1:] if l[:1] in (b" ", b"+", b"-")]
        yield pos, b"\n".join(l[1:] for l in lines if l[:1] != b"+") + b"\n", b"\n".join(l[1:] for l in lines if l[:1] != b"-") + b"\n"


def adapt_shader(raw, patch):
    for pos, old, new in pairs(patch, "shader.rs"):
        if pos == 19:
            # Only the real diagnostic recording and conservative VS
            # eligibility guard, not unrelated heap-optimization tests.
            start = b"#[cfg(test)]\nthread_local! {\n    /// While set"
            assert new.count(start) == 1
            helpers = new[new.index(start):].rstrip(b"\r\n") + b"\n"
            assert b"fn vertex_refusal(" in helpers and b"fn record(" in helpers
            assert raw.count(b"fn vertex_refusal(") == 0
            raw = raw.rstrip(b"\r\n") + b"\n\n" + helpers
        else:
            raw = once(raw, old, new)
    return raw


def adapt_lower(raw, patch):
    # Preserve the native documentation and avoid unrelated test-only
    # cbuffer inspection fields from the public Lowered definition.
    raw = once(raw, b"    pub dxil: Vec<u8>,\n", b"    pub mesh_emu: Option<super::MeshEmu>,\n    pub dxil: Vec<u8>,\n")
    for pos, old, new in pairs(patch, "lower.rs"):
        if pos == 13:
            # Do not alter ordinary 0.9.0 compute shader wave behavior.
            new = once(new, b"            s.wave32_on_64 = !x.native.wave64 && host_wave64_only();\n", b"")
            new = once(new, b"if console_lanes || one_wave && s.lds_dwords > 0 || s.wave32_on_64 {", b"if console_lanes || one_wave && s.lds_dwords > 0 {")
            new = once(new, b"!super::mesh_emulation() && !mesh_fast_translation()", b"!mesh_fast_translation()")
        elif pos == 14:
            # Actual public emulated stage constructor, scoped only until
            # runtime capability/cache and pipeline callers are complete.
            new = once(new, b"super::mesh_emulation() || mesh_fast_translation()", b"mesh_fast_translation()")
            new = once(new, b"wave == 32 && host_wave64_only()", b"wave == 32 && super::host_wave64_only()")
        elif pos == 22:
            new = once(new, b"        #[cfg(test)]\n        let user_rows = self.user_data.map_or_else(Vec::new, |h| self.s.m.cbuffer_rows(h));\n", b"")
        elif pos == 23:
            new = once(new, b"            #[cfg(test)]\n            user_rows,\n", b"")
        raw = once(raw, old, new)
    raw = once(raw, b"            mesh_emu: None,\n            vs: None,\n", b"            mesh_emu,\n            vs,\n")
    return raw


def adapt_mod(raw, patch):
    for _, old, new in pairs(patch, "mod.rs"):
        raw = once(raw, old, new)
    return raw


def apply(raws, patch):
    checked = {}
    for name, raw in raws.items():
        if blob(raw) != PINS[name]:
            raw = raw.replace(b"\r\n", b"\n")
        assert blob(raw) == PINS[name], "Expected previously validated stage blob"
        checked[name] = raw
    return {
        "shader.rs": adapt_shader(checked["shader.rs"], patch),
        "lower.rs": adapt_lower(checked["lower.rs"], patch),
        "mod.rs": adapt_mod(checked["mod.rs"], patch),
    }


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
    raws = {name: (root / EMIT / name).read_bytes() for name in PINS}
    changes = apply(raws, patch)
    for name, data in changes.items():
        (root / EMIT / name).write_bytes(data)
    print(json.dumps({"base": BASE, "legacy_wrapper": LEGACY, "public_overlay_sha256": OVERLAY_SHA,
                      "adapted_files": {name: blob(raw) for name, raw in changes.items()},
                      "scoped_stage_conversion": True, "mesh_result_propagation": True,
                      "runtime_activation": False, "executable_package": False}))


if __name__ == "__main__":
    main()
