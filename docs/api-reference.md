# MCP API (alpha)

Use newline-delimited JSON-RPC 2.0 over stdio with MCP initialize/initialized. The host owns the model and is responsible for rendering image content. The service returns actual decoded/re-encoded or native PhotoCraft PNG blocks, not screen captures.

| Tool | Inputs besides document and revision | Result |
|---|---|---|
| inspect_document | none; no identity needed on first call | editor document token, revision, active layer ID, layer/selection details, actual composite PNG and labeled mask planes |
| search_commands | query, limit, offset, enabled, wrapped (optional); no identity | machine-readable live registry subset; does not execute an edit |
| describe_command | command, no identity | upstream notation and wrapper subset; runtime enabled state is context-specific |
| edit_and_observe | layer, request, command, params | apply exactly one approved edit, validate expected document/revision/active layer. Top-level image blocks are labeled in the `frames` array in matching order |
| inspect_region | x, y, width, height | native-size composite crop; PNG, never a blown-up proxy |
| inspect_mask | same region + label from `mask_info` | exact grayscale raw raster-mask crop; vector-only records expose paths, not a substitute grayscale |
| inspect_effective_mask | same region + layer ID | isolated native 8-bit pixel/vector mask coverage; not original alpha, blend coverage, or final document composite |
| inspect_effective_filter_mask | same region + Smart Object layer ID | isolated native 8-bit smart-filter-stack mask blend weight (density applies; feather metadata ignored by 0.10.0) |
| analyze_image / compare_last_edit | none | RGB + alpha histogram or change pixel count and box; coordinates refer to the labeled rendered frame |
| list_history | none | current engine history and undo status |
| create_checkpoint / restore_checkpoint | request; restore requires checkpoint | original native snapshot hash, reopened pixel check (full or explicitly proxy), next revision on restore |
| create_branch / switch_branch | request, branch | local fork; switching first saves outgoing work, then loads a verified candidate |
| list_checkpoints | none | opaque ids, branches, available checkpoints and paused state |
| pause / handoff / resume / cancel_handoff | request | freeze writes; handoff emits editable copy basename in session output; resume imports only the issued copy; cancel, when supported, recovers the frozen snapshot |
| export_document | **new** name e.g. `final.png` or `edit.pcraft` | read-only native export/copy, SHA-256, writes only beneath private session output and never overwrites |

`request` must be unique per logical operation. The immediately repeated request can return the previous result while that revision stays current; an older id is rejected, not replayed. A blocked observation requires re-inspection; a dead engine requires deliberately reopening a verified copy at startup. Reopen resets native undo, while logical revisions cannot go backward in the existing session.

`paint.stroke` accepts a bounded native XY pressure path on the active pixel layer or its existing raster mask, with normal mode, explicit RGB color, and controlled size, hardness, flow and opacity. Custom tips, tilt and wheel are not exposed.

Use `paint.cloneStamp`, `paint.healingBrush` or `paint.spotHealing` on a visible pixel working layer above a retained base (duplicate first). Clone/heal require a source point; spot repair requires `proximityMatch`, `contentAware` or `createTexture`. Inputs are explicit document coordinates, with no cross-layer/clipboard sampling. An active selection constrains these edits.

`inspect_mask` returns the stored plane; `inspect_effective_mask` asks the pinned native engine to rasterize saved pixel/vector masks onto a disposable opaque layer, then reads alpha. It preserves mask density, feather, invert and enable flags but excludes original layer content alpha, ancestor masks/clipping, opacity/blending, selection, effects and smart filters. A layer without a supported mask is rejected.

`inspect_effective_filter_mask` reads the version-bound native blend weight for the smart-filter stack. An enabled mask uses stored coverage/density; a disabled mask is fully weighted. Neither represents per-filter opacity, actual color change or compositing. Toggle with the explicit `enabled` boolean in `layer.smartFilter.disableFilterMask`. `layer.smartFilter.deleteFilterMask` removes that mask only; undo can restore it. Upstream 0.10.0 ignores filter-mask feather metadata and has no native direct density/feather/inversion setter for this mask type.

`layer.vectorMask.add/edit` accept bounded single closed polygons on unlocked top-level pixel layers and support explicit enable/link, density and feather controls. No multiple subpaths, Bézier handles or implicit invert toggle. `select.rect` accepts ellipse/composition flags; `select.colorRange` supports sampled RGB points/colors, hue presets, and tonal ranges. In 0.10.0 Color Range replace respects an existing selection. Deselect first for a fresh full-canvas search.

`layer.setAdjustment` edits a supported active adjustment layer without baking pixels, and can patch curves, levels, exposure, brightness/contrast, vibrance, hue/saturation, color balance and photo filter. The neutral-gray point uses sampled pixels, not Kelvin. For Camera Raw, query `describe_command` for field names and units. HSL arrays contain eight channels in red/orange/yellow/green/aqua/blue/purple/magenta order; give whole nested controls (e.g. complete grading wheel). Parameter availability is not evidence of every photographic effect.

Canvas edits use the current document's top-left coordinate system. Resize/quarter-turn/flip/crop are document-wide; dimensions and prior region coordinates may change. Crop retains out-of-canvas pixels in the editable project (not safe redaction) and clears selection. Dimension changes invalidate cross-frame comparisons. Layer selection is a revision-changing command with a distinct explicit destination layer id. Red overlay marks low raw coverage, not a promise that all red pixels are unaffected. Histogram endpoints are code-value counts, not proof of clipped sensor data. Layer names, project paths or editable originals are not fit for public logging.
