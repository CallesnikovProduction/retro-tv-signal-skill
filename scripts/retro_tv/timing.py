"""Two independent clocks: source presentation vs. display redraw."""
from fractions import Fraction

FPS = 60


class SampleClock:
    """Decide whether to sample the latest 60 Hz input frame at tick n.

    Holds do not blend frames. Fractional rates use an integer rational clock,
    not rounded float accumulation. Initial tick is always a fresh sample.
    """
    def __init__(self, rate=FPS):
        rate = Fraction(str(rate))
        if not 0 < rate <= FPS:
            raise ValueError("scene_hz must be in (0, 60]")
        self.num = rate.numerator
        self.den = rate.denominator * FPS

    def fresh(self, n):
        if n < 0:
            raise ValueError("negative tick")
        return n == 0 or (n * self.num // self.den != (n - 1) * self.num // self.den)
