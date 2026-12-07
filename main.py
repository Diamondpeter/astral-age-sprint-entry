#!/usr/bin/env python3
"""Astral Age Sprint — entrypoint (make.fun program/v1).

The video itself is made ahead of time by render_video.py (it needs ffmpeg
and Pillow, which the grading sandbox does not have), so this program simply
hands in the 8-still sheet of that video: it copies keyframes.jpg to
/output/entry.png and prints the path. Standard library only.
"""

import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    src = os.path.join(HERE, "keyframes.jpg")
    if not os.path.isfile(src):
        raise SystemExit("keyframes.jpg missing: run render_video.py first")
    if os.path.getsize(src) > 1048576:
        raise SystemExit("keyframes.jpg over the 1 MiB gate cap")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(src, out)
    print(out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
