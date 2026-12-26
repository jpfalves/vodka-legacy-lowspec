//! Physical wave bounds for the NoMesh fallback. The normal 0.9.0
//! translation max-wave setting is deliberately separate from hardware facts.
use std::sync::atomic::{AtomicU64, Ordering};

static PHYSICAL_RANGE: AtomicU64 = AtomicU64::new(0);

fn pack(min: u32, max: u32) -> u64 {
    (u64::from(min) << 32) | u64::from(max)
}

fn unpack(range: u64) -> (u32, u32) {
    ((range >> 32) as u32, range as u32)
}

// Same hardware-only predicate as the pinned Legacy reference.
fn fixed_wave64(min: u32, max: u32) -> bool {
    min == 64 && max == 64
}

pub(crate) fn set_physical_wave_range(min: u32, max: u32) {
    PHYSICAL_RANGE.store(pack(min, max), Ordering::Release);
}

pub fn host_wave64_only() -> bool {
    let (min, max) = unpack(PHYSICAL_RANGE.load(Ordering::Acquire));
    fixed_wave64(min, max)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn wave64_only_requires_both_hardware_bounds() {
        for (min, max, expected) in [
            (0, 0, false), (0, 64, false), (64, 0, false),
            (32, 32, false), (32, 64, false), (64, 32, false),
            (64, 64, true),
        ] {
            assert_eq!(unpack(pack(min, max)), (min, max));
            assert_eq!(fixed_wave64(min, max), expected);
        }
    }

    #[test]
    fn physical_range_is_updated_as_a_pair() {
        set_physical_wave_range(0, 0);
        assert!(!host_wave64_only());
        set_physical_wave_range(32, 32);
        assert!(!host_wave64_only());
        set_physical_wave_range(32, 64);
        assert!(!host_wave64_only());
        set_physical_wave_range(64, 64);
        assert!(host_wave64_only());
        set_physical_wave_range(0, 0);
        assert!(!host_wave64_only());
    }
}
