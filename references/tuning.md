# Tuning the signal

## Adjust the feature the viewer notices

| If you want to change … | Adjust … |
| --- | --- |
| The rhythm of source motion | `--scene-hz`. At 24 Hz the 60 fps output repeats a sampled pose for alternating 2- and 3-frame holds. `60` disables the extra hold but does not synthesize missing source frames. |
| The whole look | `--strength` from 0 to 1. Zero bypasses styling and the source hold, but the CLI still decodes, normalizes and re-encodes. |
| How sharply the whole image slips | `screen_y`, `screen_x`, `screen_hz` and `screen_rebound`. Keep the displacement small and the rebound at zero for a short sync error rather than a bounce. Zero both axes to remove the final sync slip. |
| The cool light under bright graphics | `background_light` (used by `violet`). It modulates a broad fixed field gated to dark pixels. It is neither moving geometry nor a global exposure pulse. |
| The light dip in a title | `dip_depth`, `dip_hz`, `dip_seconds` and `dip_vertical` (prominent in `navy`). `dip_threshold` sets which brightness values participate. Bright objects other than text also respond. |
| Fine raster versus visible white lines | `scan_pitch` and related `scan_*` settings change the repeating raster. `white_lines` adds distinct tracking traces that follow the final screen displacement. These are separate effects. |
| Noise amount and clock | `grain` sets its strength, `grain_hz` sets the refresh rate (0 uses a static plane). Turning off tracking lines does not turn off grain. |

Other controls are useful when tailoring a preset to a specific plate:

- **Color and edges:** `black` and `white` set RGB endpoints, `tone_gamma` bends the mapping, and `beam_softness` softens the image. `chroma_dx` and `chroma_dy` separate color edges. The `bloom_*` controls affect bright-area diffusion. To keep the underlying tone mapping neutral, use `black=[0,0,0]`, `white=[255,255,255]` and `tone_gamma=1`; lighting and encoding can still change the result.
- **Raster and dots:** `scan_width` and `scan_pitch` give the horizontal raster its stripe width and spacing. `scan_phase` controls phase variation, `scan_shadow_lift` raises dark lines, and `scan_light_loss` dims bright ones. `dot_pitch` and `dot_contrast` control the staggered phosphor pattern.
- **Motion layers:** `jitter_x` and `jitter_y` shift the image before the display texture is composited. By contrast, the final `screen_x` and `screen_y` sync displacement moves the already-composited picture and its traces together.

Spatial lengths are scaled from a 576-pixel-high image. `display_hz` and `state_smoothing` control sampled display states; they do not set the delivered frame rate. Sync events, grain and title-light dips use separate controls, so do not increase all of them to fix one weak accent.

## Add and position the white lines

```sh
python scripts/apply_retro.py "plate.mp4" "plate.tracking.mp4" --preset violet --set white_lines=0.28 --set 'white_line_positions=[0.19,0.82]'
```

`white_lines` is a blend amount (0–0.55), not a pixel width. Set two increasing positions between 0.01 and 0.99, measured from top (0) to bottom (1). The defaults are `[0.143,0.844]`; change them to keep the lines away from lettering or captions. `white_line_width` and `white_line_drift` tune thickness and drift separately. Dial the amount back if the lines compete with the subject. Use shell quoting around a JSON list, or pass the entire `key=value` as one subprocess argument.

## Save a look you can reproduce

Copy the selected JSON in `scripts/presets/` to a new local file, adjust the settings you need, and pass its path to `--preset`. JSON presets are standalone, not inherited. Use repeatable `--set KEY=JSON` for small variations; `--scene-hz` and `--strength` override the corresponding preset and `--set` values. See `scripts/retro_tv/config.py` for the accepted fields, defaults and ranges.

For a repeatable render, record the preset contents, overrides, seed, source clip and start point, and tool versions. With the same frames, same settings and same 60 Hz start tick, effect decisions are deterministic. Do not assume MP4s generated with different dependency builds will be byte-identical. Review grain, lines and dimming in motion before committing them to a cut.
