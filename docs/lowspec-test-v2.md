# LowSpec Test V2 — hardware-specific integration dossier

Status: PREPARATION ONLY — no V2 runtime binary, no performance claim. Baseline commit: 94543848aadf43cab05313c71e5a68881a5779de (EXP1). Preserve develop and the working installation. Branch: experimental/lowspec-v2.

## Hardware and measured baseline (2026-12-24)

Target: Acer Nitro 5, Intel Core i7-7700HQ (4 cores/8 threads, AVX2 native), GTX 1050 Ti Pascal 4 GB dedicated, 24 GB RAM (23.9 usable), Windows 11, 16 GB SSD pagefile according to the user's configuration history. Do not force AVX translation, global thread priorities, pagefile changes or unsupported graphics features.

User observations: initial loading completes, 30 FPS loading; earlier gameplay stuck near 2 FPS, now 2–5 FPS with peaks of 5 (cutscene peak 7), fewer freezes and pipeline compilations in gameplay, visible character/environment textures. Overlay captured 4 FPS / 250.2 ms with 5.5/3.3 GB reported memory; render 1280x720, output 1920x1080. Windows video samples: 3.9/4.0 GB dedicated, 3.0 GB shared GPU memory, 21.9/23.9 GB system RAM; GPU 92–99%, CPU up to 95%, SSD activity up to 74%. Measurements have different scopes and times; do not add shared GPU memory to RAM usage again. Paging and causality are unconfirmed. No controlled FPS median or long-session GPU crash result yet.

## Public technical references (four project families)

| Reference | Candidate technique | Evidence/constraints |
|---|---|---|
| SandyPascal 1.0.6, https://github.com/alerthw/SandyPascal/releases/tag/v1.0.6 | Pascal-aware texture retention limit (64 MiB optional retained mips on <=6 GB), bounded detail reduction, CPU capability detection | Reported release behavior; no sustained target-GPU FPS validation. Runtime license present; verify third-party/launcher permissions independently. |
| Vodka Legacy, https://github.com/cgz12345/vodka-legacy/releases/tag/v0.8.11 and https://github.com/cgz12345/vodka-legacy/releases/tag/v0.8.5 | Shared/rotating scratch arenas, variable per-dispatch allocation, batching, fewer barriers, avoid crediting fragmented memory, telemetry | 0.8.11 reports 128 MiB scratch for 4 GB and restored batching; not verified on target. 0.8.5 is stability reference, not proven faster. Both belong to same family. |
| LARP NoMesh 0.6.0, https://github.com/cgz12345/vodka-legacy/tree/v0.6.0 | Compute compatibility architecture, capability checks, bounded resource lifetimes | Historical tree, not the current runtime. Do not transplant ABI or shader caches across builds. |
| Old Wolf, https://github.com/bymsec/victory-rx580/blob/main/rx580/NOTES.md | Detect priority inversion, reduce submit-thread starvation, bounded resource ownership, memory-watchdog concept | Main published validation is RX 580 8 GB, not GTX 1050 Ti 4 GB. Do not copy numeric VICTORY flags into a different runtime. |

Community comparisons: https://github.com/cgz12345/vodka-legacy/issues/165 reports GTX 1050 Ti desktop + i5-7400, 9–13 FPS with different graphics quality; at 13 FPS texture defects were reported. https://github.com/cgz12345/vodka-legacy/issues/251 reports GTX 1050 4 GB notebook, median 6.1 native FPS and worse native FPS with frame generation; virtual texturing only demonstrated in standalone tests. Different hardware/scenes/versions, not comparable benchmarks.

## Integration requirements (single combined candidate, independent rollback)

- OBJ-01: classify memory by ownership and residency; sample DXGI local/nonlocal budgets and per-pool bytes; retain EXP1 soft-pressure safety; limit optional retained mips and idle completed allocations only; use hysteresis; avoid hard caps on required live resources. Verify reduction in shared-memory traffic and texture churn.
- OBJ-02: do not equate a smaller slot count with faster rendering. Existing EXP1 reduces 32 to 16; baseline/Memory profile already allows the original policy. Investigate variable-sized shared arenas and batching with checked capacity, alignment and fence-based reuse, maintaining complete geometry. Do not discard draws, remove barriers or reduce required output capacity to gain FPS.
- OBJ-03: retain cache compatibility where source and shader fingerprints match, measure pipeline compilation rate and duplicate work; bound background work and preserve the reduced gameplay compilation seen in EXP1. Avoid guessing a worker count or invalidating caches without reason.
- OBJ-04: preserve original graphical launcher, F9 overlay, F10 settings and user-configured values. Add observation/diagnostics only when verified. Do not replace it with another project's launcher or mix executables, DLLs, caches or shader packs.
- OBJ-05: measure CPU submission latency and worker starvation; test native 4C/8T-aware scheduling and backpressure if telemetry confirms a bottleneck, with normal priorities and no system-wide tweaks.
- OBJ-06: compare 720p output and reduced internal rendering, native FPS (frame generation off), conservative texture detail, and optional effects exposed legitimately by the existing settings UI. No blanket draw/pipeline skips or scene-specific asset patches.
- Virtual texturing: research-only until independent tests establish compatibility and actual target-hardware benefit.

## Acceptance criteria

A combined V2 profile is the requested main test, but every change must have an independent off switch/rollback for regression isolation. EXP1 remains intact. Preserve launcher build/tests, F9/F10, settings persistence, selected adapter and path selection; keep executable and shader deployment identities matched. Verify original/source license and dependency provenance; no proprietary game files in package.

Compare identical save/scene, camera, output/internal resolution, scaler, detail, cap, FG off, driver and cache state. Record at least 120 seconds of gameplay and 20–30 minutes stability; native median FPS, 1% low, p95/p99 frame time, GPU wait, local and non-local memory, system RAM/commit, page reads, pipeline activity, geometry/texture correctness, crash status. Separate first cold loading from warmed test. Goal (not guarantee): 7–10 sustained FPS, progress toward 10–15 without quality/stability regressions. Stop if memory pressure threatens OS responsiveness or artifacts worsen.

## Build gate / current blocker

The current `.github/workflows/lowspec-windows.yml` fetches pinned source objects from the upstream repository that returned HTTP 451 on GitHub. Do not override this restriction or substitute a mirror of the blocked code. The Legacy build scripts also replay upstream source; public accessibility is not proof of complete/reusable authorization. Require a lawfully available, independently authorized and reproducible source tree and verified dependencies before runtime integration. Do not run the known blocked workflow, claim a V2 executable, or publish a release until native build, shader/deployment verification and launcher tests pass. No code from any external reference has been integrated by this dossier.
