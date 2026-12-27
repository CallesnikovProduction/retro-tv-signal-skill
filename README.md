![retro-tv-signal-skill-banner](assets/retro-signal-banner.png)

# Retro TV Signal

An Agent Skill and local video filter for a restrained software CRT look. Scene sampling and display effects run on separate clocks: a held pose can stay still while the light, grain or raster changes. The filter takes your existing video or rendered motion graphics and writes a new file.

| Preset | Main accent |
| --- | --- |
| `warm` | Amber light, phosphor dots and a brief vertical sync slip |
| `violet` | Horizontal raster and cool light that flickers behind bright shapes |
| `navy` | Deep shadows and brief, sometimes uneven dips in highlight brightness |

All three presets include grain. White tracking lines are off until requested.

## Quick start

Use Python 3.9 or later and put `ffmpeg` (with `libx264` and AAC encoding) and `ffprobe` on `PATH`. From the repository root:

```sh
python -m pip install -r scripts/requirements.txt
python scripts/check.py
python scripts/apply_retro.py "input.mp4" "input.violet.mp4" --preset violet
```

To add fine white tracking lines without adding the preset's 24 Hz source hold:

```sh
python scripts/apply_retro.py "input.mp4" "input.navy-tracking.mp4" --preset navy --scene-hz 60 --set white_lines=0.28
```

The bundled tests and example workflow were run with Python 3.12.16, NumPy 2.3.5, Pillow 13.0.0 and FFmpeg 7.1.6. Other versions and editor integrations were not verified.

Use `--audio none` to export silently. Otherwise the first source audio track, if present, is encoded as AAC. Output is a constant-60-fps SDR H.264 MP4 without alpha. The script refuses to overwrite a file unless `--overwrite` is passed; input and output cannot be the same path.

## Use with an agent or editor

For Codex, copy the repository contents (excluding `.git/`) into `.agents/skills/retro-tv-signal/` in your project. Keep `SKILL.md`, `scripts/` and `references/` together. Invoke it in Codex with `$retro-tv-signal`, then name the local clip and requested look. For other agents, use their equivalent skill discovery path.

For a video editor or compositor, export an SDR plate, process it and import the new MP4. This is a file-based handoff, not a native effect or plug-in for your editor.

- [Agent workflow](SKILL.md)
- [Look controls and examples](references/tuning.md)
- [Subprocess integration, media constraints and verification](references/integration.md)
- [Python RGB24 frame API](references/python-api.md)
