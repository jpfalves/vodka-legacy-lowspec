# LowSpec experimental round 1 — OBJ-01 / OBJ-02

Status: source-level experimental candidate. Windows compilation and physical Pascal gameplay have not been verified. This is not a release or a performance claim.

## Baseline audit

The active development branch reconstructs Vodka 0.7.6 using tools/prepare-vodka075.py and a pinned integration tree (afb2758358de1e55bb12284484bfd3d0a811c8c9). The historical larp/ tree is not the current runtime. Preserve the original replay and source verification, then apply a separate, fail-closed LowSpec overlay to the verified generated source. The modified manifest has its own hashes; it does not reuse the upstream git tree as its own identity.

Existing code already implements local/non-local memory pressure, idle pool reclamation, pager wakeups, mesh ring allocation fallback (64/32/16/8), per-group bounds and redundant root-recording elimination. Do not duplicate them, disable fences or shrink output capacity indiscriminately.

## Implemented candidate

| Switch | Source change | Expected effect / risk |
| --- | --- | --- |
| LARP_LOWSPEC_MEMORY=1 | cardmem.rs: for effective budgets 1–4 GiB, soft headroom is max(upstream margin, min(budget/10, 320 MiB)). host.rs: existing idle reclamation escalates non-local high pressure only when local target is also reached. | Earlier reclamation/texture pressure response, no hard cap; may increase texture thinning or churn. |
| LARP_LOWSPEC_MESH=1 | mesh_emu.rs: on known dedicated memory up to 4 GiB prefer a 16-slot ring rather than 32, using existing 16/8 allocation fallback. | Less reserved scratch; smaller batches may increase flush/barrier overhead. Per-slot output bytes, group limits, shader code, barriers and draw order are not deliberately changed. |
| LARP_LOWSPEC_4GB=1 | Enables both unless overridden by the independent switches. | For isolated A/B use the independent flags. |

All switches default off. An explicit independent flag of 0 overrides the combined flag. Environment changes apply to a new process, not a live runtime. Unknown memory and larger dedicated GPUs retain the original mesh policy. The memory switch uses effective DXGI/launch budget, not physical VRAM identification. No driver/profile changes.

With a theoretical 8 MiB output, 64 KiB compact buffer and 128 KiB other aligned bytes per slot, 32 slots account for 262 MiB versus 131 MiB for 16 slots. Actual allocations/residency and workload may differ. Reduced scratch alone is not reduced compute execution time. New GPU shader optimizations, live pool defragmentation and geometric culling are still open work; no intentional geometry skipping is introduced.

## Build a Windows package (recommended)

1. Open the fork's **Actions** tab. Enable workflows for the fork if GitHub requests it.
2. Choose **LowSpec Windows experimental build**, Run workflow, select **develop**.
3. Review all logs and tests. Only a successful run provides a downloadable artifact named **vodka-lowspec-exp1-win64**. GitHub may wrap the artifact in an additional ZIP; extract both layers. Keep the SHA256SUMS.txt and source ledger.
4. Extract the complete inner package into a new SSD folder. Do not mix runtime, launcher, shader replacements or DLLs from different versions. Preserve your working release and saves separately.
5. Close any prior launcher. Double-click Play-LowSpec.cmd (or run Launch-LowSpec.ps1) to start the unmodified graphical launcher with both LowSpec switches. Use vodka-launcher.exe directly for its original behavior, or select an individual profile from PowerShell.

The workflow retains the upstream native Windows checks, shader and runtime regressions, launcher tests, runtime/launcher compilation, matching shader deployment and ZIP integrity verification. It downloads the upstream v0.8.5 redistributable baseline with the existing pinned checksum from the original repository, not the fork. No automatic release publishing. No proprietary game assets are packaged.

## Local build / source replay

Use Windows x64, Git, Python 3.11+, Rust stable matching the upstream toolchain, MSVC C++ Build Tools with Windows SDK, Node 22 and pnpm 10. Use a new short path on SSD. The workflow is authoritative for packaging and required redistributables.

~~~powershell
git clone --branch develop https://github.com/jpfalves/vodka-legacy-lowspec.git
Set-Location vodka-legacy-lowspec
git config core.autocrlf false
git config core.longpaths true
git init vodka-base
git -C vodka-base fetch --no-tags https://github.com/skuza-oss/vodka.git 926b76cb0a931daeb6f8bf04cd99907f4ff2f1cf:refs/heads/vodka075
git -C vodka-base fetch --no-tags https://github.com/skuza-oss/vodka.git 0f331e0875b1fec4acfb663a098a4d4bd7bc0fdc:refs/heads/vodka076
python tools/prepare-vodka075.py --vodka vodka-base --out vodka-candidate --ledger candidate076.json
python tools/verify-vodka071-source.py --source vodka-candidate --ledger candidate076.json --expected-tree afb2758358de1e55bb12284484bfd3d0a811c8c9
python tools/lowspec/test_apply_lowspec.py
python tools/lowspec/apply_lowspec.py --source vodka-candidate --ledger candidate076.json --out-ledger lowspec-source.json
Set-Location vodka-candidate
.\tools\fetch-ffx.ps1
cargo test --locked -p larp-gpu --lib lowspec_
cargo build --locked --release -p larp
Set-Location launcher
pnpm install --frozen-lockfile
pnpm test
pnpm run build
Set-Location src-tauri
cargo build --locked --release
~~~

Stop on any nonzero exit code. For a complete distributable package use the CI workflow, including matching replacement shaders, launcher, redistributables and deployment checks. The source ZIP alone is not executable.

## Running from the extracted package

~~~powershell
# GUI launcher, experimental profiles (close existing launcher before each run)
.\Launch-LowSpec.ps1 -Profile Both
.\Launch-LowSpec.ps1 -Profile Memory
.\Launch-LowSpec.ps1 -Profile Mesh
.\Launch-LowSpec.ps1 -Profile Baseline

# Original PowerShell launcher, with both experiments
$env:LARP_LOWSPEC_4GB = '1'
$env:LARP_LOWSPEC_MEMORY = '1'
$env:LARP_LOWSPEC_MESH = '1'
.\Launch-LARP-NoMesh.ps1 -Resolution 1280x720
Remove-Item Env:LARP_LOWSPEC_4GB,Env:LARP_LOWSPEC_MEMORY,Env:LARP_LOWSPEC_MESH -ErrorAction SilentlyContinue
~~~

The GUI wrapper starts the original launcher with a process-local environment. Confirm the runtime log contains the LowSpec policy messages and actual ring size; if the GUI does not forward inherited variables, use the original PowerShell launcher with explicit environment flags. No system-wide variables are required. Keep the same game settings, card/stream budgets, driver, cache state and save across experiments.

## Acceptance gates and rollback

- Build and verify the baseline source ledger; run overlay transformation tests and native Rust tests, then the existing WARP/debug-layer regression suite.
- First run baseline with both switches off. Use the same save/camera, 720p, same FSR/render settings, FG off, and warm cache. Repeat baseline, memory only, mesh only, both. Record at least 120 seconds of gameplay per run, then a longer 20–30 minute session when stable.
- Confirm log: "LowSpec OBJ-01 memory policy enabled", "LowSpec OBJ-02 mesh scratch policy", and "mesh emulation runtime buffers ready" including actual ring, output_mb and pool_mb.
- Compare native FPS, median/p95/p99 frame time, GPU wait, local/shared DXGI usage, RAM/commit headroom, dropped draws, missing geometry, NPC textures and crash status. Do not use menu FPS or generated FPS as gameplay results.
- Keep the original 32-slot policy if geometry, synchronization, or native frame pacing regresses. Disable memory independently if texture churn increases. Restore the original package if device hangs occur. Do not intentionally reproduce system-wide hangs.
- Use tools/memory-lifecycle.py and tools/nomesh-bench.py for existing log analysis and controlled benchmarks. Actual GPU tests remain mandatory; synthetic pool arithmetic is not measured VRAM savings.

Next work after measured evidence: determine per-shader compute/raster bottlenecks using existing phase telemetry; audit genuinely redundant dispatches and data movement before changing the translator or shader ABI. Avoid global fast math, blanket pipeline skipping, arbitrary hard caps, and forced mesh fast-path selection.
