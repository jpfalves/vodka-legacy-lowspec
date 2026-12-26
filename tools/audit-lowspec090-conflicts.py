#!/usr/bin/env python3
"""Compare merge conflicts with a pinned public Legacy source release without exporting source."""
import argparse, collections, hashlib, json, subprocess, zipfile
from pathlib import Path

SHA = "e89ff4acd5aa9f2ef1ec01fa97a94baba40411dbb10c20211395bb3898006fc4"
LEGACY_REFERENCE = "999b5fc01317b5707a6a39b80f1923bd3f9de746"
def group(path):
    if path.startswith("launcher/"): return "launcher"
    if path.startswith("crates/larp-gpu/"): return "gpu"
    if path.startswith("crates/larp-shader/"): return "shader"
    return "other"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--legacy-zip", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    a = p.parse_args()
    digest = hashlib.sha256(a.legacy_zip.read_bytes()).hexdigest()
    if digest != SHA:
        raise SystemExit("Legacy public archive digest mismatch")
    index = subprocess.check_output(["git", "-C", str(a.candidate), "ls-files", "-u", "-z"])
    stages = collections.defaultdict(dict)
    for row in index.split(b"\0"):
        if not row: continue
        meta, name = row.split(b"\t", 1)
        mode, oid, stage = meta.decode("ascii").split()
        stages[name.decode("utf-8")][stage] = oid
    with zipfile.ZipFile(a.legacy_zip) as z:
        names = set(z.namelist())
        anchor = "crates/larp-gpu/src/lib.rs"
        roots = [n[:-len(anchor)] for n in names if n.endswith(anchor)]
        if len(roots) != 1:
            raise SystemExit("Could not identify unique Legacy archive root")
        root = roots[0]
        if root + "Cargo.toml" not in names:
            raise SystemExit("Archive lacks expected workspace manifest")
        result = []
        for name, sides in sorted(stages.items()):
            item = root + name
            oid = None
            if item in names:
                raw = z.read(item)
                oid = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
            matches = [s for s, value in sides.items() if value == oid]
            result.append({"path": name, "area": group(name), "legacy092a_present": oid is not None,
                           "matching_merge_stages": matches, "resolution": "manual_review_required"})
    report = {"legacy_release_commit": LEGACY_REFERENCE, "legacy_source_zip_sha256": digest,
              "conflict_paths": len(result), "groups": dict(collections.Counter(r["area"] for r in result)),
              "review": result, "resolved": 0, "build_ready": False}
    a.report.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="review"}, indent=2))
if __name__ == "__main__":
    main()
