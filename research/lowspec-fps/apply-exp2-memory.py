"""EXP2: apply a narrow, source-checked low-budget streaming policy.
Run only against the verified 0.9.2 candidate. Export/replay happens in CI.
"""
import pathlib
import subprocess
import sys

BASE = "f2ee240c557d69702943efd1f51e99915a3b51dc"
PATH = "crates/larp-gpu/src/cardmem.rs"

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected exactly one source anchor: {old[:160]!r}")
    return text.replace(old, new, 1)

def transform(text):
    original = """fn early_stream_relief_enabled() -> bool {
    static ENABLED: OnceLock<bool> = OnceLock::new();
    *ENABLED.get_or_init(|| std::env::var("LARP_STREAM_EARLY_RELIEF").is_ok_and(|v| v.trim() == "1"))
}"""
    replacement = """// EXP2: use the existing safe distance-ordered streaming relief earlier
// on constrained NoMesh cards. The budget is sampled rather than latched:
// foreground/background budget changes must still be respected.
fn lowspec_stream_mode(setting: Option<&str>, budget: u64) -> u8 {
    match setting.map(str::trim) {
        Some("1") => 1, // upstream opt-in, unchanged
        None | Some("auto") if budget > 0 && budget <= 4u64 << 30 => 2,
        _ => 0, // explicit 0 restores upstream default, unknown fails closed
    }
}

fn lowspec_stream_threshold(target: u64, mode: u8) -> u64 {
    // 90% of the existing conservative target, not a change to the
    // allocation budget. Start relief before the camera enters a new area.
    if mode == 2 { target.saturating_sub(target / 10) } else { target }
}

fn early_stream_relief_mode(budget: u64) -> u8 {
    static SETTING: OnceLock<Option<String>> = OnceLock::new();
    lowspec_stream_mode(SETTING.get_or_init(|| std::env::var("LARP_STREAM_EARLY_RELIEF").ok()).as_deref(), budget)
}

#[test]
fn lowspec_exp2_stream_policy() {
    let gib = 1u64 << 30;
    assert_eq!(lowspec_stream_mode(None, 0), 0);
    assert_eq!(lowspec_stream_mode(None, 4*gib), 2);
    assert_eq!(lowspec_stream_mode(None, 4*gib+1), 0);
    assert_eq!(lowspec_stream_mode(Some("auto"), 3*gib), 2);
    assert_eq!(lowspec_stream_mode(Some("0"), 3*gib), 0);
    assert_eq!(lowspec_stream_mode(Some("1"), 8*gib), 1);
    assert_eq!(lowspec_stream_mode(Some("invalid"), 3*gib), 0);
    assert_eq!(lowspec_stream_threshold(1000, 2), 900);
    assert_eq!(lowspec_stream_threshold(1000, 1), 1000);
    assert_eq!(lowspec_stream_threshold(0, 2), 0);
}"""
    text = replace_once(text, original, replacement)
    text = replace_once(text,
        "stalled: bool, enabled: bool,\n) -> CardPressure {\n    if enabled && nomesh && pct != 0 && base == CardPressure::Clear\n        && pressure_figures(card).is_some_and(|f| f.used >= stream_target(f, pct) || stalled)",
        "stalled: bool, mode: u8,\n) -> CardPressure {\n    if mode != 0 && nomesh && pct != 0 && base == CardPressure::Clear\n        && pressure_figures(card).is_some_and(|f| f.used >= lowspec_stream_threshold(stream_target(f, pct), mode) || stalled)")
    text = replace_once(text,
        "larp_shader::emit::mesh_emulation(), stalled, early_stream_relief_enabled());",
        "larp_shader::emit::mesh_emulation(), stalled, early_stream_relief_mode(valid_card.map_or(0, |f| f.budget)));")
    text = replace_once(text,
        "early_stream_relief = early_stream_relief_enabled(),\n            level,",
        "early_stream_relief = early_stream_relief_mode(valid_card.map_or(0, |f| f.budget)) != 0,\n            lowspec_stream_mode = early_stream_relief_mode(valid_card.map_or(0, |f| f.budget)),\n            level,")
    text = replace_once(text,
        "early_stream_relief = early_stream_relief_enabled(),\n        budget_samples",
        "early_stream_relief = early_stream_relief_mode(f.budget) != 0,\n        lowspec_stream_mode = early_stream_relief_mode(f.budget),\n        budget_samples")
    if "early_stream_relief_enabled()" in text:
        raise ValueError("Unexpected additional caller")
    return text

def main():
    root = pathlib.Path(sys.argv[1])
    tree = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD^{tree}"], text=True).strip()
    if tree != BASE:
        raise ValueError(f"Unexpected candidate tree {tree}")
    path = root / PATH
    before = path.read_bytes().decode("utf-8")
    if "\r" in before:
        raise ValueError("Expected LF candidate")
    after = transform(before)
    path.write_bytes(after.encode("utf-8"))

if __name__ == "__main__":
    main()
