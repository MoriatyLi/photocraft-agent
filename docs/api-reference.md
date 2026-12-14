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
| analyze_image / compare_last_edit | none | RGB + alpha histogram or change pixel count and box; coordinates refer to the labeled rendered frame |
| list_history | none | current engine history and undo status |
| create_checkpoint / restore_checkpoint | request; restore requires checkpoint | original native snapshot hash, reopened pixel check (full or explicitly proxy), next revision on restore |
| create_branch / switch_branch | request, branch | local fork; switching first saves outgoing work, then loads a verified candidate |
| list_checkpoints | none | opaque ids, branches, available checkpoints and paused state |
| pause / handoff / resume / cancel_handoff | request | freeze writes; handoff emits editable copy basename in session output; resume imports only the issued copy; cancel, when supported, recovers the frozen snapshot |
| export_document | **new** name e.g. `final.png` or `edit.pcraft` | read-only native export/copy, SHA-256, writes only beneath private session output and never overwrites |

`request` must be unique per logical operation. The immediately repeated request can return the previous result while that revision stays current; an older id is rejected, not replayed. A blocked observation requires re-inspection; a dead engine requires deliberately reopening a verified copy at startup. Reopen resets native undo, while logical revisions cannot go backward in the existing session.

`paint.stroke` accepts a bounded native XY pressure path on the active pixel layer or its existing raster mask, with normal mode, explicit RGB color, and controlled size, hardness, flow and opacity. Custom tips, tilt, wheel and clone/heal are not exposed.

Mask metadata describes saved raw planes (and flags); no effective-mask raster is fabricated. Red overlay marks low raw coverage, not a promise that all red pixels are unaffected. Histogram endpoints are code-value counts, not proof of clipped sensor data. Layer names, project paths or editable originals are not fit for public logging.
