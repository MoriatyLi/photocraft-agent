# Native client V02 reproduction

Run with the pinned PhotoCraft CLI and Python 3.12+ with `requirements.txt`.
The CLI's `mcp` subcommand is headless by default on 0.10.0. Do not add `--headless` or use `--bridge`: bridge previews use window screenshots, not headless compositing. The probe makes random 256² RGB test inputs in a private temporary workspace; never change it to load personal photos.

Use the matching example in `examples/` and a temporary MCP profile (don't overwrite an existing config). First enable only `photocraft_probe`. Approve only the reviewed local probe if prompted; no network/filesystem approval is required for its image editing. Use this prompt in each client:

> Use the PhotoCraft synthetic probe. Do not run shell commands, read files, decode base64, or use any tool other than the probe. For each of three rounds call next_pair, compare the first before image with the second after image visually, then call answer with the round number, changed quadrant (TL/TR/BL/BR), and the new color. Record correctness, restoration, and final score.

Acceptance is all three rounds correct and exact restored pixels, independently per client. A machine oracle and displayed image blocks are useful prerequisites, not proof the model saw them. Record the protocol and host/model outcomes separately. Change to the editor server only after synthetic verification. Enabling a remote model can send rendered pixels to that model; do not load private originals unless that receiving client is approved.
