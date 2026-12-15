# Test report · Windows · 2026-12-14

**2026-12-15 update** · [Current Windows results](pilot-acceptance.md) supersede the earlier pending statuses for desktop V02, CR3, PSD, auto exposure and CPU/GPU comparison. Full run passed 131 tests with no skips. The original dated observations follow.

## V01 and V02

Pinned executable: PhotoCraft CLI 0.10.0 (`8407d9ccb125af52944fca9d228383459f94aaef`), binary SHA-256 `109a13782578b03f56d7f3180b3729d9555ece5e936baeb5672ec2dcb28fbf51`. Headless CPU path; no window automation. V01 direct official MCP exposed 25 tools and found 918 command IDs. Dedicated roots rejected outside absolute and traversal reads, and opening synthetic RGB matched its decoded baseline. A machine oracle separately passed 3/3; this is protocol evidence, not native client evidence.

**Codex V02 passed** with actual authenticated Codex CLI 0.177.4, GPT-6.3 Astra / High, one ephemeral synthetic-only MCP server, built-in tool review. Actual event records contained two PNG image blocks for every pair and three reply tool calls. The independent oracle decoded images and tested pixel, history, layer, active layer, selection and source restoration.

| Round | Model answer | Edited pixel SHA-256 prefix | Restored pixel SHA-256 prefix |
|---|---|---|---|
| 1 | TR / blue | f2a0d1ff5a95 | e048c22da261 |
| 2 | TL / magenta | bdaa5f9aca06 | e048c22da261 |
| 3 | TL / green | 7ede18637a9b | e048c22da261 |

**Antigravity CLI V02 independently passed**, 2026-12-14, Windows, native `agy` 1.5.30 with Gemini 4 Neon (Medium). An isolated workspace used only the synthetic probe. The CLI stream recorded exactly three `next_pair` and three `answer` calls, all completed; no other tools were called. The probe emitted two real PNG blocks per pair and one restored PNG per answer. An independent pixel oracle validated each answer, and the probe verified layers, history, selection, source integrity, and exact restored RGBA pixels. Scoped permissions and the global configuration were not changed; only temporary session settings were used.

| Round | Model answer | Edited pixel SHA-256 prefix | Restored pixel SHA-256 prefix |
|---|---|---|---|
| 1 | BR / red | 24b7176ab1f0 | 379bfdaf1063 |
| 2 | BL / red | b17f9a59b3ec | 379bfdaf1063 |
| 3 | TL / yellow | d0519bbfc6bc | 379bfdaf1063 |

An earlier dry run with Neon High identified the first image pair correctly but sent invalid key names to `answer`; it is **not** counted toward 3/3. The reproduction prompt now names the wire keys exactly. This is CLI acceptance, not desktop UI acceptance.

## Core, data and images

- C01: live output and pinned Rust/UI index, seven document states, 918 unique engine ids. 146 were not enabled in those sampled states. See the audit for incomplete functionality/parameter denominators.
- E01/E02: on-windowless real-engine tests rejected stale revision, wrong target and replacement document. Duplicate requests did not execute twice. On injected preview failure after actual write, edits stayed blocked and inspection recovered without replay. Queue tests covered concurrent calls, cancelled waiting requests and a dead transport.
- V03: verified synthetic exact protected pixels, hard mask and feathered masks, raw bitmap and filter-mask tiles plus vector path metadata. No claim that raw and effective mask coincide.
- V04: all five 768² crops for synthetic 24 MP matched the full-lossless engine reference, ~0.329–0.347 s from native temporary export. A 2048² high-entropy input exceeded the 5 MiB engine PNG cap at native and 1536 side; 1024 worked (~3.43 MB). The separate 4 MiB ROI PNG cap rejected an oversized crop; 768² passed.
- R01/R02: independently tested snapshot reopen, stale/duplicate requests, corrupt candidate rejection, independent forks, exact small-file pixel proof, paused file handoff and re-import after a second headless writer changed a filter. Desktop manual handoff remains unvalidated.
- P5 monitor: loopback/authentication, double opt-in pictures, metadata redaction, current-user DPAPI on Windows, Chrome reading real observations, editor continued when viewer closed.
- A02: `bench.py`, five synthetic rectangular-fill samples per size, one cold start each. 512×384 median edit/RPC-render 1.1/5.9 ms, engine peak working set 28.9 MiB. 6000×4000 median 1.7/369.7 ms (1536×1024 preview), engine peak 295.9 MiB, full PNG export 269.1 ms. Cold startup ~110–113 ms. Not a production SLO, no GPU, monitor or model latency included.

See `TASK_STATE.md` for A01 and remaining acceptance. No photographs, test images, keys or raw client transcripts are in the repository.

## A01 — local Meili photograph

The RGB8 JPEG case used the pinned CLI for all editing. Two workflows retained separate editable layers for underlying dawn balance, masked snow detail, sky adjustment and snow color. Both native files reopened with three mask-bearing layers and three smart filters, and independently exported exactly the same decoded 1920×1280 RGBA pixels as their deliverables. The saved branch returned to the natural version, the exact-size ridge crop rendered, and the input SHA-256 was unchanged. The two variants had equal visible channel endpoint counts (R 4,531; G/B 0); this is not proof of sensor highlight retention. Local previews were visually reviewed in Dot, not sent to Codex or Antigravity. Full CR3, PSD and autonomous tuning acceptance remain open.

BRUSH01: a real engine stroke changed pixels. A 100% pressure stroke was broader than a 20% stroke; explicit grayscale mask painting left a sample outside the stroke unchanged, and invalid coordinates were rejected.

## Expanded editor validation

- TONAL01: seven native adjustment layers (levels, exposure, brightness/contrast, hue/saturation, vibrance, color balance, photo filter) render, preserve protected pixels, save/reopen and accept controlled parameter updates. Existing curves can be patched in place. Neutral gray-point sampling was tested independently.
- RAW01: 49 validated public Camera Raw fields. Real Smart Object tests cover HSL, tone/channel curves, grading, detail and grain/vignette groups; verify edited pixels, intact alpha, stored params, shallow patch persistence and exact undo. Results do not certify every parameter in isolation.
- GEOMETRY01: native dimensions, quadrant/pixel transforms, resize modes, nested-layer limits, deliberate keep-pixels crop/reopen and layer property operations were verified. Post-resize comparison rejects a preceding different document size; a cropped editable source must not be used as a redaction.
- MASK02: separate native engine matches combined pixel/vector render alpha byte for byte at 8-bit precision (density, feather, invert and disabled states). Independent tests cover original-content alpha, adjustment layers, large exact-size crops, read-only identity/revision and invalid targets. Effective coverage is not final composite or effective smart-filter coverage.

## Retouch and selection batch

- RETOUCH01: native clone stamp, healing brush and three spot-healing modes changed decoded pixels only within the selected region. Source hash and protected base remained intact; undo restored exact pixels. Tested duplicate working layer, duplicate/stale requests, reopen and brush parameters.
- SELECT01: native ellipse/intersection, RGB sample and sampled point, highlight selection, select-all and invalid parameters; compare the actual grayscale selection pixels. Color Range replacement is scoped by an existing selection in 0.10.0.
- FILTERMASK01: native smart-filter-stack mask strength matches a dedicated rendered oracle at the output precision. Tests include disabled/removed state, undo, inverted selection, density, a 2160px-wide native crop, and unchanged live state. The pinned engine ignores filter-mask feather metadata; the API does not expose a setter that the engine lacks.
- VECTOR01: native single-polygon vector masks, explicit activation and density/feather, combined pixel+vector coverage, path and lock safeguards, exact revision controls, undo and re-open. Complex paths and group/adjustment targets remain unsupported.

## Layer sampling, paths, and fine geometry batch

- RETOUCH02: clone/heal current-and-below or all, and three composite spot modes were verified on a blank normal top layer. Exact composite source and protected pixels were checked under a hard selection. Reopening preserved the edited pixels, and hiding the repair layer restored the earlier rendered image exactly.
- VECTOR02: tests cover native Bézier knots, ordered boolean operations and both fill rules, explicit inversion, pixel/vector coverage against a native oracle, lock/revision guards and undo/reopen.
- GEOMETRY02: native arbitrary rotation and affine tests assert asymmetric pixel placement, interpolation, translate/shear/scale, document versus layer output geometry and exact undo. Guide, mask, lock, context and output-size guards are covered; projective transformations are not.
- LAYER02: native groups and moves by identity, rejecting a locked Background and selecting a nested layer despite duplicate display names. Group structure survives checkpoint when the top-level group is selected. Moves preserve pixels and support native undo.

## Perspective, linked masks, and nested repair

- GEOMETRY03: bounded native four-corner perspective; independent inverse mapping matched a true trapezoid and off-origin bounds for nearest and bilinear. Tests reject bad winding, bad convexity, horizons, singular/excess-scale maps, padded output above the adapter budget and attempts to override source bounds. Undo restored original pixels.
- MASKWARP01: native nearest-grid transforms on pixel-only, vector-only and combined masks. Translation, reflection, quarter turn and enlargement kept masks attached; density/feather properties persisted, and undo/reopen succeeded. Whole tile envelopes, including hidden extents, are budgeted. Disabled, unlinked, locked or changed snapshots fail before mutation; an editor-level test verifies valid and altered digest routes against actual mask coverage.
- RETOUCH03: native clone, heal and three spot variants on guarded nested working layers, preserving exact regions outside a hard selection and the original base hash. Cross-layer sampling from nested groups and locked-child/ancestor edits are rejected without revision changes.
- CHECKPOINT02: a native load that selected an ancestor instead of a single verified nested child was corrected only in the isolated candidate. Full structure and pixels were rechecked before the live session changed; no content mismatch was normalized.

Final integrated suite: **113/113 passed** against real CLI and static pinned audit when the documented environment paths were populated.
