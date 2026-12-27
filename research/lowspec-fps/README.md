# LowSpec Pascal 4 GB — FPS EXP1

Experimental, not a release. Base wrapper `6b7e79140447c5af71e910fcdadc4e839eb580db` (Vodka 0.9.2 development), reconstructed source tree `f2ee240c557d69702943efd1f51e99915a3b51dc`. Do not mix executables, launchers, dependencies or shaders across builds.

## Intervention
This is a narrow backport of the upstream research `research/mesh-private-root-perf/mesh-private-roots.patch.gz` (raw SHA-256 dacbfd81e7b9fc9405df6118b0eda4a87960a4b5a23bc4631c6c5ece093b1518), preserving original contributor credit. It selects only batched mesh constant-replay changes and their existing regression fixture, not immediate private-root changes or unrelated experimental BVH work. Identical inline constants are retained only across the same pipeline/stage position; descriptor delta switches, resource transitions, ordering, geometry and coverage remain unchanged. The synthetic upstream fixture expects 9,216 -> 2,304 constant writes with identical state. This is not measured GPU FPS or memory savings. Applies strictly to the pinned candidate; incompatibility fails the build. Independent replay, exact fixture, normal and diagnostic checks, matched launcher/shader pack, package verification and Windows runtime regressions are required. Artifacts uploaded before the full regression suite remain experimental.

## Target and benchmarks (27 Dec 2026, user observations)
Acer Nitro 5, i7-7700HQ, GTX 1050 Ti 4 GB Pascal, 24 GB RAM, Windows 11, automatic pagefile. Objective: 30 real FPS with 100% render distance (aspirational; no feasibility guarantee), optimize for Intel 7th/8th generation, reduce total graphics processing overhead and VRAM pressure without sacrificing geometry.

| Upstream 0.9.2 | Test 1 | Test 2 |
| --- | --- | --- |
| Internal/output | 640x368 / 1920x1080 | 432x240 / 1280x720 |
| Upscaling | Ultra Performance | Ultra Performance |
| FPS snapshot | 11 | 8; heavy outdoor section 5–8 |
| 1% / 0.1% low | 8 / 5 | 7 / 7 |
| Frame time / max last minute | 90.4 / 187.6 ms | 126.0 / 135.7 ms |
| GPU | 100% | 100% |
| VRAM runtime | 5.0 / 3.1 GB | 4.3 / 3.1 GB |
| Other / Copies runtime | 2.1 / 0.6 GB | 1.9 / 0.6 GB |
| Dedicated / shared Windows | 3.8 / 2.3 GB | 3.6 / 1.8 GB |
| Total system RAM | 21.5 GB | 20.2 GB |
| Render distance | Not recorded | 30% |
| Pipelines ready | 86,131 | 31,420 |

Frame generation not confirmed in these screenshots; samples are not a controlled A/B. User reported improved stability at reduced quality and no crash so far. Windows commit 25.4/27.8 GB, 3.8 GB RAM free later. Keep pagefile automatic. Compare same warm scene, FG off, matching settings at 30% and 100% render distance; measure median FPS, 1% lows, P99 time, VRAM and fidelity. No lower resolution, dropped draws, or skipped synchronization as an FPS win. Next: inspect actual GPU dispatch cost, arena flush reasons, Other/Copies allocations and adapt grouped PREP_FAST only after confirming exact source and WARP correctness.
