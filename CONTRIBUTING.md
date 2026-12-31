# Contributing

You can run the test suite without a Canvas account. For a bug in a course page, reduce the page to a short example with invented text and add a test that reproduces the problem.

## Development setup

Install Python 3.11 or later and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/DTA-Projects/canvas-reader.git
cd canvas-reader
uv sync --locked --extra dev
```

If you already use a virtual environment, `python -m pip install -e ".[dev]"` installs the development dependencies there.

## Checks

```sh
uv run --locked --extra dev pytest
uv run --locked --extra dev ruff check src tests
uv run --locked --extra dev ruff format --check src tests
```

Run `uv run --locked --extra dev ruff format src tests` to apply formatting changes. Check that CI passes on Linux, Windows and macOS before merging.

## Pull requests

- Mock HTTP with `responses`. Keep tests offline and use fictional HTML fixtures. Leave out real login details, school names, IDs, course material and PDFs.
- Follow the existing division of work between `store` for disk access, `canvas` for requests, `convert` for text, `sync` for course orchestration, `publish` for explicit Git exports, and `cli` for commands.
- Prefer the standard library. Explain any new dependency or module in the pull request.

## Release checklist (maintainers)

1. Update the version in `pyproject.toml` and `src/canvas_reader/__init__.py`.
2. Record the changes in [CHANGELOG.md](CHANGELOG.md).
3. Tag the release `vX.Y.Z`. Check the tagged install with `uv tool install git+https://github.com/DTA-Projects/canvas-reader@vX.Y.Z` using the new tag.
