# Contributing to Sovittu

Thanks for your interest in Sovittu. Bug reports, feature requests and pull requests are all welcome.

Before you start on a large change, please [open an issue](https://github.com/synheart-ai/sovittu/issues/new/choose) so we can agree on the approach first. Small fixes (typos, docs, an obvious bug) can go straight to a pull request.

## Never share real workspace data

Sovittu reads private conversations, so contributions have one hard rule: **no real data anywhere**. That means no messages, names, channel names, user IDs, tokens or report output from a real workspace, in code, tests, fixtures, issues, pull requests or screenshots. Use fictional examples (the tests use a made-up company). If you find a bug that leaks names or text, report it privately as described in [SECURITY.md](SECURITY.md).

## Local dev loop

You need [uv](https://docs.astral.sh/uv/) for Python, and Node with [pnpm](https://pnpm.io/) if you change the report pages in `web/`.

```bash
# 1. Clone the repo
git clone https://github.com/synheart-ai/sovittu
cd sovittu

# 2. Run the CLI from source
uv run sovittu --help

# 3. Test and lint (the same checks CI runs)
uv run pytest -q
uvx ruff@0.17.7 check src tests bench
uvx ruff@0.17.7 format --check src tests bench
```

The report pages live in `web/` and are packaged as one file, `src/sovittu/web/story.html`:

```bash
cd web
pnpm install --frozen-lockfile
pnpm typecheck && pnpm test
pnpm build:sovittu   # then commit src/sovittu/web/story.html; CI fails if it is stale
```

[The code](docs/code.md) explains where each part lives and the layering that `tests/test_layers.py` enforces. [How it works](docs/how-it-works.md) walks through the pipeline.

## Pull requests

CI runs the tests on Python 3.10 and 3.15, ruff, the web typecheck, tests and build, and a package build with an install smoke test. All must be green.

- New behaviour needs a test under `tests/` (or `web/src/**/__tests__/`).
- Keep the privacy guarantees in [SECURITY.md](SECURITY.md): nothing leaves the machine except to the hosts listed there, names are pseudonymized before any text reaches a model, and no output scores or counts individual people. A change that touches any of these needs a test that shows it holds.
- Every number in a report is computed by plain code from the grouped results, never written by the model.
- Update `CHANGELOG.md` under **Unreleased** for user-facing changes, in [Keep a Changelog](https://keepachangelog.com/) style.
- One topic per pull request. Write commit messages in the imperative (`fix(fetch): …`, `docs: …`).

By contributing, you agree that your contribution is licensed under the [Apache License 2.0](LICENSE), the same as the project.

## Reporting issues

Please open issues at [github.com/synheart-ai/sovittu/issues](https://github.com/synheart-ai/sovittu/issues). For bugs, include:

- `sovittu --version`, your Python version and OS
- the command you ran, and which sources (Slack export, or `sovittu fetch` from Slack, GitHub, Linear or Notion)
- whether you used Claude or a local model
- the error or traceback, with any workspace content removed

For suspected security or privacy issues, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.
