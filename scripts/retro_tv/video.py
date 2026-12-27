"""Bounded-memory FFmpeg video I/O. Audio, if requested, comes only from input."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager

import numpy as np

from .timing import FPS


def command(name):
    binary = shutil.which(name)
    if not binary:
        raise RuntimeError(f"Cannot find {name}. Add FFmpeg and ffprobe to PATH.")
    return binary


def video_info(path):
    out = subprocess.check_output([command("ffprobe"), "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,color_transfer", "-of", "json", str(path)])
    streams = json.loads(out)["streams"]
    if not streams:
        raise ValueError("No video stream")
    if streams[0].get("color_transfer") in ("smpte2084", "arib-std-b67"):
        raise ValueError("HDR input: tone-map to SDR explicitly before styling.")
    return streams[0]


def read_ppm(stream):
    # PPM provides actual post-rotation dimensions; no stream metadata guess.
    magic = stream.readline()
    if not magic:
        return None
    if magic.strip() != b'P6':
        raise ValueError("Unexpected FFmpeg image stream")
    width, height = map(int, stream.readline().split())
    if stream.readline().strip() != b'255':
        raise ValueError("Expected 8-bit RGB")
    size = width * height * 3
    pixels = stream.read(size)
    if len(pixels) != size:
        raise EOFError("Incomplete decoded frame")
    return np.frombuffer(pixels, dtype=np.uint8).reshape(height, width, 3)


def decode(path):
    video_info(path)
    # -autorotate is on by default. Preserve the apparent width of anamorphic
    # pixels before converting to the square pixel geometry used by the engine.
    vf = "scale=w='max(1,round(iw*if(gt(sar,0),sar,1)))':h=ih,setsar=1,fps=fps=60:start_time=0:round=near"
    args = [command("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(path),
            "-map", "0:v:0", "-vf", vf, "-an", "-sn", "-dn", "-c:v", "ppm",
            "-threads", "1", "-f", "image2pipe", "-"]
    with subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
        try:
            while (frame := read_ppm(proc.stdout)) is not None:
                yield frame
            if proc.wait():
                raise RuntimeError("FFmpeg failed to decode input.")
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                proc.kill()


@contextmanager
def encoder(path, shape, crf=17):
    h,w = shape[:2]
    args = [command("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{w}x{h}",
        "-framerate", str(FPS), "-i", "-", "-an", "-vf",
        "pad=ceil(iw/2)*2:ceil(ih/2)*2,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-preset", "fast", "-threads", "2", "-crf", str(crf),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
        "-color_trc", "bt709", "-movflags", "+faststart", str(path)]
    proc = subprocess.Popen(args, stdin=subprocess.PIPE)
    try:
        yield proc.stdin
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg failed to encode output.")
    finally:
        if proc.poll() is None:
            proc.kill()
        try:
            proc.stdin.close()
        except BrokenPipeError:
            pass
        proc.wait()


def export(frames, target, audio_source=None, crf=17, overwrite=False):
    """Encode an RGB iterable, checking frame sizes. Return the written count."""
    target = Path(target).resolve()
    if target.suffix.lower() != ".mp4":
        raise ValueError("Output must be an MP4 file")
    if target.exists() and not overwrite:
        raise FileExistsError(f"{target.name} already exists; use --overwrite")
    if not 0 <= crf <= 51:
        raise ValueError("CRF out of range")
    if audio_source and Path(audio_source).resolve() == target:
        raise ValueError("Input and output must be different")
    n = 0
    with tempfile.TemporaryDirectory(dir=target.parent) as td:
        video = Path(td) / "video.mp4"
        it = iter(frames)
        try:
            first = next(it, None)
            if first is None:
                raise ValueError("No decodable frames")
            shape = first.shape
            if first.dtype != np.uint8 or len(shape) != 3 or shape[2] != 3:
                raise ValueError("Expected RGB24 frames")
            from itertools import chain
            with encoder(video, shape, crf) as pipe:
                for f in chain([first], it):
                    if f.shape != shape or f.dtype != np.uint8:
                        raise ValueError("Frame shape or dtype changed")
                    pipe.write(np.ascontiguousarray(f).data)
                    n += 1
        finally:
            if hasattr(it, "close"):
                it.close()
        result = video
        if audio_source is not None:
            result = Path(td) / "mux.mp4"
            # Never let a short/missing audio stream truncate video.
            subprocess.run([command("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(video), "-i", str(audio_source), "-map", "0:v:0", "-map", "1:a:0?",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{n/FPS:.10f}",
                "-map_metadata", "-1", "-movflags", "+faststart", str(result)], check=True)
        if target.exists() and not overwrite:
            raise FileExistsError(f"{target.name} already exists")
        os.replace(result, target)
    return n
