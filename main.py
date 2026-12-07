"""Astral Age Sprint — entrypoint (make.fun program/v1, standard library only).

The video was made beforehand by generate_video.py (its source is in this
repository). This program hands in the sheet of 8 stills, keyframes.jpg,
which was made from video.mp4 with the exact ffmpeg commands in the rules.
"""
import os
import shutil

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, "keyframes.jpg")
if not os.path.isfile(src):
    raise SystemExit("keyframes.jpg is missing from the repository")
out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
shutil.copyfile(src, out)
print(out)
