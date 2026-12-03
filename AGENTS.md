# PythonDottedLakesideSeasonsTerminal Repository Instructions

## Scope

PythonDottedLakesideSeasonsTerminal is a single Python 3 file, `lakeside.py`, that draws the dotted lakeside in a terminal. It uses the standard library only (`termios` and `tty` when they exist) and has no build step. Do not add third-party packages, a `requirements.txt`, a package layout, a curses dependency or analytics unless the project owner explicitly asks.

## Behavior contracts

- `season_params(t)` is the season timeline: a 24 s loop (`CYCLE`) with the same weights and season names as the three.js page's `seasonParams`. `N` jumps through `SEASON_MARKS` (4, 10.5, 18.5, 21, 28), the same marks as the page. Keep the two versions in step.
- The scene maths follows the page's shader (hash, value noise, fbm, Bézier curves, the same layers and colours). Everything that does not move is computed once per terminal size in `build()`; `render()` only does the moving parts each frame. Do not move static work back into the frame loop.
- One terminal cell is one dot, in 24-bit colour. The glyph comes from the brightest channel of the shown colour: `●` from 0.30, `•` from 0.10, `·` below.
- `--at T` prints exactly one plain-text frame (no escape codes) at `T` seconds, sized to the terminal (`COLUMNS` and `LINES` win), at least 20 × 8, and exits 0. It never touches terminal modes.
- Live mode uses the alternate screen, hides the cursor and sets cbreak mode. Quitting with `Q`, `Esc` or `Ctrl-C` always restores the terminal (the `finally` block).
- Keys: `Space` pause, `N` next season, `R` restart, `Q`/`Esc` quit. Arrow-key escape sequences are ignored. Without `termios` (Windows) the animation runs without keys.
- A terminal smaller than 20 × 8 shows a "Make the terminal at least 20x8." message instead of a frame. A resize rebuilds the static layers, and the rebuild time does not count as scene time.
- Change the look only when the project owner asks, one part at a time.

## Verification

Compile the file, then render one snapshot at a fixed size:

```sh
python3 -m py_compile lakeside.py
COLUMNS=80 LINES=24 python3 lakeside.py --at 9    # exit 0: 24 lines of 80 dots, bottom line starts " lakeside · autumn  leaves 42%  snow 0%  swing +1°"
```

`py_compile` writes `__pycache__/`, which Git ignores. If `season_params` or `SEASON_MARKS` changes, compare it with the three.js page's `seasonParams` at the same times and make the same change there.

Colour, keys and the terminal restore only show up in a real terminal, so ask the owner to run `python3 lakeside.py` in a truecolor terminal and confirm it. Do not use screen recordings or screenshots unless the project owner explicitly authorizes that exact action in the current request.

## Repository safety

- Use `SUDARSHANCHAUDHARI <sunny.sudarshan@gmail.com>` for Git operations.
- Stage files explicitly; do not use `git add .`.
- Never commit `.env*`, credentials, private keys, host-local state, or generated caches.
- This repository is **public**: the project owner approved public visibility on 2026-12-04. Everything committed here is world-readable, so never add anything that should not be.
- Do not add GitHub Actions workflows.
