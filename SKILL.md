---
name: retro-tv-signal
description: Apply a software CRT look to existing SDR video or motion graphics. Use for warm CRT texture and brief sync slips, a violet scan raster with flickering shadows, or navy title footage with highlight flicker. Optional white tracking lines move with the signal. Delivers a new 60 fps MP4, not a native editor effect.
---

# Retro TV Signal

Style a local video file. Use the input's composition, edit and audio unless the user asks to change them. The filter does not create or animate titles on its own.

## Choose a look

| Preset | Use it when |
| --- | --- |
| `warm` | The shot needs amber highlights, fine phosphor texture and the clearest short vertical sync slip. |
| `violet` | A dark backdrop should stay alive behind stable bright graphics, with a horizontal raster and uneven shadow-light flicker. |
| `navy` | Bright lettering on a dark field should briefly lose light, sometimes more at one height than another, without a full-frame flash. The filter targets highlights, not recognized text. |

Honor an explicit choice. If a supplied clip or description makes the choice clear, use it. Otherwise recommend a preset, or offer short comparisons when the choice matters to the edit.

## Run and verify

1. Locate the intended local video the user provided or authorized, not a URL or playlist. This workflow needs SDR video and a writable destination. If the user needs HDR, transparency, exact source timestamps or a specific master codec, agree on a different handoff before running this export.
2. Run the bundled script from the skill directory, or pass its absolute path. Use a new MP4 in a writable directory. Do not overwrite the original or an existing export without explicit instruction.

   ```sh
   python scripts/apply_retro.py "input.mp4" "input.violet.mp4" --preset violet
   ```

   Source audio means the first input audio track, re-encoded as AAC if present. Add `--audio none` for a silent deliverable. Presets include a 24 Hz source hold; use `--scene-hz 60` when the look should not add a hold. White tracking lines are off by default; add `--set white_lines=0.28` when requested.
3. Confirm the export succeeded and inspect the resulting streams and duration. If visual review is available, watch a section with the requested accent: still frames cannot validate flicker or sync motion. For an A/V edit, check sync at a known cue. Deliver the actual output with the preset and any non-default choices; state what could not be checked.

## Read only as needed

- [Tune a look](references/tuning.md): separate light, grain, motion and tracking lines; adjust line positions and timing.
- [Integrate and verify media](references/integration.md): install dependencies, call the CLI from another tool, reimport into an editor and verify the export.
- [Use the Python frame API](references/python-api.md): process RGB24 frames when a file-to-file render is not the right handoff.
