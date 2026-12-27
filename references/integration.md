# Media handoff and verification

## Install and test

Use Python 3.9 or later with the packages in `scripts/requirements.txt` (NumPy and Pillow). Install FFmpeg with `libx264` and an AAC encoder, and make `ffmpeg` and `ffprobe` available to the same process on `PATH`. The wrappers work from any working directory when called by absolute path.

```sh
python -m pip install -r scripts/requirements.txt
python scripts/check.py
python scripts/apply_retro.py --help
```

Use the same Python environment for installation, tests and render. A successful test run checks the bundled implementation; it does not validate your editor, source or delivery format.

## Render as an external step

1. Export the chosen clip or an SDR plate from your editor. For alpha-based compositions, flatten it against the intended background first. For HDR, tone-map it explicitly upstream rather than stripping metadata.
2. Pass the input and a new output path to the CLI. Create the output directory first; it must have room for temporary encode/mux files as well as the result.
3. Reimport the MP4 into the editor and place it at the original cut point. Leave the original muted/disabled rather than replacing it on disk. If the editor already owns the sound mix, render with `--audio none` and keep the original timeline audio. Check a recognizable cut or A/V cue after import.
4. Evaluate on the delivery timeline if its frame rate is not 60 fps. The editor's resampling can change how short sync or light events read.

For automation, pass arguments as an array to avoid shell quoting and injection problems. Use absolute input and output paths, and treat a nonzero exit as a failed render. Do not import a stale output on failure.

```python
from pathlib import Path
import subprocess
import sys

skill = Path("/path/to/retro-tv-signal")
source = Path("plate.mp4").resolve(strict=True)
target = Path("plate.violet.mp4").resolve()
subprocess.run(
    [sys.executable, str(skill / "scripts" / "apply_retro.py"),
     str(source), str(target), "--preset", "violet", "--audio", "none",
     "--set", "white_lines=0.28"],
    check=True,
)
```

This render-and-import workflow does not install an editor plug-in or provide a live effect. For projects that need an image sequence or their own encoder, see the [Python frame API](python-api.md).

## What the file conversion changes

- FFmpeg decodes the first video stream, applies its rotation, normalizes to square pixels and samples the result at 60 fps without optical flow. Output can differ from variable-rate source timestamps. H.264 encoding may pad an odd width or height by one pixel.
- Output is 8-bit SDR BT.709 H.264 (`yuv420p`) in MP4. The CLI rejects video tagged PQ or HLG; it cannot identify every mistagged HDR source or perform HDR tone mapping. Alpha, edit lists, timecode and ancillary streams are not preserved as a general round trip.
- With `--audio source`, only the first audio stream is mapped (if present), re-encoded to AAC, and trimmed if it extends beyond the generated video. Short or absent audio does not truncate video. The CLI does not copy an audio bitstream or preserve a multitrack edit.
- `--crf` controls H.264 quality (0–51, default 16). Lower values generally preserve fine texture better and make larger files; changing CRF does not change the effect settings.

## Verify before handoff

Probe the file that actually rendered:

```sh
ffprobe -v error -count_frames -show_entries 'format=duration:stream=codec_type,codec_name,width,height,pix_fmt,color_space,color_transfer,color_primaries,avg_frame_rate,nb_read_frames,duration' -of json "plate.violet.mp4"
```

Check the video has the expected dimensions, `h264`/`yuv420p`, `60/1`, the reported frame count and a plausible duration (video frames ÷ 60). Confirm audio is present only when expected. `avg_frame_rate` by itself does not prove constant cadence. For independent CFR verification, probe the per-frame timestamps: consecutive differences multiplied by the stream's `time_base` should equal 1/60 second.

```sh
ffprobe -v error -select_streams v:0 -show_frames -show_entries 'stream=time_base:frame=best_effort_timestamp' -of json "plate.violet.mp4"
```

Play a section at normal speed and confirm the selected accent, no unintended full-frame flashes, readable lettering, and A/V sync at an identifiable cue if audio is present. If full decode integrity matters, use `ffmpeg -v error -xerror -i "plate.violet.mp4" -map 0:v:0 -map '0:a:0?' -f null -`. These checks answer different questions: stream probing confirms the file, not that the creative effect looks right.
