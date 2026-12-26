# LowSpec V2 integration branch — stage 1

The final target remains Vodka 0.9.0 with the latest Legacy 0.9.2-a compatibility backport, LowSpec optimizations and the original matched launcher, F9/F10, FSR and frame generation. This branch is not a release.

- Source: authorized, read-only `jpfalves/vodka-source` at `e71f45ab581e2a6e4562e3dd4413ee72a29add5b`.
- Public Legacy reference: v0.9.2-a source archive at release commit `999b5fc01317b5707a6a39b80f1923bd3f9de746`, pinned SHA-256 `e89ff4acd5aa9f2ef1ec01fa97a94baba40411dbb10c20211395bb3898006fc4`. Compare archive paths to the existing 0.8.11 / 0.9.0 merge stages; no automatic resolution.
- First actual source integration: optional `LARP_LOWSPEC_4G=1` budget governor on a clean pinned 0.9.0 checkout. Only 3–4 GiB dedicated adapters are affected; raw DXGI budget and explicit lower user cap remain ceilings. Lower immediately, recover by at most 64 MiB per second. The existing minimum 160 MiB margin and extra FG reserve remain intact, so the nominal target at a full 4 GiB budget is at most 3891 MiB before FG reserve. No live resources are released by this governor and no renderer geometry is skipped. No claim of increased FPS.
- Run portable governor tests and Windows typecheck independently of mesh conflicts. The Windows check does not build a ZIP or prove gameplay.
- No private-source archive or binary is uploaded in this evidence workflow; only status and identity metadata.

Next: consciously resolve each GPU/shader/launcher conflict against the release reference, bring over applicable 0.9.2-a correction dependencies, rebase the governor into the resolved cardmem implementation, then compile and validate a matching Windows package. 15 FPS and Full HD upscaled/2x FG remain experimental hardware-test goals.

## Verified scoped runtime integration — 2026-12-26

- [CI 51944157698](https://github.com/jpfalves/vodka-legacy-lowspec/actions/runs/51944157698): embedded budget governor, 3 Windows tests passed.
- [CI 51950989757](https://github.com/jpfalves/vodka-legacy-lowspec/actions/runs/51950989757): public Legacy `root-cbv-bounded-tail.patch` adapted to the native 0.9.0 caller while preserving its null-view fallback. Windows typecheck, 3 budget regressions and 1 root-CBV regression passed. Resulting draw blob `9ea897b156bdbcd8d4072eef23936eca5b6baecd`. The mesh-specific caller remains pending.
- Next scoped correction: native root-SRV bounded upload padding, retaining shader-address bias and zeroing the tail; the public upload-block boundary helper is included. Promoted constant SRV changes and WARP regression dependencies are still pending. CI will validate the two native regressions; no executable or gameplay claim.
