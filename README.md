# MusicTools

Command-line tools for making hip hop beats: drum pattern and melody generators that write
MIDI files you can drag into Ableton Live or any other DAW.

In early development. The plans are tracked in the issues: the percussion pattern generator
in [#7](https://github.com/JustinGOrefice/MusicTools/issues/7) and the melody generator in
[#13](https://github.com/JustinGOrefice/MusicTools/issues/13).

## Quick start

```bash
uv sync                       # create .venv with the project and its dev tools
uv run musictools --help
```

## Development

```bash
uv run pre-commit install     # once per clone: hooks run on commit and push
uv run pre-commit run --all-files

uv run ruff check --fix && uv run ruff format
uv run mypy
uv run pytest                 # fails below 80% coverage
```

Every check runs again in CI. `main` is protected: changes go through a pull request, the
checks must pass, and pull requests are squash-merged. Dependabot opens weekly pull
requests. Minor and patch updates merge themselves once CI passes; majors wait for review,
and so do updates to actions.

Claude reviews each pull request ([claude-review.yml](.github/workflows/claude-review.yml)).
It comments inline on each problem it finds, or approves the pull request if it finds
none. Merging needs that approval and every review thread resolved. Each push starts a
new review, and the approval has to come after the last push. GitHub keeps an earlier
approval when a push leaves the pull request's diff as it was, such as merging `main`
into the branch, so the ruleset asks for the last push to be approved as well. Claude
skips drafts, Dependabot's pull requests and any pull request that changes the workflow
file, because the action runs only the copy on `main`.

## Layout

```
src/musictools/     the package
tests/              pytest tests
scripts/            maintenance scripts
.github/            CI workflows, Dependabot, issue and PR templates, rulesets
```

## License

[MIT](LICENSE)
