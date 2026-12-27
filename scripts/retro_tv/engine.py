"""A 60 Hz software display fed by a separately clocked sample-and-hold."""
import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageFilter

from .config import Settings
from .timing import SampleClock, FPS
from .screen import BackgroundLight, LiveGrain, WhiteLines, screen_offset


def lookup(fun):
    return [int(np.clip(round(fun(i)),0,255)) for i in range(256)]


def move_axis(img, delta, axis):
    """Linear subpixel translation with replicated borders, not circular bleed."""
    if not delta:
        return img
    def integer(k):
        if k==0: return img
        w,h=img.size
        lim=(w,h)[axis]
        k=max(-lim,min(lim,k))
        out=ImageChops.offset(img,k if axis==0 else 0,k if axis==1 else 0)
        a,b=(0,k) if k>0 else (lim+k,lim)
        edge=0 if k>0 else lim-1
        box=(edge,0,edge+1,h) if axis==0 else (0,edge,w,edge+1)
        target=(a,0,b,h) if axis==0 else (0,a,w,b)
        out.paste(img.crop(box).resize((target[2]-target[0],target[3]-target[1])),target)
        return out
    lo=math.floor(delta); f=delta-lo
    left=integer(lo)
    return Image.blend(left,integer(lo+1),f) if f>1e-8 else left


def shifted(im,x,y):
    return move_axis(move_axis(im,x,0),y,1)


def lut_rgb(im, tables):
    return im.point(sum(tables, []))


def dip_envelope(t,c):
    """Seeded independent pulse per cycle; no reference timestamps."""
    z=t*c.dip_hz; cycle=math.floor(z)
    h=((cycle*1664525+c.seed*1013904223)&0xffffffff)
    h=((h^(h>>16))*2246822519)&0xffffffff
    rnd=(h&65535)/65535
    # Keep pulses inside their own cycle so unrelated cuts do not matter.
    half=min(.42,c.dip_seconds*c.dip_hz*.5)
    center=half+(1-2*half)*(.18+.64*rnd)
    distance=abs(z-cycle-center)/half
    return (0.5+0.5*math.cos(math.pi*distance))*(.72+.28*((h>>16)/65535)) if distance<1 else 0.


@lru_cache(maxsize=256)
def dip_mask_lut(q,threshold):
    lo=threshold*255
    return lookup(lambda i:q/1024*255*255/max(i,1)*max(0,(i-lo)/(255-lo))**1.4)


@lru_cache(maxsize=512)
def state(seed,k):
    # Correlated, bounded jitter, with deterministic random access (no global RNG).
    weights=[.72**j for j in range(13)]
    ix=(k-12)%(2**32)
    # Start the same 13-anchor window even at n=0.
    def sample(j):
        rng=np.random.default_rng([seed,(ix+j)%(2**32)])
        return float(rng.standard_normal())
    v=sum(a*sample(12-j) for j,a in enumerate(weights))/math.sqrt(sum(a*a for a in weights))
    return max(-1.35,min(1.35,v/1.645))


def state_at(t,c,fun):
    z=t*c.display_hz; k=math.floor(z); f=z-k
    if not c.state_smoothing: return fun(k)
    # 0=held state; 1=smooth interpolation across the whole display interval.
    f=max(0,(f-1+c.state_smoothing)/c.state_smoothing)
    f=f*f*(3-2*f)
    return fun(k)*(1-f)+fun(k+1)*f


@dataclass
class Prepared:
    clean: Image.Image
    signal: Image.Image


class Display:
    def __init__(self,width,height,cfg=Settings()):
        self.cfg=cfg; self.size=(width,height); self.s=height/576
        c=cfg
        self.tone = [lookup(lambda i,k=k:c.black[k]+(c.white[k]-c.black[k])*(i/255)**c.tone_gamma) for k in range(3)]
        self.scanmask=None; self.dotmask=None; self.scan_lut=None; self.dot_lut=None
        if c.scan_pitch and (any(c.scan_shadow_lift) or c.scan_light_loss):
            y=(np.arange(height)+.5)/self.s
            dist=abs((y+c.scan_pitch/2)%c.scan_pitch-c.scan_pitch/2)
            # FWHM specified in reference pixels; bound minimum to avoid aliasing.
            sig=max(.44/self.s,c.scan_width/2.355)
            arr=np.rint(255*np.exp(-.5*(dist/sig)**2)).astype('uint8')
            self.scanmask=Image.fromarray(arr[:,None])
            self.scan_lut=[lookup(lambda i,k=k:i+c.scan_shadow_lift[k]*(1-i/255)**1.9-c.scan_light_loss*(i/255)**1.5) for k in range(3)]
        self.dip_profile=np.tanh((np.arange(height)+.5-height*.45)/(height*.085)) if c.dip_vertical else None
        self.background_light = BackgroundLight(self.size, c) if c.background_light else None
        self.white_lines = WhiteLines(self.size, c) if c.white_lines else None
        self.live_grain = LiveGrain(self.size, c) if c.grain and c.grain_hz else None
        if (c.dot_pitch and c.dot_contrast) or (c.grain and not c.grain_hz):
            y,x=np.ogrid[:height,:width]; lum=np.zeros((height,width),dtype=np.float32)
            if c.dot_pitch and c.dot_contrast:
                # Staggered phosphor rows, antialiased and locked to display space.
                p=max(1.6,c.dot_pitch*self.s)
                u=(x+.5)/p; v=(y+.5)/p
                wave=(.5+.5*np.cos(2*np.pi*(u+.25*(1-np.cos(np.pi*v))))) * (.5+.5*np.cos(2*np.pi*v))
                lum+=(wave-.25)*c.dot_contrast
            if c.grain and not c.grain_hz:
                rng=np.random.default_rng(c.seed)
                lum+=np.clip(rng.standard_normal((height,width),dtype=np.float32),-2,2)*c.grain
            # Signed raster texture, amplitude in 8-bit code values. Apply it
            # away from absolute black/white and without wraparound.
            self.dotmask=Image.fromarray(np.uint8(np.clip(np.rint(128+lum),0,255))).convert("RGB")
        if c.bloom_gain and c.bloom_radius:
            low=c.bloom_threshold*255
            self.highlight=lookup(lambda i:255*max(0,(i-low)/(255-low)))
            self.glow_lut=[lookup(lambda i,k=k:i*c.bloom_gain*c.bloom_color[k]/255) for k in range(3)]

    def prepare(self,rgb):
        im=Image.fromarray(rgb); c=self.cfg; s=self.s
        if im.mode!="RGB" or im.size!=self.size:
            raise ValueError("Expected matching RGB24 frame")
        if c.strength==0: return Prepared(im,im)
        signal=lut_rgb(im,self.tone)
        if c.beam_softness:
            signal=signal.filter(ImageFilter.GaussianBlur(c.beam_softness*s))
        if c.chroma_dx or c.chroma_dy:
            r,g,b=signal.split()
            x=c.chroma_dx*s/2; y=c.chroma_dy*s/2
            signal=Image.merge("RGB",(shifted(r,-x,-y),shifted(g,x,y),shifted(b,-x,-y)))
        if c.bloom_gain and c.bloom_radius:
            glow=signal.convert("L").point(self.highlight)
            # Quarter-resolution light diffusion, independent of source detail.
            small=(max(1,round(self.size[0]/4)),max(1,round(self.size[1]/4)))
            glow=glow.resize(small,Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(c.bloom_radius*s/4))
            glow=glow.resize(self.size,Image.Resampling.BILINEAR)
            glow=Image.merge("RGB",tuple(glow.point(t) for t in self.glow_lut))
            signal=ImageChops.screen(signal,glow)
        return Prepared(im,signal)

    def redraw(self,frame,n):
        c=self.cfg;t=n/FPS;s=self.s
        if c.strength==0: return np.asarray(frame.clean)
        signal=frame.signal
        if c.jitter_x or c.jitter_y:
            x=c.jitter_x*s*state_at(t,c,lambda k:state(c.seed,k))
            y=c.jitter_y*s*state_at(t,c,lambda k:state(c.seed+11,k))
            signal=shifted(signal,x,y)
        if c.dip_depth:
            q=round(1024*c.dip_depth*state_at(t,c,lambda k:dip_envelope(k/c.display_hz,c)))
            if q:
                mask=signal.convert("L").point(dip_mask_lut(q,c.dip_threshold))
                if self.dip_profile is not None:
                    direction = -1 if math.floor(t*c.dip_hz)%2 else 1
                    weights = 1-.37*c.dip_vertical*(1-direction*self.dip_profile)
                    window = Image.fromarray(np.rint(255*weights).astype(np.uint8)[:,None])
                    mask=ImageChops.multiply(mask,window.resize(self.size,Image.Resampling.NEAREST))
                signal=Image.composite(Image.new("RGB",self.size),signal,mask)
        if self.scanmask is not None:
            offset=c.scan_phase*s*state_at(t,c,lambda k:state(c.seed+17,k)) if c.scan_phase else 0
            mask=move_axis(self.scanmask,offset,1).resize(self.size,Image.Resampling.NEAREST)
            signal=Image.composite(lut_rgb(signal,self.scan_lut),signal,mask)
        if self.dotmask is not None:
            signal=ImageChops.add(signal,self.dotmask,offset=-128)
        if self.background_light is not None:
            pulse = state_at(t,c,lambda k:state(c.seed+41,k))
            signal = self.background_light.apply(signal,pulse)
        if self.white_lines is not None:
            signal = self.white_lines.apply(signal,n)
        if self.live_grain is not None:
            signal=ImageChops.add(signal,self.live_grain.at(n),offset=-128)
        if c.strength!=1:
            signal=Image.blend(frame.clean,signal,c.strength)
        # After compositing: even at partial strength nothing remains stuck to
        # the old pixel coordinates (including the clean plate and dark raster).
        if c.screen_x or c.screen_y:
            signal=shifted(signal,*screen_offset(n,c,s))
        return np.asarray(signal)


def render_frames(frames, cfg=Settings()):
    """RGB24 in time order at 60 Hz → RGB24 at 60 Hz. No whole-clip buffer."""
    clock=SampleClock(cfg.scene_hz); display=None; prepared=None
    for n,rgb in enumerate(frames):
        if not isinstance(rgb,np.ndarray) or rgb.dtype!=np.uint8 or rgb.ndim!=3 or rgb.shape[2]!=3:
            raise ValueError("Expected an H×W×3 uint8 RGB array")
        h,w=rgb.shape[:2]
        if display is None:
            display=Display(w,h,cfg)
        elif (w,h)!=display.size:
            raise ValueError("Frame size changed inside clip")
        if cfg.strength == 0:
            yield rgb  # Full bypass, including the source-hold clock.
            continue
        if clock.fresh(n): prepared=display.prepare(rgb)
        yield display.redraw(prepared,n)
