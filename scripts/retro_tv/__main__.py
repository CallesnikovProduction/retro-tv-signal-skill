import argparse
import json
from pathlib import Path
import subprocess
import sys
from . import render_frames, settings
from .video import decode, export


def main():
    p=argparse.ArgumentParser(description="A restrained, reusable 60 fps software CRT. SDR video in, MP4 out.")
    p.add_argument("input",type=Path); p.add_argument("output",type=Path)
    p.add_argument("--preset",default="violet",help="warm, violet, navy, or JSON path (default: violet)")
    p.add_argument("--scene-hz",type=float,help="Scene sample rate in (0,60]; no interpolation")
    p.add_argument("--strength",type=float,help="Look mix 0–1; zero is full bypass (no hold)")
    p.add_argument("--set",action="append",default=[],metavar="KEY=JSON",help="Override any preset value")
    p.add_argument("--audio",choices=["source","none"],default="source",help="Only the first audio stream of the input, or mute")
    p.add_argument("--crf",type=int,default=16,help="H.264 quality (0–51)")
    p.add_argument("--overwrite",action="store_true")
    a=p.parse_args()
    try:
        if not a.input.is_file(): raise FileNotFoundError("Input must be an existing local file")
        if a.input.resolve()==a.output.resolve(): raise ValueError("Input and output must differ")
        overrides={}
        for kv in a.set:
            k,sep,v=kv.partition("=")
            if not sep: raise ValueError("--set expects key=JSON_value")
            overrides[k]=json.loads(v)
        if a.scene_hz is not None: overrides["scene_hz"]=a.scene_hz
        if a.strength is not None: overrides["strength"]=a.strength
        cfg=settings(a.preset,overrides)
        n=export(render_frames(decode(a.input),cfg),a.output,a.input if a.audio=="source" else None,a.crf,a.overwrite)
        print(f"{n} frames | CFR 60 | {n/60:.3f} s | {a.output}")
        return 0
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"retro_tv: {e}",file=sys.stderr); return 2


if __name__=="__main__":
    raise SystemExit(main())
