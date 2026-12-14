# State — PhotoCraft Agent

**Pilot queue — 2026-12-15** · The Windows connection was lost after the first four gates. The remaining eight are unverified. Use the [acceptance runner and independent manual gates](docs/pilot-acceptance.md) on this branch. Do not import or publish private fixtures. The original implementation remains available on develop.

**Milestone:** runnable Windows alpha on the real-origin development branch. P0 native gate passed independently in Codex CLI and Antigravity CLI; P1 inventory and P2–P5 subsets implemented. The editor now gates 63 commands; see [feature checklist](FEATURE_TODO.md). Not a full coverage or production release.

| Phase | Current evidence | Next |
|---|---|---|
| P0 | Codex CLI and Antigravity CLI native V02 both 3/3 with exact restoration. | Optional separate Antigravity desktop UI validation. |
| P1 | Runtime registry, pinned Rust/menu reverse audit, seven sampled states, coverage table. | Resolve remaining menu classifications and parameter constraints, establish denominators. |
| P2 | Serialized pinned engine, identity/revision/write guard, curated layers/selections/masks/curves/smart-filter calls; seven additional adjustment types, resize/crop/rotation, expanded Camera Raw, native retouch with a separate blank layer, color selections, group/move, compound vector masks, bounded affine/rotation/four-corner perspective and integer transforms with linked masks; restricted nested retouch and verified child-focus recovery. | Advanced brush dynamics, remaining filters, targeted multi-layer/multi-document rules. |
| P3 | Real PNGs, precise local crops, raw mask gray/overlay, vector metadata and isolated pixel/vector coverage; labeled proxy and histograms. | Context-dependent final composite masks, native ROI, further color/depth types. Smart-filter stack mask weights are now observable, separate from visible filter effects. |
| P4 | Verified native snapshots, named forks, recovery, isolated manual handoff simulation and safe no-overwrite export. | Real desktop handoff, carry session history across restarts without replay, model-directed tune/compare/restore loops. |
| P5 | Local optional monitor, five CPU measurements per size, 24 MP / oversized preview tests, dependency/config examples. | Clean-host installer verification, GPU comparison, soak/cancel stress and formal release. |

The incoming working tree contained eight untracked Python files and a reconstructed local snapshot. Its file tree matched the genuine upstream project `origin/main` at `b1f784ed5003642475fed73c09d637b549e6c80e`. Development branched from that commit without replacing the old local main or discarding its untracked work. No force push.

Agent assignments and integration graph: [docs/agent-tasks.md](docs/agent-tasks.md). Live test evidence: [docs/test-report.md](docs/test-report.md). Git commit history remains the authoritative commit ledger (run `git log --oneline develop`).

**2026-12-15** · [7de283f](https://github.com/MoriatyLi/photocraft-agent/commit/7de283f924df111e89be98ea324b32f2f88c5dd8) passed five extension cases on the pinned engine. See [scope and validation](docs/extension.md). Remaining gates: RAW-01, IO-01, AUTO-01, SESSION-01, DESK-01, PERF-01, REL-01 and COV-01. The original CR3 reader returned a warning about JPEG substitution. Do not report this as RAW.

**Resume:** Read this file and compare `git status -sb` and `git log` against the remote development branch. Use [README](README.md) to rerun the pinned tests. Local session `checkpoints/index.json` is advisory metadata, not authentication; verify project hash from a trusted record before restoring a known native copy as a new editor session. Never auto-replay uncertain writes or assume the desktop application has released a handoff file.

**A01 (local RGB8 JPEG)**: ran the native versioned editor on one Meili sunrise scene, generated separate natural and warmer-gold alternatives, used independent sky/snow masks and localized noise reduction/sharpening, inspected a 640 × 390 1:1 ridge crop, restored the natural branch, and confirmed source SHA-256 unchanged. Both 1920 × 1280 projects reopened with 3 mask-bearing layers and 3 smart filters; both re-exported byte-identical decoded full-resolution pixels. No CR3/PSD fidelity, external-host vision, or effect-free halo guarantee is inferred. Private files were not included in version control.
