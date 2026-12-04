# Instructions for AI coding agents

Two AI agents (Claude and ChatGPT/Codex) work on this repository at the same
time for one owner. Before changing anything, read
[docs/colaboracao/PROTOCOLO.md](docs/colaboracao/PROTOCOLO.md) (Portuguese). Areas
are in [docs/colaboracao/DIVISAO-DE-TRABALHO.md](docs/colaboracao/DIVISAO-DE-TRABALHO.md);
tasks are GitHub issues labelled `claude` or `chatgpt`.

## Start of every session (do this first)

1. Run `tools/collab/resumo.sh`: what entered `master`, which branches and pull
   requests are open (yours and the other agent's), open issues, the latest
   diary entries and the messages left for you.
2. Merge `origin/master` into your branch before changing anything.
3. Read the "Recado para o outro agente" of the latest entries in
   `docs/colaboracao/DIARIO.md` and of any open pull request in your area.
4. Pick or create a GitHub issue for your task, label it with your agent name
   (`claude` or `chatgpt`) and say in a comment that you are on it.

## Ground rules

- Never commit to `master`. Work on `claude/<topic>`, `chatgpt/<topic>` or `codex/<topic>`.
- Stay in your area (see the division-of-work table). Changes outside it must be
  small and listed in your session report.
- Shared files (`data/locale/*.ini`, `sources.cmake`, `tests/CMakeLists.txt`,
  `.github/workflows/ci.yml`): only add lines; never reorder or reformat.
- Every session ends with a report in `docs/colaboracao/relatorios/` (template in
  `docs/colaboracao/modelos/`) and an entry at the top of `docs/colaboracao/DIARIO.md`
  with a "Recado para o outro agente" line. CI fails a pull request that changes
  code or data without a new diary entry.
- Open a pull request to `master` as soon as the work is pushed (template in
  `.github/pull_request_template.md`), reference the issue with `Closes #N`, and
  never merge it yourself: the owner merges.
- Reports say what was verified and how, and what was not verified.

## Build and test (Linux)

```bash
bash scripts/setup_linux_deps.sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j4
cd build && ctest -j4
```

If FetchContent cannot download GoogleTest, install the `googletest` package and
add `-DFETCHCONTENT_SOURCE_DIR_GOOGLETEST=/usr/src/googletest`.

Full automated 3D match on a virtual display (about 90 s):

```bash
cd build && ../tests/run_menu_smoke.sh ./gameplayfootball ../data/menu_smoke_full_match.config 420 \
  "[menu-smoke] Full-match verification succeeded, quitting test run"
```

`GF_CAPTURE_DIRECTORY=<dir>` saves rendered frames as PNG. Smoke runs rewrite the
config file they are given: restore `data/menu_smoke_*.config` with `git checkout`
before committing.

## The Godot game (`godot/`)

The game is being rebuilt in Godot 4.7.2 (GDScript), with art made and prepared
in Blender; see [godot/README.md](godot/README.md). The C++ game keeps working
until the Godot one catches up.

```bash
godot --headless --path godot --import
godot --headless --path godot -s res://tests/run_tests.gd
GF_AUTOPLAY=1 GF_CAPTURE_DIR=/tmp/prints GF_QUIT_AFTER=60 godot --path godot
```

- Art sources go in `art/`; Godot-ready files in `godot/art/`, produced by the
  scripts in `tools/blender/` (never edit exported `.glb` files by hand).
- Files received from outside (models, textures) are opened in Blender inside
  a sandbox first (`tools/animconvert/run_sandboxed.sh` shows how).
- GDScript: typed variables (`var x: float`), tabs, one class per file
  (`class_name`), comments in Portuguese for the owner.

## Conventions

- C++17, `.clang-format` at the root; format only the lines you touch.
- Rules without graphics dependencies go in a header-only module with unit
  tests (example: `src/onthepitch/penaltyshootout.hpp` and
  `tests/onthepitch/penalty_shootout_test.cpp`).
- On-screen text uses `TR("key")` / `TRF("key", {...})`; every key must exist in
  all five locales (en, pt, es, fr, de). `LocalizationTest` enforces this.
- Commit messages: `Area: what changed`, in English.
- Detailed known defects and feature gaps: [docs/gap-list.md](docs/gap-list.md).
