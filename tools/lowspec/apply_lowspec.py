"""Apply the opt-in LowSpec policies to the verified, generated Vodka 0.7.6 tree."""
import argparse
import hashlib
import json
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE_TREE = "afb2758358de1e55bb12284484bfd3d0a811c8c9"
CARD = "crates/larp-gpu/src/cardmem.rs"
HOST = "crates/larp-gpu/src/host.rs"
MESH = "crates/larp-gpu/src/mesh_emu.rs"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise ValueError(f"{label}: expected exactly one source anchor, found {count}")
    return text.replace(old, new, 1)


CARD_OLD = """    pub(crate) fn target(&self) -> u64 {
        self.budget.saturating_sub((self.budget / 32).max(MARGIN_LEAST))
    }"""
CARD_NEW = """    pub(crate) fn target(&self) -> u64 {
        self.budget.saturating_sub(lowspec_margin_for(self.budget, lowspec_memory_enabled()))
    }"""

CARD_POLICY = """
// LowSpec OBJ-01. This is an earlier soft pressure target, not a hard
// allocation cap. Keep the original pressure hysteresis, residency,
// fence and resource-lifetime rules. Unknown/tiny or larger budgets
// retain the upstream target even when the experiment is enabled.
fn lowspec_memory_enabled() -> bool {
    static ON: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *ON.get_or_init(|| {
        let enabled = std::env::var("LARP_LOWSPEC_MEMORY")
            .or_else(|_| std::env::var("LARP_LOWSPEC_4GB"))
            .is_ok_and(|v| v == "1");
        if enabled {
            tracing::info!("LowSpec OBJ-01 memory policy enabled for 1-4 GiB budgets");
        }
        enabled
    })
}

pub(crate) fn lowspec_memory_active(budget: u64) -> bool {
    lowspec_memory_enabled() && ((1 << 30)..=(4 << 30)).contains(&budget)
}

fn lowspec_margin_for(budget: u64, enabled: bool) -> u64 {
    let baseline = (budget / 32).max(MARGIN_LEAST);
    if enabled && ((1 << 30)..=(4 << 30)).contains(&budget) {
        baseline.max((budget / 10).min(320 << 20))
    } else {
        baseline
    }
}

// Only escalate an existing high non-local pressure sample if the
// local budget is also pressured. The callers still reclaim only
// completed/idle resources through their existing safety checks.
pub(crate) fn lowspec_shared_trim_for(shared: u64, local: bool, active: bool) -> bool {
    shared >= 2 || (active && local && shared >= 1)
}

#[test]
fn lowspec_memory_margin_is_bounded_and_opt_in() {
    let mib = 1_u64 << 20;
    for budget in [0, 512 * mib, 4096 * mib + 1, 8192 * mib] {
        assert_eq!(lowspec_margin_for(budget, true), (budget / 32).max(MARGIN_LEAST));
    }
    for budget in [1024 * mib, 2048 * mib, 3379 * mib, 4096 * mib] {
        let base = lowspec_margin_for(budget, false);
        let low = lowspec_margin_for(budget, true);
        assert!(low >= base && low <= 320 * mib && low < budget);
    }
    assert_eq!(lowspec_margin_for(3379 * mib, true), 320 * mib);
    assert_eq!(lowspec_margin_for(3379 * mib, false), 160 * mib);
}

#[test]
fn lowspec_shared_trim_requires_combined_pressure() {
    for active in [false, true] {
        for local in [false, true] {
            assert!(!lowspec_shared_trim_for(0, local, active));
            assert_eq!(lowspec_shared_trim_for(1, local, active), local && active);
            assert!(lowspec_shared_trim_for(2, local, active));
        }
    }
}
"""

HOST_OLD = """    let card_pressure = crate::cardmem::figures().is_some_and(|f| f.used >= f.target());
    let shared_pressure = crate::cardmem::shared_pressure() >= 2;"""
HOST_NEW = """    // Reuse this sweep's card sample; never reclaim live resources.
    let card = crate::cardmem::figures();
    let card_pressure = card.is_some_and(|f| f.used >= f.target());
    let lowspec = card.is_some_and(|f| crate::cardmem::lowspec_memory_active(f.budget));
    let shared_pressure = crate::cardmem::lowspec_shared_trim_for(
        crate::cardmem::shared_pressure(), card_pressure, lowspec);"""

MESH_OLD = """    let memory = mesh_memory_limit(h.adapter_memory(), h.video_memory_groups().map_or(0, |groups| groups[0][0]));
    let preferred_ring = mesh_ring_size(memory);"""
MESH_NEW = """    let dedicated = h.adapter_memory();
    let memory = mesh_memory_limit(dedicated, h.video_memory_groups().map_or(0, |groups| groups[0][0]));
    let lowspec = std::env::var("LARP_LOWSPEC_MESH")
        .or_else(|_| std::env::var("LARP_LOWSPEC_4GB"))
        .is_ok_and(|v| v == "1");
    let preferred_ring = lowspec_mesh_ring_for(dedicated, memory, lowspec);
    if lowspec && preferred_ring != mesh_ring_size(memory) {
        tracing::info!(dedicated_mb = dedicated >> 20, budget_mb = memory >> 20,
            preferred_ring, "LowSpec OBJ-02 mesh scratch policy");
    }"""
MESH_POLICY = """
// LowSpec OBJ-02: reserve fewer slots, not fewer bytes per mesh group.
// The existing candidate iterator and batch/slot bounds remain in
// charge of fallback, ordering, allocation and synchronization.
fn lowspec_mesh_ring_for(dedicated: u64, memory: u64, enabled: bool) -> usize {
    let original = mesh_ring_size(memory);
    if enabled && dedicated != 0 && dedicated <= (4 << 30) && memory != 0 {
        original.min(16)
    } else {
        original
    }
}

#[test]
fn lowspec_mesh_ring_preserves_capacity_and_fallback() {
    let mib = 1_u64 << 20;
    assert_eq!(lowspec_mesh_ring_for(4096 * mib, 3379 * mib, false), 32);
    assert_eq!(lowspec_mesh_ring_for(4096 * mib, 3379 * mib, true), 16);
    assert_eq!(lowspec_mesh_ring_for(4096 * mib, 0, true), 64);
    assert_eq!(lowspec_mesh_ring_for(0, 3379 * mib, true), 32);
    assert_eq!(lowspec_mesh_ring_for(6144 * mib, 3379 * mib, true), 32);
    assert_eq!(lowspec_mesh_ring_for(8192 * mib, 7000 * mib, true), 32);
    assert_eq!(mesh_ring_candidates(16).collect::<Vec<_>>(), [16, 8]);
    assert_eq!(mesh_pool_bytes(8 * mib, 64 << 10, 16) * 2,
        mesh_pool_bytes(8 * mib, 64 << 10, 32));
}
"""


def transform(path, text):
    if path == CARD:
        result = replace_once(text, CARD_OLD, CARD_NEW, path)
        return result + "\n" + CARD_POLICY
    if path == HOST:
        return replace_once(text, HOST_OLD, HOST_NEW, path)
    if path == MESH:
        result = replace_once(text, MESH_OLD, MESH_NEW, path)
        # The original ring fallback is a prerequisite, not something
        # the overlay guesses about after future upstream changes.
        if "fn mesh_ring_candidates(" not in result:
            raise ValueError("mesh ring fallback missing")
        return result + "\n" + MESH_POLICY
    raise ValueError(f"unexpected overlay path: {path}")


def apply(source, ledger, output):
    if output.exists():
        raise ValueError(f"output ledger already exists: {output}")
    verify = runpy.run_path(str(HERE.parent / "verify-vodka071-source.py"))["verify"]
    verify(source, ledger, BASE_TREE)
    baseline = json.loads(ledger.read_text(encoding="utf-8-sig"))
    hashes = dict(baseline["source_files_sha256"])
    planned = {}
    for path in (CARD, HOST, MESH):
        original = (source / path).read_bytes()
        if digest(original) != hashes[path]:
            raise ValueError(f"source changed during verification: {path}")
        modified = transform(path, original.decode("utf-8")).encode("utf-8")
        if original == modified:
            raise ValueError(f"empty transformation: {path}")
        planned[path] = (original, modified)
    # Do not write anything until all anchors and preimages passed.
    changes = {}
    for path, (original, modified) in planned.items():
        (source / path).write_bytes(modified)
        hashes[path] = digest(modified)
        changes[path] = {"before": digest(original), "after": hashes[path]}
    result = {
        "profile": "lowspec-obj01-obj02-exp1",
        "base_source_tree": BASE_TREE,
        "base_ledger_sha256": digest(ledger.read_bytes()),
        "overlay_sha256": digest(Path(__file__).read_bytes()),
        "changes": changes,
        "source_files_sha256": hashes,
        "production_ready": False,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    # Check all source hashes again; never claim the original git tree
    # hash describes the modified source.
    for path, expected in hashes.items():
        if digest((source / path).read_bytes()) != expected:
            raise ValueError(f"post-overlay hash mismatch: {path}")
    print(f"LowSpec overlay: {len(changes)} source files changed; {len(hashes)} hashes verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--out-ledger", required=True, type=Path)
    args = parser.parse_args()
    try:
        apply(args.source, args.ledger, args.out_ledger)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"LowSpec overlay failed: {error}\n")
