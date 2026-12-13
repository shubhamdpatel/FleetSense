# 0001: Use uv to lock dependencies

- **Date:** 13 Dec 2026
- **Status:** Accepted
- **Requirement:** PRD Section 7 (dependencies locked with uv or pip-tools), NFR-01 (reproducibility)

## Context

Until v1.0.0, dependencies lived in a `requirements.txt` produced by `pip freeze`.
It mixed the packages the code imports with everything they pull in, did not
separate development tools from runtime packages, and could not prove that an
installed environment matched it. Phase 2 adds several heavy packages
(LightGBM, statsmodels, MLflow, FastAPI), so the install has to be exact and
repeatable on any machine.

## Decision

Use **uv**:

- `pyproject.toml` lists only the direct dependencies, with `requires-python = ">=3.11"`.
- Development tools (pytest, pytest-cov, ruff, uv itself) sit in a `dev` dependency group, so they stay out of the deployed app.
- `uv.lock` pins every package to an exact version and hash. It is committed and is the source of truth.
- `make install` runs `uv sync --locked`, which fails if the lock is out of date and makes `.venv` match it exactly, removing anything not in the lock.
- `requirements.txt` is still committed, but only as an export of the lock (`make lock`), because Streamlit Community Cloud and the dev container read it. CI fails if the two drift apart.
- Every tool runs inside the project's `.venv`; nothing is installed globally.

## Alternatives considered

- **pip-tools (`pip-compile`)**: also meets the standard, but needs two files per environment and is noticeably slower to resolve.
- **Keep `pip freeze`**: rejected; it cannot check that an environment matches the file, and it does not separate runtime from development packages.

## Consequences

- One lock resolves for every Python version from 3.11 up. Where a package dropped 3.11 (numpy 2.5), the lock holds two pins: numpy 2.4.6 for 3.11 and 2.5.5 for 3.12+.
- Adding a package is `uv add <name>` (or editing `pyproject.toml`), then `make lock`, then committing both `uv.lock` and `requirements.txt`.
- CI installs Python 3.11 to prove the declared minimum version works.
