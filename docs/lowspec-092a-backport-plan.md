# LowSpec V2 0.9.0 — latest Legacy 0.9.2a emulation backport

## Approved target

Use the authorized Vodka 0.9.0 runtime (commit `e71f45ab581e2a6e4562e3dd4413ee72a29add5b`) and adapt the latest Legacy 0.9.2a NoMesh implementation, not the old 0.8.11 implementation as the final target. The 0.8.11 replay is an intermediate reconstruction reference only. The exact 0.9.2a wrapper reference is `999b5fc01317b5707a6a39b80f1923bd3f9de746`, final generated source tree `be48b3d2fdb3f4bc73703fc9635e1c273f430572`. Its manifest lists 89 sequenced follow-up patches plus the initial overlay. Each relevant correction must be traced and deliberately adapted or documented as inapplicable; never silently drop corrections or blindly replay patches on a different base.

## Priority integration groups (retain upstream ordering and prerequisites)

| Priority | Reference patches | Acceptance |
| --- | --- | --- |
| P0 correctness / compatibility | mesh-fast-pair-contract, mesh-native-pso-first-bind, mesh-hwm-readback-ownership, mesh-hwm-only-actual-writes, mesh-hwm-readback-delta, mesh-fast-observed-coverage | Matched compute/index/vertex shader ABI, safe fallback, geometry completeness, validated dependency and lifetime contracts. |
| P0 4 GiB VRAM | mesh-low-budget-ring-retry, mesh-compact-allocation-retry, mesh-hwm-id-budget-saturation, mesh-hwm-known-floor | Actual supported ring and compact capacity retries; all bounds based on actual allocation; no live resource eviction or geometry loss. |
| P1 CPU and submission | mesh-split-shared-bindings, mesh-om-inline-lazy, mesh-flush-reason-accounting | Keep exact bindings and ordering; compare CPU allocations, flush causes and frame pacing separately from FPS. |
| P1 shared dependencies | compact-binding-and-slot-evidence, root-cbv-bounded-tail, promoted-root-zero-fail-closed, root-srv-upload-padding, copy-dependency-watchdog, descriptor-capacity-telemetry, native-om-target-safety, om-title-resource-pins, om-input-clear-lifetime, native-om-sample-count, native-om-pso-formats | Review all affected interfaces, resource bounds, synchronization and cache identity; adopt applicable prerequisites from the full manifest. |
| P2 experiments | mesh-experimental-promoted-cbvs, optional vendor-specific optimizations | Preserve default-off status and vendor gates; do not assert improvements without matched Pascal A/B evidence. |

These are review groups, not cherry-pick batches. Resolve dependency order using the original manifest; reconcile source changes against the authorized 0.9.0 tree, then independently review the full initial Legacy overlay and all 89 follow-ups. Use the original 0.9.0 launcher, FSR and FG, but adapt relevant bug fixes where required to keep runtime and package identities coherent. Keep experimental switches off by default unless test evidence justifies changing that decision.

## Evidence and gating

- CI71 documented a small-budget ring/arena retry that found 16 slots at a modeled 256 MiB budget; CI72 adds smaller compact capacity retry after releasing partial allocations. These are upstream scoped tests, not measured GTX 1050 Ti gains.
- CI74 documents a fast-index/vertex pair mismatch and coherent fallback; CI75 documents flush telemetry, not an FPS gain. Avoid enabling fast mesh merely because it was requested.
- No 0.9.2a game files, binaries, shader caches or precompiled packages are mixed into the 0.9.0 package. Build matched replacements from the integrated source. No geometry, draw or pipeline omission to inflate FPS.
- Full source reconstruction is blocked until the authorized private source checkout is available in the execution environment or CI (see `docs/lowspec-v2-090.md`). The adaptation remains pending; no Windows build or runnable LowSpec ZIP has been produced.

The original project authorship and source identity are preserved. Physical GTX 1050 Ti / i7-7700HQ tests must separately show VRAM and native FPS, resource churn, CPU submit latency, frame pacing, shader coverage, and stability before making performance claims.
