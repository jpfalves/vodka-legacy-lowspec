# LowSpec EXP3 — evidence-gated frame-time reduction

Status: experimental work branch, based on the complete EXP2 commit. No runtime behavior is changed in this first checkpoint.

## Immutable baseline

- Parent: `aa4d952494dd356147fd94f83a3e8d0d4b1cbcbc`
- Branch: `experimental/lowspec-092-fps-exp2`
- EXP3 branch: `experimental/lowspec-092-fps-exp3`
- EXP2's bounded early NoMesh streaming relief, launcher/configuration, shader set, memory policy, and all previously validated source changes remain intact.
- EXP2 is not edited or rebased. Any future functional change is isolated to EXP3 and must be independently reversible.

## Target

GTX 1050 Ti 4 GB / i7-7700HQ (4C/8T) / 24 GB RAM. Reach at least 15 real, sustained FPS in the open world at 100% render distance, with correct scenery/geometry and no device removal. Generated frames do not count as base FPS. Do not trade missing geometry, skipped synchronization, or unstable memory use for a higher counter.

## Evidence and confidence

The recent diagnostic log identified memory-budget pressure under WDDM, GPU waits, and substantial NoMesh flush/barrier activity. Its build identity is `c8d404161d62-20261228003528` (`092-test-v2`); it has not yet been proven to be the exact EXP2 package built from the parent commit above. Therefore it is useful for selecting hypotheses, but it is not an EXP2 A/B result and must not be used to claim an EXP2 regression or improvement.

The diagnostic suggests that merely reducing texture memory is unlikely to be sufficient: GPU execution/synchronization and the NoMesh submission path also need to be measured. The log's sampled memory figures are not exact allocation high-water marks.

## EXP3 work order

1. **Lock the baseline first.** Rebuild the parent EXP2 source and package with its matching launcher and shaders. Record source-tree hash, package Build-ID, and artifact SHA-256.
2. **Capture a comparable run.** Use the same warmed save/route/camera, 100% render distance, fixed internal/output resolution and upscaler, frame generation off, and at least 10 minutes in the same outdoor workload. Record native present intervals, median real FPS, 1% low, P99 frame time, local/shared DXGI use and budget, CPU/GPU phase timings, mesh batch counts, and flush reasons.
3. **Separate the costs.** Determine whether the dominant frame-time contribution is (a) mesh arena-full flushes, (b) slot-reuse/item-limit flushes, (c) ordering/global barriers, (d) GPU compute/vertex work, or (e) WDDM residency/shared-memory pressure. Profile separately from clean FPS runs because instrumentation has overhead.
4. **Choose one intervention only after the measurements.** Prefer removing redundant CPU recording/submission work or reducing redundant GPU work while preserving draw order, resource transitions, barriers, geometry coverage, and lifetimes. Keep any capacity change within the measured 4 GB budget.
5. **Reject unsafe shortcuts.** Do not force the NoMesh fast path, enlarge all arenas, lower render distance, suppress draws, skip barriers/fences, force iGPU use, or introduce blanket texture transcoding. Do not promote the EXP1 constant-elision path; it was excluded from EXP2 because of an observed outdoor FPS regression whose cause was not established.
6. **Validate and compare.** Run the existing NoMesh correctness/WARP and D3D12 regression suite, then matched ABBA gameplay runs. Accept only if scenery/geometry remains correct, no device removal occurs, and native median FPS/1% low improve without worse P99 or memory-budget stability. A successful compile is not a performance result.

## Promotion rule

No EXP3 change is considered validated until a matching Windows package and real-hardware A/B show the gain. If a candidate regresses or changes rendering, revert that candidate alone; retain the EXP2 parent unchanged. No merge to develop/release branches without explicit review.
