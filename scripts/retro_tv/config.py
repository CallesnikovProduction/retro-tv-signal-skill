"""Validated, neutral-by-default settings. Spatial lengths are pixels at 576h."""
from dataclasses import dataclass, fields
import json
import math
from pathlib import Path

PRESETS = Path(__file__).resolve().parent.parent / "presets"


@dataclass(frozen=True)
class Settings:
    scene_hz: float = 60
    strength: float = 1
    black: tuple = (0, 0, 0)
    white: tuple = (255, 255, 255)
    tone_gamma: float = 1
    chroma_dx: float = 0
    chroma_dy: float = 0
    beam_softness: float = 0
    bloom_radius: float = 0
    bloom_gain: float = 0
    bloom_threshold: float = 0.65
    bloom_color: tuple = (255, 255, 255)
    display_hz: float = 24
    state_smoothing: float = 0.5
    scan_phase: float = 0
    jitter_x: float = 0
    jitter_y: float = 0
    scan_pitch: float = 0
    scan_width: float = 1
    scan_shadow_lift: tuple = (0, 0, 0)
    scan_light_loss: float = 0
    dot_pitch: float = 0
    dot_contrast: float = 0
    grain: float = 0
    dip_depth: float = 0
    dip_threshold: float = 0.55
    dip_hz: float = 1
    dip_seconds: float = 0.09
    seed: int = 11
    # V2 options appended to preserve positional construction of V1 settings.
    grain_hz: float = 0
    screen_x: float = 0
    screen_y: float = 0
    screen_hz: float = 3.4
    white_lines: float = 0
    white_line_width: float = 1.3
    white_line_drift: float = 1.4
    screen_rebound: float = .22
    background_light: float = 0
    white_line_positions: tuple = (0.143, 0.844)
    dip_vertical: float = 0

    def __post_init__(self):
        bounds = {
            "display_hz":(1,60), "state_smoothing":(0,1), "scan_phase":(0,12),
            "scene_hz":(0.01,60), "strength":(0,1), "tone_gamma":(0.2,4),
            "chroma_dx":(-12,12), "chroma_dy":(-12,12), "beam_softness":(0,16), "bloom_radius":(0,64),
            "bloom_gain":(0,1), "bloom_threshold":(0,0.99), "jitter_x":(0,8),
            "jitter_y":(0,8), "scan_pitch":(0,96), "scan_width":(0.1,48),
            "scan_light_loss":(0,96), "dot_pitch":(0,64), "dot_contrast":(0,48),
            "grain":(0,32), "grain_hz":(0,60), "screen_x":(0,12),
            "screen_rebound":(0,0.4), "background_light":(0,0.20), "dip_vertical":(0,1),
            "white_lines":(0,0.55), "white_line_width":(0.25,5), "white_line_drift":(0,6),
            "screen_y":(0,12), "screen_hz":(.1,8), "dip_depth":(0,0.8), "dip_threshold":(0,0.99),
            "dip_hz":(0.05,10), "dip_seconds":(0.01,1),
        }
        for name,(lo,hi) in bounds.items():
            v=getattr(self,name)
            if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
                raise ValueError(f"{name} must be in [{lo}, {hi}]")
        for n in ("black","white","bloom_color","scan_shadow_lift"):
            v=getattr(self,n)
            if not isinstance(v,(tuple,list)) or len(v)!=3 or any(type(x) is not int or not 0<=x<=255 for x in v):
                raise ValueError(f"{n} must be three 8-bit integers")
            object.__setattr__(self,n,tuple(v))
        positions=self.white_line_positions
        if (not isinstance(positions,(tuple,list)) or len(positions)!=2
                or any(type(p) not in (int,float) or not math.isfinite(p)
                       or not .01<=p<=.99 for p in positions)
                or positions[0]>=positions[1]):
            raise ValueError("white_line_positions must be two increasing normalized values in [0.01, 0.99]")
        object.__setattr__(self,"white_line_positions",tuple(positions))
        if any(w<b for b,w in zip(self.black,self.white)):
            raise ValueError("white must not be darker than black")
        if type(self.seed) is not int or not 0<=self.seed<2**32:
            raise ValueError("seed must be uint32")


def settings(preset=None, overrides=None):
    d={}
    if preset is not None:
        path=Path(preset)
        if not path.exists() and len(path.parts)==1:
            path=PRESETS / (str(preset)+".json")
        d=json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(d,dict):
            raise ValueError("Preset must be a JSON object")
    d.update(overrides or {})
    unknown=d.keys()-{f.name for f in fields(Settings)}
    if unknown: raise ValueError(f"Unknown settings: {', '.join(sorted(unknown))}")
    return Settings(**d)
