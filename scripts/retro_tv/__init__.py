"""Retro-TV effect: independent content sampling and display reconstruction."""
from .config import Settings, settings
from .engine import Display, render_frames
from .timing import FPS, SampleClock

__all__ = ["Settings", "settings", "Display", "render_frames", "SampleClock", "FPS"]
