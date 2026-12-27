import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


def run(*args,ok=True,cwd=None):
    return subprocess.run(args,check=ok,capture_output=True,text=True,cwd=cwd)


CLI=Path(__file__).resolve().parents[1]/'apply_retro.py'


def probe(path):
    return json.loads(run("ffprobe","-v","error","-show_streams","-of","json",str(path)).stdout)["streams"]


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg tools unavailable")
class CLITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(); cls.d=Path(cls.tmp.name)
        cls.src=cls.d/"input.mp4"
        # Silence (not music); intentionally end audio before video.
        run("ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=94x62:r=25:d=0.8",
            "-f","lavfi","-t","0.3","-i","anullsrc=r=44100:cl=mono","-c:v","libx264",
            "-threads","1","-pix_fmt","yuv420p","-c:a","aac",str(cls.src))

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def cli(self,*args,ok=True):
        return run(sys.executable,str(CLI),*args,ok=ok,cwd=self.d)

    def test_muted_60fps_48_frames_uniform_pts(self):
        path=self.d/"muted.mp4"
        self.cli(str(self.src),str(path),"--preset","warm","--audio","none")
        streams=probe(path); self.assertEqual(len(streams),1); v=streams[0]
        self.assertEqual((v["width"],v["height"]),(94,62))
        self.assertEqual(v["avg_frame_rate"],"60/1"); self.assertEqual(v["r_frame_rate"],"60/1")
        self.assertEqual(int(v["nb_frames"]),48)
        pts=json.loads(run("ffprobe","-v","error","-select_streams","v:0","-show_frames",
            "-show_entries","frame=best_effort_timestamp","-of","json",str(path)).stdout)["frames"]
        times=[t["best_effort_timestamp"] for t in pts]
        self.assertEqual(len(set(b-a for a,b in zip(times,times[1:]))),1)

    def test_default_source_audio_not_truncate_and_protect_existing(self):
        path=self.d/"original-audio.mp4"
        self.cli(str(self.src),str(path),"--preset","navy")
        streams=probe(path); self.assertEqual([v["codec_type"] for v in streams],["video","audio"])
        self.assertEqual(int(streams[0]["nb_frames"]),48)
        before=path.read_bytes()
        self.assertNotEqual(self.cli(str(self.src),str(path),ok=False).returncode,0)
        self.assertEqual(before,path.read_bytes())

    def test_nonlocal_or_missing_input_is_rejected(self):
        dest=self.d/"not-created.mp4"
        result=self.cli("https://invalid.example/video.mp4",str(dest),ok=False)
        self.assertEqual(result.returncode,2)
        self.assertIn("existing local file",result.stderr)
        self.assertFalse(dest.exists())

    def test_bad_preset_and_inplace_fail_without_output(self):
        dest=self.d/"invalid.mp4"
        self.assertNotEqual(self.cli(str(self.src),str(dest),"--set","typo=1",ok=False).returncode,0)
        self.assertFalse(dest.exists())
        self.assertNotEqual(self.cli(str(self.src),str(self.src),"--overwrite",ok=False).returncode,0)


if __name__=="__main__": unittest.main()
