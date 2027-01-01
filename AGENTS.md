# Agent guide

Instructions for coding agents (Claude Code, Copilot, Codex and others) working in this
repository. Humans are welcome to read it too.

## Commands

```bash
uv sync                               # install the project and dev tools into .venv
uv run ruff check --fix && uv run ruff format
uv run mypy                           # strict
uv run pytest -n auto                 # in parallel; 80% coverage floor
uv run pre-commit run --all-files     # lint, types, file checks, secrets in staged changes; no tests
```

Use `uv add <pkg>` / `uv add --dev <pkg>` to change dependencies; never edit `uv.lock` by
hand or use pip. Run ruff, mypy and pytest before calling a change done, and say so if any
of them fail.

## Conventions

- Code lives in `src/musictools/`, tests in `tests/`, mirroring module names.
- Add or update tests with every behaviour change. Keep coverage at or above 80%.
- Type everything; mypy runs in strict mode. Prefer fixing a type error to `# type: ignore`.
- Don't silence a ruff rule inline without a short reason; add per-file ignores in
  `pyproject.toml` only when a whole file needs it.
- Update the matching page in `wiki/` when commands or user-visible behaviour change.
  Update README.md when setup or the quick start changes.

## Git and GitHub

- `main` is protected. Work on a branch and open a pull request; it is squash-merged.
- Claude reviews each pull request, and merging needs its approval and every thread
  resolved. When you fix a finding, reply on its thread with what changed and in which
  commit, then resolve it. When you decline one, or it needs the owner's decision, reply
  with why and leave it open.
- Commit as the GitHub noreply address already set in the local git config. Don't commit
  under a personal email address.
- Never commit secrets. `.env` is ignored; document new variables in `.env.example`.
  gitleaks runs on commit and in CI.
- Don't merge pull requests or change repository settings unless asked.
