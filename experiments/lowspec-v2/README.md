# LowSpec V2 — standalone resource-policy experiment

**Status: standalone model only. Not a Windows runtime, port, launcher, or playable V2 build.** This experiment contains original, dependency-free C++17 code and no game assets. It neither fetches the blocked upstream nor depends on EXP1 internals.

## Independent technical sources
- [Microsoft D3D12 Residency sample](https://github.com/microsoft/DirectX-Graphics-Samples/blob/master/Samples/Desktop/D3D12Residency/src/D3D12Residency.cpp): query local budgets and avoid releasing resources that the GPU is still using.
- [AMD D3D12 Memory Allocator](https://gpuopen.com/d3d12-memory-allocator/): MIT-licensed allocator, supports suballocation and budget/statistics. Existing runtime workflow already references D3D12MA; avoid assuming an upgrade is compatible.
- [Microsoft ExecuteIndirect sample](https://github.com/microsoft/DirectX-Graphics-Samples/blob/master/Samples/Desktop/D3D12ExecuteIndirect/src/D3D12ExecuteIndirect.cpp): compute-generated indirect draw commands; investigate as an independent graphics experiment, not a drop-in mesh shader emulator.
- [Microsoft cached pipeline state documentation](https://learn.microsoft.com/en-us/windows/win32/api/d3d12/ns-d3d12-d3d12_cached_pipeline_state): cache identity must match adapter, driver and pipeline.
- [Microsoft DRED](https://learn.microsoft.com/en-us/windows/win32/direct3d12/use-dred): diagnostics for device removal, where supported.

These sources are not alternative complete runtime trees and cannot unblock the pinned source gate. No external source code has been copied into this experiment.

## Model
- 90% entry / 80% exit pressure hysteresis based on supplied live budget, not total advertised VRAM. Missing budget enters conservative state.
- Optional cache retention advisory limit: 64 MiB normally, zero during pressure; this does not free any GPU memory.
- Variable-size allocations within a configurable scratch arena (128 MiB in the test), checked alignment and bounds, fence-gated reclamation. A denied allocation must wait or use a correct fallback; it must never silently drop geometry.
- The numerical thresholds are initial experimental hypotheses, NOT measured optimizations for the GTX 1050 Ti.
- This is a single ordered fence-timeline model; actual asynchronous multi-queue ownership, DXGI, residency and shader correctness are unimplemented.

## Test
Linux (GCC):
```sh
g++ -std=c++17 -O2 -Wall -Wextra -Werror policy_test.cpp -o policy_test
./policy_test
```
Observed locally: 20 standalone policy assertions passed. No Windows, GPU, FPS, or launcher validation.

## Gate
The branch's existing Windows runtime workflow still requires the upstream Git objects previously reported blocked by HTTP 451. A lawfully accessible, independently authorized complete source tree with verified provenance is needed before adapting the experiment to the real runtime. Do not fetch blocked mirrors, mix executables, or label this model a playable build. EXP1 and develop are unchanged.
