# Adaptive graphics budget — independent LowSpec V2 development prototype

**NOT the LowSpec V2 executable.** This is original, standalone C++17 policy code, not linked to any runtime. It neither reads game files nor changes Windows settings. No driver, game, or third-party executable is included.

## Target
- GTX 1050 Ti 4 GiB, i7-7700HQ 4 physical / 8 logical cores, 24 GiB system RAM.
- Aspirational local-memory target: 3.8 GiB (3891 MiB), only when the live adapter/process budget permits it.
- Keep display at 1920x1080, compare a reduced internal render resolution such as 960x540 with 1280x720; preserve user-facing FSR upscaler and 2x frame generation options. Measure native FPS separately. 15 presented FPS at 2x implies at least 7.5 real FPS in the idealized no-overhead case; actual required FPS is higher. Do not treat this model as a speed result.
- Do not change the pagefile, TDR registry, clocks, global priority or driver reservation settings.

## Policy
The controller consumes **in-process** DXGI local budget and usage samples, physical dedicated memory, planned required allocations and eligible idle bytes. It provides advisory values:
- Cap target at min(3.8 GiB, physical memory and OS budget minus 128 MiB or 1/32 headroom, whichever is greater).
- A 3.2 GiB budget is not permission to allocate 3.8 GiB. A 4 GiB budget permits the aspirational target under the model. Decrease target immediately on budget loss; increase by at most 64 MiB per one-second interval after initial valid sample.
- Reclaim no more than the excess and the independently identified eligible idle bytes. The owner must revalidate fence completion, dependency lifetimes and pin status. Never reclaim needed resources or drop geometry.
- Stop optional allocation during pressure; resume after three consecutive quiet samples, at least 128 MiB below effective target. Unknown budget denies new optional allocations without claiming any safe reclamation.
- Background CPU worker count is advisory only, for noncritical background compilation. On 4 physical cores, test 1–2 workers, back off when render submission is starved or memory pressured. No OS affinity changes.

Numerical thresholds are experimental assumptions; tuning requires measurements on physical hardware. The module does not implement DXGI polling, residency, shader translation, FSR, queue synchronization or launcher integration.

## Tests
Linux GCC:
    g++ -std=c++17 -O2 -Wall -Wextra -Werror test_policy.cpp -o test_policy
    ./test_policy

523 assertions passed on 2026-12-25. Checks include budget collapse, immediate contraction, bounded recovery, unknown budget, required allocation pressure, idle-only trim, tiny budgets and 4C/8T worker policy. These are synthetic tests only.

## Integration gate
The independently authorized complete runtime source and verified dependencies must be available before integration. Keep original launcher, overlay/settings, and matched binary/shader identities. Test Windows compilation, GPU regression checks, same scene 120 s A/B, and a longer stability run; log actual local/nonlocal memory, frame time, native/displayed FPS, texture/geometry correctness, GPU hangs, shader activity, CPU submit latency. No executable or game assets are included.

## Technical references
- Microsoft DXGI_QUERY_VIDEO_MEMORY_INFO: https://learn.microsoft.com/en-us/windows/win32/api/dxgi1_4/ns-dxgi1_4-dxgi_query_video_memory_info
- AMD FSR 3: https://gpuopen.com/fidelityfx-super-resolution-3/

## 0.9.2a integration branch

Wrapper base: `999b5fc01317b5707a6a39b80f1923bd3f9de746`. Expected prepared candidate tree: `be48b3d2fdb3f4bc73703fc9635e1c273f430572`. This commit versions only the independently developed policy and its portable tests. The Windows core, existing launcher, FSR, frame generation, shader compatibility and packaging are unchanged. Follow `docs/DEVELOPING_VODKA_092.md` for actual candidate integration after source provenance and dependency authorization have been verified. No release or build artifact is asserted by this commit. The previous experimental branch remains unchanged.
