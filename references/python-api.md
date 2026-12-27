# Python RGB24 frame API

Use this path when a host already owns decode, time sampling or encoding. Keep `scripts/presets/` alongside `scripts/retro_tv/` so named presets resolve. With the repository's `scripts/` directory on the Python import path:

```python
import numpy as np
from retro_tv import FPS, render_frames, settings

cfg = settings("navy", {"scene_hz": 60, "white_lines": 0.28})

def frames():
    for tick in range(FPS):
        plate = np.zeros((180, 320, 3), dtype=np.uint8)
        left = 30 + tick
        plate[65:115, left:left + 130] = (236, 242, 247)
        yield plate

for rgb in render_frames(frames(), cfg):
    # Send rgb to the host's encoder or image-sequence writer.
    assert rgb.shape == (180, 320, 3)
```

- Feed one `H × W × 3` NumPy array of `uint8` RGB per 60 Hz tick in presentation order. Keep the shape fixed; grayscale, BGR, alpha and float arrays are not accepted as alternate input contracts. Convert BGR explicitly before passing it. Prepare SDR color and handle timing in your host; this API has no timestamps or color metadata.
- The iterator produces one RGB array for each input tick and does not buffer the whole clip. Treat returned arrays as read-only unless copied. No audio, automatic frame-rate conversion or encode is performed by `render_frames`.
- `settings(name_or_path, overrides)` loads and validates a preset; `Settings()` gives neutral settings if you want to enable just one component. Expect settings errors rather than silently clamped invalid values.
- Each call to `render_frames` starts at tick 0, including the source hold and seeded effect clocks. Render a shot continuously when it needs seamless temporal state; do not restart the iterator arbitrarily mid-shot. For a host that explicitly maintains the hold clock, use `SampleClock(scene_hz).fresh(tick)` to decide when to call `Display(width, height, cfg).prepare(rgb)` on your display instance, then pass the held `Prepared` frame and absolute integer 60 Hz tick to that instance's `redraw(prepared, tick)`.
- `strength=0` bypasses the effect and the added source hold, which is useful for testing your host's input pipeline. For repeatable effect decisions, use the same frames, dimensions, settings, seed and tick origin. Pin dependency builds if comparing exact pixel results across machines.
