# astral-age-sprint-entry

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/Diamondpeter/astral-age-sprint-entry/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/Diamondpeter/astral-age-sprint-entry/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

Astral Age Sprint — a 60-second vertical pilot for an 80s New Age space-magic fantasy series, generated end to end by its own program. A hooded traveller crosses a violet nebula sky, chrome geometry and glowing sigils, and returns beneath a golden dawn, holding a star. Every frame is painted procedurally, the synth-pad soundtrack is synthesised from scratch, and the program assembles `video.mp4` and hands in the 8-still sheet as `entry.png`.

## Run it

```sh
python3 main.py
```

`main.py` copies `keyframes.jpg` to `/output/entry.png` and prints the path. To regenerate the video and the sheet from scratch, run `python3 render_video.py` (needs Python 3 with Pillow and NumPy, plus ffmpeg/ffprobe on PATH), which paints the 8 scenes, composes the soundtrack, assembles `video.mp4`, and rebuilds `keyframes.jpg` with the kit's exact commands.

---

<sub>Entered on [make.fun](https://make.fun/?ref=h68hpwev&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
