#pragma once
#include <algorithm>
#include <cstdint>

namespace graphics_budget {
using Bytes = std::uint64_t;
constexpr Bytes MiB = 1024ull * 1024;
constexpr Bytes wanted_4g = 3891 * MiB; // approximately 3.8 GiB
constexpr Bytes sub(Bytes a, Bytes b) noexcept { return a > b ? a - b : 0; }
struct Sample {
    Bytes dedicated;          // physical adapter memory, not shared RAM
    Bytes local_budget;       // DXGI process budget; 0 means unknown
    Bytes local_usage;        // DXGI process current usage
    Bytes committed_next;     // additional required allocations expected before next sample
    Bytes optional_idle;      // subset of usage: completed, unpinned, safely reclaimable bytes
    bool valid;               // false on failed or stale budget query
};
struct Advice {
    Bytes target;
    Bytes optional_release;   // advisory only; owner must revalidate fence/pin status
    Bytes optional_new_limit; // additional optional allocation allowance, not total cache
    bool pressure;
    bool valid;
};
class BudgetPolicy {
    Bytes target_ = 0;
    unsigned quiet_ = 0;
    bool pressure_ = true;
    bool initialized_ = false;
public:
    // Call at one-second intervals. On a budget-change notification call
    // immediately with elapsed_tick=false: decreases remain immediate.
    Advice update(Sample s, bool elapsed_tick = true) noexcept {
        if (!s.valid || !s.local_budget || !s.dedicated) {
            initialized_ = false;
            target_ = 0; quiet_ = 0; pressure_ = true;
            return {0, 0, 0, true, false};
        }
        const Bytes budget = std::min(s.local_budget, s.dedicated);
        const Bytes margin = std::min(budget, std::max(128 * MiB, budget / 32));
        const Bytes desired = std::min(wanted_4g, sub(budget, margin));
        if (!initialized_ || desired <= target_) {
            target_ = desired; initialized_ = true;
        } else if (elapsed_tick) {
            target_ += std::min(desired - target_, 64 * MiB);
        }
        // Avoid addition overflow: reserve anticipated working set before
        // assessing current usage. Never promise the planned bytes exist.
        const Bytes effective_target = sub(target_, s.committed_next);
        if (s.local_usage >= effective_target || !effective_target) {
            pressure_ = true; quiet_ = 0;
        } else if (pressure_) {
            const Bytes exit = sub(effective_target, 128 * MiB);
            if (elapsed_tick && s.local_usage <= exit) {
                if (++quiet_ >= 3) { pressure_ = false; quiet_ = 0; }
            } else if (s.local_usage > exit) quiet_ = 0;
        }
        const Bytes excess = sub(s.local_usage, effective_target);
        const Bytes release = std::min(excess, std::min(s.optional_idle, s.local_usage));
        const Bytes optional = pressure_ ? 0 : std::min(64 * MiB, sub(effective_target, s.local_usage));
        return {target_, release, optional, pressure_, true};
    }
};
struct CpuSample {
    unsigned physical_cores, logical_threads;
    bool job_backlog, submit_starved, pressure;
    bool valid;
};
class BackgroundWorkers {
    unsigned workers_ = 1, stable_ = 0;
public:
    // Advisory for optional background compilation work only. Never
    // changes OS affinity or the scheduler of required rendering jobs.
    unsigned update(CpuSample s) noexcept {
        if (!s.valid || !s.physical_cores || !s.logical_threads) {
            workers_ = 1; stable_ = 0; return workers_;
        }
        const unsigned cores = std::min(s.physical_cores, s.logical_threads);
        const unsigned limit = std::max(1u, cores > 2 ? cores - 2 : 1u);
        workers_ = std::min(workers_, limit);
        if (s.submit_starved || s.pressure) {
            workers_ = std::max(1u, workers_ - 1); stable_ = 0;
        } else if (s.job_backlog) {
            if (++stable_ >= 5) { workers_ = std::min(limit, workers_ + 1); stable_ = 0; }
        } else {
            stable_ = 0;
            workers_ = std::max(1u, workers_ - 1);
        }
        return workers_;
    }
};
}
