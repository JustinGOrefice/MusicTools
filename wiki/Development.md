# Development

MusicTools is a Python project managed with `uv`. The package is in `src/musictools/` and
the tests in `tests/`, organized to mirror the package. See the repository's
[AGENTS.md](https://github.com/JustinGOrefice/MusicTools/blob/main/AGENTS.md) for the full
coding-agent conventions.

```bash
uv run pre-commit install     # once per clone: hooks run on commit and push
uv run pre-commit run --all-files   # every hook but the tests

uv run ruff check --fix && uv run ruff format
uv run mypy
uv run pytest -n auto         # in parallel; fails below 80% coverage
```

`-n auto` splits the tests between a worker for each processor, up to 8, as CI and the push
hook do. Leave it out to run a few tests, which start sooner without workers.

CI runs lint, types, the tests and the secret scan again, with CodeQL, a dependency audit
and a review of changed dependencies.

`main` is protected: changes go through a pull request, the
checks must pass, and pull requests are squash-merged. Dependabot opens weekly pull
requests, and each one waits for the owner, since Claude's review skips them. A minor or
patch update merges itself once the owner has approved it, CI passes and its branch is up
to date with `main`. When several are approved together, press "Update branch" on the next
one after each merge; that keeps its approval. The owner reviews and merges majors by hand,
and every update to actions.

CI runs the tests on Windows as well as on Linux, and a pull request needs both to pass
before it can merge. The tools behind the checks are pinned:
actions to commits, and uv and pip-audit to the versions in `uv.lock`. Those two have
dependency groups of their own, `ci` and `audit`, which `uv sync` leaves out, and Dependabot
raises them with the other Python packages. gitleaks is raised by hand, in
`.pre-commit-config.yaml` and `ci.yml` together.

Update the matching page in `wiki/` when commands, options, presets, or user-visible
behaviour changes. Update README.md when setup or the quick start changes; keep detailed
command reference material in the wiki.

Claude reviews each pull request
([claude-review.yml](https://github.com/JustinGOrefice/MusicTools/blob/main/.github/workflows/claude-review.yml)).
It comments inline on each problem it finds, or approves the pull request if it finds
none. Merging needs that approval and every review thread resolved. Each push starts a
new review, and the approval has to come after the last push. GitHub keeps an earlier
approval when a push leaves the pull request's diff as it was, such as merging `main`
into the branch, so the ruleset asks for the last push to be approved as well. Claude
skips drafts, Dependabot's pull requests and any pull request that changes the workflow
file, because the action runs only the copy on `main`.


## Wiki publishing

Wiki pages live in `wiki/` and are published after changes reach `main`. The publishing
workflow supports manual runs from `main` only. Direct edits on the hosted Wiki are
overwritten by the next publish.

## Layout

```
src/musictools/     the package
tests/              pytest tests
scripts/            maintenance scripts
.github/            CI workflows, Dependabot, issue and PR templates, rulesets
```
