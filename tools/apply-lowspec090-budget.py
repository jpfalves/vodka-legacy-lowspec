#!/usr/bin/env python3
"""Apply the original LowSpec governor to the exact authorized 0.9.0 source only."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

PIN = "e71f45ab581e2a6e4562e3dd4413ee72a29add5b"
BLOB = "c71654f27d3700799a3f97b1c26fd5d5eb1f4995"
REL = Path("crates/larp-gpu/src/cardmem.rs")
POLICY = Path(__file__).resolve().parent.parent / "experiments/lowspec-v2/lowspec_budget.rs"

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def replace_once(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError("Pinned integration anchor mismatch")
    return raw.replace(old, new, 1)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    args = p.parse_args()
    root = args.source.resolve()
    if git(root, "rev-parse", "HEAD") != PIN or git(root, "status", "--porcelain"):
        raise SystemExit("Expected a clean pinned 0.9.0 source worktree")
    dest = root / REL
    raw = dest.read_bytes()
    if blob(raw) != BLOB:
        raw = raw.replace(b"\r\n", b"\n")
    if blob(raw) != BLOB:
        raise SystemExit("Pinned cardmem blob mismatch")
    # Operate on minimal unique anchors; leave original margin and pressure rules intact.
    patched = replace_once(raw, b"mod observed;\n", b"mod observed;\nmod lowspec_budget;\n")
    patched = replace_once(patched, b"capped_budget(system, ASKED.load(Relaxed))", b"""{
        let original = capped_budget(system, ASKED.load(Relaxed));
        if lowspec_budget::enabled() {
            let dedicated = crate::host::host().map_or(0, |h| h.adapter_memory());
            lowspec_budget::limit(original, dedicated)
        } else {
            original
        }
    }""")
    target = root / REL.parent / "cardmem/lowspec_budget.rs"
    if target.exists():
        raise SystemExit("Policy module already exists; refusing to overwrite")
    code = POLICY.read_bytes()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(code)
    dest.write_bytes(patched)
    print(json.dumps({"base": PIN, "original_cardmem": BLOB,
                      "patched_cardmem": blob(patched),
                      "policy_sha256": hashlib.sha256(code).hexdigest(),
                      "mode": "opt-in LARP_LOWSPEC_4G=1", "mesh_integrated": False,
                      "final_v2": False}))
if __name__ == "__main__":
    main()
