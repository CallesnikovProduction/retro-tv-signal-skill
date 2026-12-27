"""Time-varying texture and screen sync, separate from the held source pose."""
import math
from fractions import Fraction
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops

from .timing import FPS


@lru_cache(maxsize=64)
def _event(seed, cycle):
    # Separate RNG domains: changing grain rate never changes the screen motion.
    rng = np.random.default_rng([seed, cycle, 0x53594E43])
    return (rng.uniform(.08, .34),
            rng.uniform(.60, 1.) * rng.choice((-1, 1)),
            rng.uniform(.70, 1.) * rng.choice((-1, 1)))


def screen_offset(n, cfg, scale=1.):
    """Final signal translation, in output pixels. Seekable; no accumulated state."""
    if not (cfg.screen_x or cfg.screen_y):
        return 0., 0.
    z = n * cfg.screen_hz / FPS
    cycle = math.floor(z)
    onset, ux, uy = _event(cfg.seed, cycle)
    # Roughly half or more of each cycle is held completely still. Each excursion
    # snaps in, holds for ~2 output ticks, then settles with optional rebound.
    span = min(.52, cfg.screen_hz * .12)
    p = (z - cycle - onset) / span
    if not 0. <= p < 1.:
        return 0., 0.
    if p < .28:
        gain = 1.
    elif p < .62:
        gain = 1. - (1. + cfg.screen_rebound) * ((p - .28) / .34)
    else:
        gain = -cfg.screen_rebound * (1. - (p - .62) / .38) ** 2
    factor = gain * scale * cfg.strength
    return factor * ux * cfg.screen_x, factor * uy * cfg.screen_y


class LiveGrain:
    """One cached monochrome noise plane. A held grain tick is not re-sampled."""
    def __init__(self, size, cfg):
        self.size, self.cfg = size, cfg
        self.rate = Fraction(str(cfg.grain_hz)) / FPS
        w, h = size
        # Roughly one grain cell per 576h pixel; below native resolution do not
        # synthesize details smaller than one output pixel. No repeated tiles.
        cell = max(1., h / 576)
        self.grid = (max(1, round(w / cell)), max(1, round(h / cell)))
        self.tick, self.mask = -1, None

    def at(self, n):
        tick = n * self.rate.numerator // self.rate.denominator
        if tick != self.tick:
            rng = np.random.default_rng([self.cfg.seed, tick, 0x47524E])
            raw = rng.standard_normal(self.grid[::-1], dtype=np.float32)
            np.clip(raw, -2.4, 2.4, out=raw)
            raw *= self.cfg.grain
            raw += 128
            mask = Image.fromarray(np.rint(raw).astype(np.uint8))
            if mask.size != self.size:
                mask = mask.resize(self.size, Image.Resampling.BILINEAR)
            self.mask = mask.convert("RGB")
            self.tick = tick
        return self.mask


class WhiteLines:
    """Two fine tracking traces, composited in signal space before screen sync."""
    def __init__(self, size, cfg):
        self.size, self.cfg = size, cfg
        self.y = np.arange(size[1], dtype=np.float32) + .5
        self.scale = size[1] / 576
        self.white = Image.new("RGB", size, (250, 250, 250))

    def apply(self, image, n):
        t = n / FPS
        phase = (self.cfg.seed % 113) * .071
        alpha = np.zeros_like(self.y)
        for i, (level, weight) in enumerate(zip(self.cfg.white_line_positions,(1.,.78))):
            wobble = self.cfg.white_line_drift * self.scale * math.sin(math.tau * (.57 + .14*i) * t + phase + i)
            center = self.size[1] * level + wobble
            radius = max(.46, self.cfg.white_line_width * self.scale * (.72 - .10*i))
            pulse = .73 + .27 * math.sin(math.tau * (.82 - .18*i) * t + phase + 1.7*i)
            contribution = np.exp(-.5 * ((self.y-center)/radius)**2)
            alpha = np.maximum(alpha, contribution * weight * pulse * self.cfg.white_lines)
        mask = Image.fromarray(np.rint(255*alpha).astype(np.uint8)[:,None])
        return Image.composite(self.white, image, mask.resize(self.size, Image.Resampling.NEAREST))


class BackgroundLight:
    """Local cool light that jerks in shadows without pulsing the title."""
    def __init__(self, size, cfg):
        w,h=size
        y,x=np.ogrid[-1:1:complex(h),-1:1:complex(w)]
        field=np.exp(-2.1*(x+.12)**2-3.8*(y+.07)**2)
        field*=.84+.10*np.cos(4.8*x+2.4*y)+.06*np.sin(4*y)
        self.field=Image.fromarray(np.rint(255*field).astype(np.uint8))
        self.ink=Image.new("RGB",size,(92,110,172))
        self.gate=[round(255*max(0,1-i/125)**1.75) for i in range(256)]
        self.gain=cfg.background_light

    def apply(self, signal, pulse):
        shadow=signal.convert("L").point(self.gate)
        bias=min(1,max(0,.49+.52*pulse))*self.gain
        field=self.field.point([round(i*bias) for i in range(256)])
        alpha=ImageChops.multiply(shadow,field)
        return Image.composite(self.ink,signal,alpha)
