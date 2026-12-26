# LowSpec V2 — authorized Vodka 0.9.0 port

**Source preflight only — not a Windows release.** The wrapper/tooling comes from the 0.9.2a branch, but the actual proposed runtime base is the authorized original 0.9.0. No 0.9.2 binaries, game assets, or compiled shaders are copied into a 0.9.0 package.

- Original 0.9.0: `e71f45ab581e2a6e4562e3dd4413ee72a29add5b`, tree `d4bbacb175fa07b8cfcdbc541c1ba566a2a7be12`.
- Original 0.8.1 ancestor: `da4549a766325faecbd58d7c0b830b1614d2b44b`, tree `204f8129ac662a9edfa45b92cbc3151420365c88`.
- Verified Legacy 0.8.11 replay tree (NoMesh reference): `3ec96f22c9cd5a36cf7ef46d810ba8e80e87e78f`.

GitHub compare reports 394 upstream commits between 0.8.1 and 0.9.0. Original 0.9.0 has no `crates/larp-gpu/src/mesh_emu.rs`. A verified three-way integration is required; copying a module or applying patches blindly cannot establish ABI, shader or resource-lifetime correctness. A clean mechanical merge also is not a release. The synthetic portable tests cover clean merge, conflicts, tree mismatch, and existing output refusal.

## Reconstruct

Use the authorized private source checkout or a Git bundle that preserves both commits and their trees. The CI uses read-only `VODKA_SOURCE_READONLY_KEY` (fine-grained GitHub token scoped to `jpfalves/vodka-source`, Contents read), stored as an Actions secret in the fork; never put credentials in code, logs or chat. Source preflight uploads only the identity/conflict report. It neither builds nor publishes a binary.

```powershell
python tools/test-prepare-lowspec090.py
python tools/prepare-lowspec090.py --vodka ../vodka-source --out ../vodka-candidate-090 --report ../lowspec090-report.json
```

If exit code 3, keep the generated detached worktree; use `git status --short` and the report to resolve each conflict consciously. If no conflicts, inspect the staged changes and resolve version/launcher/shader contracts before committing. The script does not change source branches. The merge's two tree identities and proposed candidate are in the report.

## Runtime work and Windows release gate

1. Port compute mesh emulation with required buffer bounds, wave32/64 behavior, shader pairing, fences, dependency lifetimes and complete geometry. Preserve separate original GPU path. No draw skipping.
2. Integrate the adaptive policy in `experiments/lowspec-v2` into actual memory ownership and optional idle reclamation. Preserve required allocations and existing pressure controls. Compare CPU/render scheduling with measured evidence before applying worker limits.
3. Retain the original matched graphical launcher, FSR and frame generation. Keep 0.9.0's driver/SDK and shader coherence; explicitly reconcile version manifests and lockfiles. Do not reuse unrelated caches.
4. Commit reviewed runtime changes, then test on Windows x64 per the candidate's own build/test scripts. Validate DXGI/D3D12, shader deployment, launcher regression checks, and ZIP extraction/content checks. Use real GTX 1050 Ti gameplay separately; record native FPS, VRAM/nonlocal memory, CPU submit latency, frame pacing and a stability run.
5. Package only after checks pass; include source identity, SHA256 and matching native executable/launcher/dependencies. No copyrighted game content and no automatic publication.

The earlier 0.9.2a branch and its separately tested independent policy remain intact.
