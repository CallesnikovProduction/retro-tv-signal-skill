from dataclasses import replace
from fractions import Fraction
import math
import unittest
import numpy as np
from PIL import Image

from retro_tv import settings, Settings, Display, render_frames, SampleClock
from retro_tv.engine import shifted


def indexed(n=12,w=16,h=8):
    return (np.full((h,w,3),i,dtype=np.uint8) for i in range(n))


class EngineTests(unittest.TestCase):
    def test_cadence_24_without_crossfades(self):
        out=list(render_frames(indexed(),Settings(scene_hz=24)))
        self.assertEqual([int(a[0,0,0]) for a in out],[0,0,0,3,3,5,5,5,8,8,10,10])
        self.assertEqual(len({tuple(np.unique(a)) for a in out}),5)

    def test_zero_strength_is_true_bypass_even_on_held_preset(self):
        out=list(render_frames(indexed(15),settings("warm",{"strength":0})))
        self.assertEqual([int(a[0,0,0]) for a in out],list(range(15)))

    def test_cadence_count_and_no_fp_drift(self):
        clock=SampleClock(Fraction(24000,1001))
        self.assertEqual(sum(clock.fresh(k) for k in range(60060)),24000)

    def test_limits(self):
        for kw in ({"scene_hz":61},{"scene_hz":float("nan")},{"strength":-1},
                   {"seed":True},{"scan_light_loss":900},{"bloom_color":[1,2,999]},
                   {"white":[0,0,0],"black":[8,8,8]}):
            with self.subTest(kw=kw),self.assertRaises(ValueError): Settings(**kw)
        with self.assertRaises(ValueError): settings(overrides={"typo":1})

    def test_shape_change_and_dtype_rejected_even_on_hold(self):
        for invalid in (np.zeros((8,8,3)),np.zeros((9,8,3),dtype=np.uint8),np.zeros((8,8),dtype=np.uint8)):
            with self.subTest(shape=invalid.shape),self.assertRaises(ValueError):
                list(render_frames([np.zeros((8,8,3),dtype=np.uint8),invalid],Settings(scene_hz=1)))

    def test_no_wrapped_border_on_fractional_shifts(self):
        img=np.zeros((12,9),np.uint8);img[0]=255
        out=np.asarray(shifted(Image.fromarray(img),0,-2.3))
        self.assertTrue((out[-3:]==0).all())
        img[:]=173
        self.assertTrue((np.asarray(shifted(Image.fromarray(img),1.25,-2.5))==173).all())

    def test_beam_softens_edge_without_broad_wash(self):
        image=np.zeros((576,32,3),np.uint8);image[200:300]=255
        result=next(render_frames([image],Settings(beam_softness=1)))
        self.assertTrue(0<int(result[199,10,0])<128)
        self.assertEqual(int(result[190,10,0]),0)
        self.assertEqual(int(result[220,10,0]),255)

    def test_chroma_direction_is_vertical_red_above_green(self):
        rgb=np.zeros((576,32,3),np.uint8);rgb[200:300]=255
        cfg=Settings(chroma_dy=2)
        out=next(render_frames([rgb],cfg))
        self.assertGreater(int(out[199,10,0]),int(out[199,10,1]))
        self.assertGreater(int(out[300,10,1]),int(out[300,10,0]))
        self.assertTrue(np.array_equal(out[:,1],out[:,-2]))

    def test_navy_dips_do_not_modulate_dark_pixels_when_extra_texture_is_off(self):
        rgb=np.full((96,96,3),5,np.uint8);rgb[24:60,24:60]=255
        cfg=settings("navy",{"grain":0,"white_lines":0})
        out=list(render_frames((rgb for _ in range(120)),cfg))
        dark=[np.mean(f[3:15,3:15]) for f in out]
        light=[np.mean(f[34:48,34:48]) for f in out]
        self.assertEqual(max(dark),min(dark))
        self.assertGreater(max(light)-min(light),32)

    def test_dark_saturated_colors_do_not_pulse(self):
        rgb=np.full((20,20,3),(0,0,230),np.uint8)
        cfg=Settings(dip_depth=.5,dip_hz=4,dip_threshold=.55)
        for f in render_frames((rgb for _ in range(90)),cfg):
            self.assertTrue(np.array_equal(rgb,f))

    def test_frames_held_but_display_changes_deterministically(self):
        arr=np.zeros((128,200,3),np.uint8); arr[32:100,60:140]=255
        cfg=settings("warm",{"scene_hz":1})
        a=list(render_frames([arr]*20,cfg)); b=list(render_frames([arr]*20,cfg))
        self.assertTrue(all(np.array_equal(x,y) for x,y in zip(a,b)))
        self.assertGreater(len({x.tobytes() for x in a}),5)

    def test_violet_raster_spacing_scaled_by_image_height(self):
        for h in (288,576,864):
            arr=np.zeros((h,32,3),np.uint8); cfg=settings("violet",{"background_light":0,"grain":0,"white_lines":0})
            row=next(render_frames([arr],cfg))[:,16,1].astype(float)
            f=np.argmax(abs(np.fft.rfft(row-row.mean()))[1:])+1
            self.assertAlmostEqual((h/f)/(h/576),12.4,delta=.3)
            self.assertGreater(np.ptp(row),8)

    def test_navy_has_no_phosphor_or_scanlines_when_extra_texture_is_off(self):
        arr=np.zeros((320,320,3),np.uint8)
        f=next(render_frames([arr],settings("navy",{"grain":0,"white_lines":0})))
        self.assertTrue(np.all(f==f[0,0]))

    def test_neutral_settings_bit_exact(self):
        arr=np.random.default_rng(22).integers(0,256,(73,111,3),dtype=np.uint8)
        self.assertTrue(np.array_equal(arr,next(render_frames([arr],Settings()))))


if __name__=="__main__": unittest.main()
