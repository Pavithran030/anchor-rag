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
git clone <repo-url>
cd Anchor-Engine
uv sync --python 3.11
uv run ruff check anchor/ tests/
uv run mypy
uv run pytest
```

Please keep test coverage passing with zero lint warnings (`ruff check`) and include targeted tests for every new feature or bug fix.

## Releases

Set the next package version in `anchor/__init__.py`, update `CHANGELOG.md`, and commit the release changes. Push a new tag that matches the package version, such as `v0.1.3`.

```bash
git tag -a v0.1.3 -m "Release 0.1.3"
git push origin v0.1.3
```

The Release workflow runs the build and backend checks, publishes to PyPI, and creates a public GitHub Release with generated notes, the wheel, and the source distribution. The workflow summary links to the published release. Running the workflow manually uses TestPyPI.
