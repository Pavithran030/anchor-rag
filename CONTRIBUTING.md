# Contributing to Anchor (`anchor-rag`)

Thank you for contributing to `anchor-rag`!

## License & Developer Certificate of Origin

All contributions are licensed under the **Apache License, Version 2.0** (`LICENSE`).
By submitting a pull request or patch, you certify that you have the legal right to contribute the work under Apache-2.0 (equivalent to the Developer Certificate of Origin v1.1).

## Dependency & Compliance Rules

- Core runtime dependencies in `pyproject.toml` **must remain Apache-2.0 compatible** (MIT, BSD, Apache-2.0, PSFL, ISC, MPL-2.0 file-level). Do not add AGPL or GPL dependencies to core `[project.dependencies]`.
- Never use `pickle` anywhere in storage, caching, or serialization.
- Never commit `.env` files, real API keys, or sensitive fixtures.
- Preserve multi-tenant isolation, ACL-in-query enforcement, and SSRF checks on all new connectors or stores.

## Local Development Setup

```bash
git clone https://github.com/Pavithran030/anchor-rag.git
cd anchor-rag
uv sync --locked --python 3.11
uv run ruff check src tests examples
uv run mypy
uv run pytest
```

Please keep test coverage passing with zero lint warnings (`ruff check`) and include targeted tests for every new feature or bug fix.

The installable package lives under `src/anchor`. The SDK, CLI, HTTP server, MCP server, and bundled console use that package. Tests and calibration examples live beside the package source and are excluded from the wheel.

## Releases

The [PyPI project publishing settings](https://pypi.org/manage/project/anchor-rag/settings/publishing/) must contain a GitHub Actions Trusted Publisher for owner `Pavithran030`, repository `anchor-rag`, workflow `release.yml`, and environment `pypi`. If the old `Anchor-Engine` publisher remains, remove it after confirming the new entry is registered. The GitHub `pypi` environment must allow the release tag to deploy. Required reviewers pause publishing until they approve.

Set the next package version in `src/anchor/__init__.py`, update `CHANGELOG.md`, and commit and push the release changes. Create a tag that matches the package version on that commit. For example, for version `0.1.4`:

```bash
git tag -a v0.1.4 -m "Release 0.1.4"
git push origin v0.1.4
```

The Release workflow runs the build and backend checks, publishes to PyPI, and creates a public GitHub Release with generated notes, the wheel, and the source distribution. The workflow summary links to the published release. Running the workflow manually uses TestPyPI.

The rename from `Anchor-Engine` to `anchor-rag` appears in the [historical PyPI provenance](https://docs.pypi.org/using-pypi/package-security/provenance/#change-of-provenance). Earlier signatures retain the repository name recorded at upload. Future tagged builds use `anchor-rag`.

## Development records

- [Package audit and remediation](docs/development/PACKAGE_AUDIT.md)
- [Feedback and development plan](docs/development/ANCHOR_FEEDBACK_AND_PLAN.md)
