//! Experimental LowSpec governor. It only lowers the existing effective budget;
//! the runtime's original pressure, admission, FG headroom and lifetime rules remain authoritative.
use std::sync::{Mutex, OnceLock};
use std::time::{Duration, Instant};

const MIB: u64 = 1024 * 1024;
const MIN_DEDICATED: u64 = 3 * 1024 * MIB;
const MAX_DEDICATED: u64 = 4 * 1024 * MIB;
// The pinned 0.9.0 runtime subtracts at least 160 MiB in target_for.
// Leave that margin and its additional FG reserve intact.
const BUDGET_CAP: u64 = (3891 + 160) * MIB;
const RECOVERY_STEP: u64 = 64 * MIB;
const RECOVERY_INTERVAL: Duration = Duration::from_secs(1);

#[derive(Default)]
struct Governor {
    budget: Option<u64>,
    last_change: Option<Instant>,
}
impl Governor {
    fn update(&mut self, raw_budget: u64, dedicated: u64, now: Instant) -> u64 {
        if !(MIN_DEDICATED..=MAX_DEDICATED).contains(&dedicated) || raw_budget == 0 {
            *self = Self::default();
            return raw_budget;
        }
        let desired = raw_budget.min(dedicated).min(BUDGET_CAP);
        let next = match self.budget {
            None => desired,
            Some(old) if desired <= old => desired,
            Some(old) if self.last_change.is_some_and(|t| now.saturating_duration_since(t) >= RECOVERY_INTERVAL) =>
                old.saturating_add(RECOVERY_STEP).min(desired),
            Some(old) => old,
        };
        if self.budget != Some(next) {
            self.last_change = Some(now);
        }
        self.budget = Some(next);
        next
    }
}

pub(super) fn enabled() -> bool {
    static ENABLED: OnceLock<bool> = OnceLock::new();
    *ENABLED.get_or_init(|| std::env::var("LARP_LOWSPEC_4G").ok().is_some_and(|v| {
        let v = v.trim();
        v == "1" || v.eq_ignore_ascii_case("true") || v.eq_ignore_ascii_case("on")
    }))
}

pub(super) fn limit(raw_budget: u64, dedicated: u64) -> u64 {
    static GOV: OnceLock<Mutex<Governor>> = OnceLock::new();
    GOV.get_or_init(|| Mutex::new(Governor::default()))
        .lock().unwrap_or_else(std::sync::PoisonError::into_inner)
        .update(raw_budget, dedicated, Instant::now())
}

#[cfg(test)]
mod tests {
    use super::*;
    fn mb(n: u64) -> u64 { n * MIB }
    #[test]
    fn cap_and_existing_margin() {
        let mut g = Governor::default();
        let n = Instant::now();
        assert_eq!(g.update(mb(4096), mb(4096), n), mb(4051));
        assert_eq!(mb(4051) - mb(160), mb(3891));
        assert_eq!(g.update(mb(3200), mb(4096), n), mb(3200));
        assert_eq!(g.update(mb(4096), mb(4096), n), mb(3200));
        assert_eq!(g.update(mb(4096), mb(4096), n + Duration::from_millis(999)), mb(3200));
        assert_eq!(g.update(mb(4096), mb(4096), n + Duration::from_secs(1)), mb(3264));
        assert_eq!(g.update(mb(4096), mb(4096), n + Duration::from_secs(1)), mb(3264));
        assert_eq!(g.update(mb(4096), mb(4096), n + Duration::from_secs(2)), mb(3328));
    }
    #[test]
    fn never_raise_beyond_live_or_physical_budget() {
        let mut g = Governor::default();
        let start = Instant::now();
        for i in 0..4096 {
            let b = mb((i * 29) % 4097);
            let out = g.update(b, mb(4096), start + Duration::from_millis(i * 41));
            assert!(out <= b && out <= mb(4096));
        }
        assert_eq!(g.update(0, mb(4096), start), 0);
        assert_eq!(g.update(mb(3072), mb(3072), start), mb(3072));
    }
    #[test]
    fn other_adapters_untouched() {
        let mut g = Governor::default();
        let t = Instant::now();
        for d in [0, mb(128), mb(2048), mb(6144), mb(8192)] {
            assert_eq!(g.update(mb(5000), d, t), mb(5000));
        }
        assert_eq!(limit(0, 0), 0);
        let _ = enabled();
    }
}
