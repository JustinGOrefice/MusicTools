# Contributing

Bug reports, feature requests, documentation fixes, and code contributions are welcome.
Use the repository's issue templates when opening an issue, and search existing issues
first to avoid duplicates.

## Propose a change

1. Create a branch from the current `main` branch.
2. Make a focused change and add or update tests for behavior changes.
3. Run the checks listed in [Development](Development).
4. Open a pull request describing the user-visible change and how it was checked.

The `main` branch is protected. Changes are reviewed and squash-merged through pull
requests; do not push commits directly to `main`.

## Documentation

Keep command examples runnable and consistent with `musictools --help` and the wiki's
reference pages.
For GitHub Wiki pages, edit the Markdown source in the repository's `wiki/` folder; the
publish workflow updates the Wiki after a change lands on `main`. The README is the short
project overview and quick start; detailed user and developer documentation belongs here.
