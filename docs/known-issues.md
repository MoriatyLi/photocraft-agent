# Known limits and blockers

- Antigravity 2.40.0 desktop was available, but native three-round V02 was not run. Its model image forwarding is unverified. Codex's pass is not transferable.
- Apple/Linux, other PhotoCraft versions, GPU, multi-document operations, PSD fidelity, RAW decoding, RGB16, non-RGB color and wide-gamut color management are not supported by this alpha or not validated. This project does not open raw original CR3 by default; a JPEG is not the sensor RAW.
- Runtime command notation is free-form metadata. Browse-only IDs and parameters not in the adapter list are not safe edit targets; unsupported, unavailable and not-yet-tested are separate categories.
- Vector-mask paths are native; exact effective combination of mask density, feather, clip, layer effects and vector coverage is not yet returned. Arbitrary brush, pressure, clone/heal and complete Camera Raw controls are not wired. No GUI automation fallback.
- Exact RGB8 region reads export a temporary full document, not an engine-level ROI. 36 MP decode and bounded output. Large previews and checkpoint comparisons may be proxy-only. Each edit saves a local project to verify observation; large histories consume disk. Monitor only publishes the latest accepted observation.
- After a transport deadline the engine is invalidated; inspect a saved checkpoint before restarting. Branch heads and requests live in the editor process; project snapshots remain on disk but the editor doesn't silently reconstruct the previous conversation state or replay a write. Desktop GO/NO-GO for manual saves remains separate from the second headless writer test.
- Photoshop PSD interchange, production performance targets and native desktop/GPU/Antigravity were not certified.
