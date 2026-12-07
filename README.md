# Astral Age Sprint: One Minute of Star Magic

[![Astral Age Sprint](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/dian566/astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/dian566/astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical pilot for an 80s New Age space magic fantasy series —
built entirely by its own program. Nebula skies, chrome geometry, glowing
sigils, and a hooded traveller who opens the video and returns to close it.
Every pixel and every note is generated in code: no borrowed footage, art,
music, logos, characters, or real people.

## The video

`video.mp4` — 1080×1920, H.264 + AAC, 60 seconds, 24 fps.

Eight shots of 7.5 seconds, one story beat each:

1. **Arrival** — the traveller, back to camera, before a ringed chrome planet
2. **The Pyramid** — a crystal bridge toward a floating chrome pyramid
3. **The Face** — close-up: the hood, glowing eyes, orbiting rune sigils
4. **Golden Hour** — small on a floating rock under three chrome rings
5. **The Spell** — staff raised, a mandala sigil bursting open
6. **Crystal Forest** — tall glowing crystals under a green aurora
7. **Levitation** — adrift among chrome spheres and a great pink moon
8. **Finale** — the traveller faces us, sigil crown, series title

## How it was made

`generate_video.py` renders the video frame by frame with Pillow + NumPy
(fractal-noise nebulae, procedural chrome spheres and rings, rotating sigils,
one consistent hooded-traveller silhouette drawn in code) and synthesises an
original synth-pad soundtrack (Am–F–C–G pads with detuned shimmer and a
pentatonic sparkle arpeggio) with NumPy, then muxes everything with ffmpeg.

```bash
python3 generate_video.py   # writes video.mp4 (and audio.wav), prints its path
```

Requirements: Python 3 with Pillow + NumPy, and ffmpeg on `PATH`.

## The entry

- `video.mp4` — the video itself (root of this repo).
- `keyframes.jpg` — the sheet of 8 stills, made from `video.mp4` with the
  exact ffmpeg/ffprobe commands from the bounty rules (1004×886, 4×2).
- `main.py` — the make.fun program (standard library only): copies
  `keyframes.jpg` to `/output/entry.png` and prints that path.
- `generate_video.py` — the program that made the video.

## Bounty

[Astral Age Sprint: One Minute of Star Magic](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) — pot $2, free entry.
