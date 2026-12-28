# Development

MusicTools is a Python project managed with `uv`. The package is in `src/musictools/` and
the tests in `tests/`, organized to mirror the package. See the repository's `AGENTS.md`
for the full coding-agent conventions.

## Set up

```bash
uv sync
uv run musictools --help
```

## Checks

Run the same checks used by the project before submitting a change:

```bash
uv run ruff check --fix && uv run ruff format
uv run mypy
uv run pytest
uv run pre-commit run --all-files
```

Pytest enforces an 80% coverage floor. Add or update tests for behavior changes. Update
the README when setup, commands, or user-visible behavior changes.

## Project map

- `src/musictools/drums/`: drum presets, patterns, groove, maps, and CLI.
- `src/musictools/melody/`: melody generation, style settings, and CLI.
- `src/musictools/bass/`: bass-line generation and CLI.
- `src/musictools/theory.py`, `feel.py`, and `midi.py`: shared musical concepts and MIDI
  writing.
- `tests/`: unit and command-line tests.
- `wiki/`: these GitHub Wiki pages, published after changes reach `main`.

The CLI is intentionally deterministic when given a seed. Keep that property in mind when
adding randomized choices, and cover seeded behavior in tests.
