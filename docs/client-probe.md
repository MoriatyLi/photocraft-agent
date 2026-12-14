# Native client V02 reproduction

Run with the pinned PhotoCraft CLI and Python 3.12+ with `requirements.txt`.
The CLI's `mcp` subcommand is headless by default on 0.10.0. Do not add `--headless` or use `--bridge`: bridge previews use window screenshots, not headless compositing. The probe makes random 256² RGB test inputs in a private temporary workspace; never change it to load personal photos.

Use the matching example in `examples/` and a temporary MCP profile (don't overwrite an existing config). First enable only `photocraft_probe`. Approve only the reviewed local probe if prompted; no network/filesystem approval is required for its image editing. Use this prompt in each client:

> Use only the PhotoCraft synthetic probe. For each of three rounds, call `next_pair` with `{}`. Compare the first PNG (before) and second PNG (after) visually. Then call `answer` with the exact keys `number`, `position`, and `color`; for example `{"number":1,"position":"TR","color":"green"}`. Use the actual round and visual answer, not the example. Positions: TL/TR/BL/BR. Colors: red/green/blue/yellow/cyan/magenta. Do not use keys such as `round`, `quadrant`, or `new_color`. If either image is unavailable, stop instead of guessing. Do not use shell, filesystem, browser, or other MCP tools.

Acceptance is all three rounds correct and exact restored pixels, independently per client. A machine oracle and displayed image blocks are useful prerequisites, not proof the model saw them. Record the protocol and host/model outcomes separately. Change to the editor server only after synthetic verification. Enabling a remote model can send rendered pixels to that model; do not load private originals unless that receiving client is approved.

## Antigravity CLI (isolated Windows setup)

1. Create an empty scratch workspace. In that workspace only, save the probe entry from [the Antigravity example](../examples/antigravity-mcp.json) as `.agents/mcp_config.json`, replacing placeholder paths with the actual Python, probe and CLI paths. Do not copy the editing server into the test config.
2. Use a temporary session settings JSON to allow only `mcp(photocraft_probe/next_pair)` and `mcp(photocraft_probe/answer)`. Deny `command(*)`, `read_file(*)`, `write_file(*)`, `read_url(*)`, and `execute_url(*)` for this probe. Do not use the all-permissions override. The CLI's provider account still needs to be signed in.
3. From the scratch workspace use `agy --settings <temporary-settings.json> --sandbox --model gemini-4-neon-medium --disable-slash-commands --output-format stream-json --print-timeout 240s -p <probe-prompt>`. On Windows a CLI installed outside PATH may be under `%LOCALAPPDATA%/agy/bin`. Verify the event stream only calls the two named MCP actions; record PNG counts, independent oracle answers and exact restoration. A CLI pass does not certify the desktop app.

References: [Antigravity workspace MCP configuration](https://antigravity.google/docs/cli/mcp/), [scoped tool permissions](https://antigravity.google/docs/permissions/), [headless CLI](https://antigravity.google/docs/cli/headless/).
