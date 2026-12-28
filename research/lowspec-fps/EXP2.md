# LowSpec EXP2 — constrained NoMesh streaming

Baseline: exact reconstructed Vodka 0.9.2 tree f2ee240c557d69702943efd1f51e99915a3b51dc, matching 0.9.2 launcher/shaders. EXP1 constant elision is deliberately **not applied** in this experiment (observed outdoor regression from 5–6 to 1–3 FPS, causal relationship not established).

## Intervention
The existing maintenance-early-stream-relief path restores a distance-ordered streaming pressure floor. EXP2 enables it automatically on NoMesh when the usable DXGI budget is at most 4 GiB, and starts it at 90% of the existing stream target (not the allocation budget). The existing pressure/hysteresis state machine, geometry, render-distance settings, near mip emergency rules, fences and shader contracts remain unchanged. Only the existing clear-state relief is added; stronger pressure states pass through unchanged. No indiscriminate BC transcoding, iGPU, forced frame generation or artificial draw suppression.

- Default (unset or auto): automatic early relief for constrained budgets.
- LARP_STREAM_EARLY_RELIEF=0: restore original default behavior.
- LARP_STREAM_EARLY_RELIEF=1: original opt-in threshold.
- Use the included launcher, fresh installation and existing title directory; don't mix versions.
- Logs report lowspec_stream_mode (0/1/2). Actual activation also requires NoMesh and nonzero stream margin.

## Benchmark
GTX 1050 Ti 4 GB / i7-7700HQ / 24 GB RAM; 720p output, 432x240 internal, 100% render distance, traffic and crowd, FG off. Compare the same warmed outdoor route using the same save/settings, ideally >= 10 minutes; repeat baseline with 0 and EXP2 auto, record median real FPS, 1% lows, P99 frame time, local/nonlocal DXGI bytes, stream pressure, stalls, rendering integrity. Goal: sustained 10–15 base FPS, no missing scenery/device removal. Reduced texture detail at distance is possible; report it separately. A successful build is not a performance result.

Future interventions require telemetry: texture heap slack/retirement, NoMesh batch flushes, copy traffic, per-pool bytes, and GPU/CPU timing.
