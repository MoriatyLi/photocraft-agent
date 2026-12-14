# Dot task graph

All assigned collaborators use GPT-6.3 Astra / High inside Dot; the Windows repo is the source of truth.

| Track | Dependency | Scope/outputs |
|---|---|---|
| 01 Upstream | pinned CLI + exact Rust revision | Architecture, limits, source evidence, compatibility |
| 02 Coverage | upstream and local probe | Runtime inventory across multiple states; browse-only discovery, capability gaps |
| 03 Core | baseline serve/editor | Pinned subprocess, bounded serialized calls, failure/queue semantics |
| 04 Vision | verified engine pixels | Actual PNG crops, statistics, pixel difference and stress checks |
| 05 Masks | native project schema | Raw bitmap / vector path evidence, independent mask tests |
| 06 Professional edits | 01/05 | Real smart-filter and Camera Raw targeting and parameter audits |
| 07 Workflows | 03/04 | Verified project checkpoints, isolated candidate reopen, branch safety |
| 08 Independent QA | baseline plus root integration | P0 protocol/client separation, failure injection, root acceptance |
| Dot integration | all of the above | Version checks, development branch, end-to-end tests, truthful release gates |
