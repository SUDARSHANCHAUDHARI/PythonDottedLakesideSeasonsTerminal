# PythonDottedLakesideSeasonsTerminal

**Web version:** https://lakeside-three.sudarshantechlabs.com

![License: MIT](https://img.shields.io/badge/license-MIT-green) ![Python 3](https://img.shields.io/badge/python-3-blue) ![Terminal](https://img.shields.io/badge/platform-terminal-lightgrey)

> A lakeside drawn in truecolor dots that loops through summer, autumn, winter and spring, right in your terminal.

PythonDottedLakesideSeasonsTerminal is the terminal version of the dotted lakeside. A big tree stands on the left with a branch arching across to the right, hanging strands sway under it, and a rope swing moves over a teal lake that sparkles in the sun. Every terminal cell is one dot. It is a single Python file with no dependencies, for anyone who wants a calm, living picture in a terminal window.

## Screenshots

![PythonDottedLakesideSeasonsTerminal screenshot 1](screenshots/screenshot-1.jpg)
![PythonDottedLakesideSeasonsTerminal screenshot 2](screenshots/screenshot-2.jpg)
![PythonDottedLakesideSeasonsTerminal screenshot 3](screenshots/screenshot-3.jpg)
![PythonDottedLakesideSeasonsTerminal screenshot 4](screenshots/screenshot-4.jpg)

## Overview

`lakeside.py` paints the same scene as the three.js page with the same maths (hash, value noise, fbm, Bézier curves and layers), one dot per terminal cell, in 24-bit colour. The same 24-second season timeline drives it: green summer, orange autumn with falling leaves, bare winter with snowfall and a snowy bank, and a spring melt where the leaves grow back. Everything that does not move is worked out once per terminal size; each frame only mixes the season colours and adds the ripples, sparkles, the swing, the strands and the falling leaves and snow.

## Features

- A 24-second season loop (`CYCLE = 24.0`) through summer, autumn, winter and spring, with the same timeline as the three.js twin.
- Falling leaves in autumn, snowfall and a snowy bank in winter, and a spring melt where the leaves grow back.
- One dot per terminal cell in 24-bit colour, with the glyph picked from `●`, `•` and `·` by the brightest channel of the cell's colour (thresholds 0.30 and 0.10).
- A lake with ripples and sparkles, a swing on strands that moves, and a treeline drawn from Bézier curves.
- Everything static is computed once per terminal size; each frame only mixes the season colours and adds what moves.
- Follows the terminal size and rebuilds the static layers on resize, down to a 20 × 8 minimum.
- `N` jumps straight to the next season, so you do not have to wait out the loop.
- A snapshot mode (`--at`) that prints one plain-text frame and exits, with the size settable through `COLUMNS` and `LINES`.

## Usage

```sh
git clone https://github.com/SUDARSHANCHAUDHARI/PythonDottedLakesideSeasonsTerminal.git
cd PythonDottedLakesideSeasonsTerminal
python3 lakeside.py
```

The picture fills the terminal and follows it when you resize the window. Quit with `Q`, `Esc` or `Ctrl-C`; the terminal is restored on the way out.

## Keys

- `Space` pause and resume
- `N` jump to the next season
- `R` restart the loop
- `Q` or `Esc` quit

## Options

- `--at T` prints one plain-text frame (no colour codes) at `T` seconds and exits. Handy for a quick look or a test:

  ```sh
  python3 lakeside.py --at 9
  ```

- The frame size follows the terminal. Set `COLUMNS` and `LINES` to pick a size, for example `COLUMNS=80 LINES=24 python3 lakeside.py --at 9`. The smallest size is 20 × 8.

## Requirements

- Python 3, standard library only. Nothing to install.
- A terminal with truecolor (24-bit) support, such as iTerm2, Kitty, WezTerm or Windows Terminal.
- The keys need a POSIX terminal (macOS or Linux). Elsewhere the animation runs without key controls.

## How It Works

- **Timeline.** `season_params(t)` turns the clock into smoothstep weights for leaf cover, autumn colour, snow, falling leaves, snowfall and sunbeams. It matches the three.js page's `seasonParams`, and `N` jumps through the same marks: 4, 10.5, 18.5, 21 and 28 s.
- **Static layers.** For each terminal size, `build()` works out once which layer every cell belongs to (sky, treeline, lake or bank), the noise and shadow values behind them, the trunk, branch, limbs and twigs, the leaf cover and the strand positions. Terminal cells are about twice as tall as they are wide, and the scene is measured with that in mind, so it keeps its shape.
- **Each frame.** `render()` mixes in the season colours and adds the lake ripples, sparkles, sunbeams, the swinging rope swing, the swaying strands and the falling leaves and snow. Bright dots are drawn as `●`, dimmer ones as `•` and the darkest as `·`. A status line sits at the bottom and the clock at the top right.

## Tech Stack

- **Language**: Python 3, standard library only — no `pip install`, no `requirements.txt`
- **Rendering**: 24-bit ANSI escape codes, one dot per terminal cell from the `●` / `•` / `·` ramp
- **Input**: `termios` and `tty` for cbreak-mode keys, both optional — without them (Windows) the animation runs without keys
- **Maths**: hash, value noise, fbm and Bézier curves ported from the three.js twin's shader
- **Build**: none

## License

MIT © 2026 Sudarshan Kishor Chaudhari (SudarshanTechLabs) — see [LICENSE](LICENSE).

---

## About

I'm Sudarshan Kishor Chaudhari, a Senior Quality Engineer, Test Automation specialist, and AI systems builder based in Bangkok, Thailand.

I have 13+ years of experience in software quality engineering, working across SaaS, fintech, gaming, web, mobile, cloud, and digital signage platforms. My background combines hands-on test automation with QA leadership, test strategy, CI/CD, release quality, production investigation, and cross-platform validation.

Alongside my professional QA career, I run [SudarshanTechLabs](https://sudarshantechlabs.com/), my independent engineering and product lab where I design, build, test, and ship software across Android, web, AI, cybersecurity, developer tooling, and cross-platform applications.

### What I work on

- ⚙️ **Quality Engineering & Test Automation** — Playwright, Selenium, Cypress, Appium, API testing, automation frameworks, end-to-end testing, CI/CD, release gates, GitHub Actions, risk-based testing, and production validation
- 🤖 **AI Systems & Automation** — AI agents, multi-agent orchestration, MCP servers, AI-assisted QA, prompt tooling, developer workflows, automation systems, and Claude Code plugins
- 📱 **Mobile & Cross-Platform Applications** — Android applications built with Kotlin and Jetpack Compose, Google Play releases, automated build and publishing pipelines, and cross-platform development spanning iOS, web, Windows, and macOS
- 🌐 **Web Applications & Platforms** — Full-stack applications using Next.js, TypeScript, Firebase, Cloudflare, REST APIs, and modern web infrastructure
- 🛠️ **Developer Tooling & CLI Engineering** — Rust, Python, TypeScript, CLI utilities, multi-repository tooling, build automation, release tooling, and engineering productivity systems
- 🛡️ **Cybersecurity & Observability** — Threat detection, log analysis, security auditing, vulnerability assessment, monitoring, and security-focused developer tools
- 📺 **Digital Signage & Device Platforms** — Content validation, playback testing, device compatibility, production investigation, monitoring, and QA across diverse hardware and operating-system environments

My work sits at the intersection of quality engineering, automation, AI, and software development. I approach products with a QA mindset from the beginning: understanding failure modes, designing for testability, automating repetitive work, and building release confidence into the engineering process.

Through SudarshanTechLabs, I also build products and tools from idea to production, covering architecture, development, testing, CI/CD, release automation, monitoring, and ongoing maintenance.

🌐 [sudarshantechlabs.com](https://sudarshantechlabs.com/) · 💼 [LinkedIn](https://linkedin.com/in/sudarshan-chaudhari) · 🐙 [GitHub](https://github.com/SUDARSHANCHAUDHARI) · ✉️ [sunny.sudarshan@gmail.com](mailto:sunny.sudarshan@gmail.com)
