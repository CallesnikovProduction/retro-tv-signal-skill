from dataclasses import replace
import unittest

import numpy as np
from PIL import Image
from retro_tv import Settings
from retro_tv.engine import Display, shifted
from retro_tv.screen import screen_offset

class WhiteLinesTests(unittest.TestCase):
    def setUp(self):
        self.frame = np.full((576, 100, 3), 24, dtype=np.uint8)
        self.frame[180:360, 25:80] = 210

    def draw(self, cfg, tick):
        display = Display(100, 576, cfg)
        return display.redraw(display.prepare(self.frame), tick)

    def test_lines_are_narrow_neutral_and_optional(self):
        cfg = Settings(white_lines=.35)
        a = self.draw(cfg, 0)
        b = self.draw(replace(cfg,white_lines=0),0)
        rows = np.flatnonzero(np.any(a != b, axis=(1,2)))
        self.assertGreater(len(rows), 2)
        self.assertLess(len(rows), 18)
        self.assertGreater(int((a[:,:,0].astype('int16')-b[:,:,0]).max()),30)
        np.testing.assert_array_equal(a[:,:,0],a[:,:,1])
        np.testing.assert_array_equal(b,self.frame)

    def test_lines_move_with_the_composited_screen(self):
        cfg = Settings(white_lines=.35,screen_x=3,screen_y=6,grain=4,grain_hz=30)
        tick = max(range(100),key=lambda n:abs(screen_offset(n,cfg)[1]))
        off = screen_offset(tick,cfg)
        self.assertGreater(abs(off[1]),1)
        base = self.draw(replace(cfg,screen_x=0,screen_y=0),tick)
        np.testing.assert_array_equal(self.draw(cfg,tick),np.asarray(shifted(Image.fromarray(base),*off)))

    def test_line_positions_are_validated_and_control_signal_rows(self):
        from retro_tv.config import settings
        for name in ("warm", "violet", "navy"):
            self.assertEqual(settings(name).white_lines,0)
        for values in ([.82,.13], [.2,.2], [0,.2], [.2,float("nan")], [.5]):
            with self.assertRaises(ValueError):
                Settings(white_line_positions=values)
        cfg=Settings(white_lines=.5,white_line_drift=0,white_line_positions=[.26,.66])
        out=self.draw(cfg,0)
        changed=np.flatnonzero(np.any(out!=self.frame,axis=(1,2)))
        self.assertTrue(np.any((changed>145)&(changed<155)))
        self.assertTrue(np.any((changed>375)&(changed<385)))
        self.assertFalse(np.any((changed>75)&(changed<90)))

    def test_trace_changes_reproducibly_and_full_bypass_stays_clean(self):
        cfg = Settings(white_lines=.4)
        self.assertFalse(np.array_equal(self.draw(cfg,0),self.draw(cfg,29)))
        np.testing.assert_array_equal(self.draw(cfg,29),self.draw(cfg,29))
        np.testing.assert_array_equal(self.draw(replace(cfg,strength=0),29),self.frame)

class LightingTests(unittest.TestCase):
    def test_background_light_is_local_and_spares_whites(self):
        c = Settings(background_light=.17)
        d = Display(400,216,c)
        plate=np.full((216,400,3),17,np.uint8); plate[88:130,145:260]=240
        p=d.prepare(plate)
        out=[d.redraw(p,n) for n in range(80)]
        x=[int(f[132,188,2]) for f in out]
        self.assertGreater(max(x)-min(x),4)
        self.assertGreater(max(x),max(int(f[4,4,2]) for f in out)+3)
        for f in out: np.testing.assert_array_equal(f[105,200],plate[105,200])

    def test_reduced_sync_has_no_reverse_overshoot(self):
        c=Settings(screen_x=1.,screen_y=2.8,screen_rebound=0)
        for cycle in range(5):
            ys=[screen_offset(n,c)[1] for n in range(120) if int(n*c.screen_hz/60)==cycle]
            nz=[v for v in ys if v]
            self.assertTrue(nz)
            self.assertTrue(all(v*nz[0]>0 for v in nz))


if __name__ == "__main__":
    unittest.main()
