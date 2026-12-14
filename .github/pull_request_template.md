<!--
  Thanks for contributing to Sovittu. Please read CONTRIBUTING.md first.
  Never paste real messages, names, tokens or report output from your workspace here.
-->

## What changes

<!-- What this PR does and why. Link the issue it fixes, if any (Fixes #123). -->

## Checks

- [ ] `uv run pytest -q` passes
- [ ] `uvx ruff@0.17.7 check src tests bench` and `uvx ruff@0.17.7 format --check src tests bench` are clean
- [ ] If `web/` changed: `pnpm typecheck && pnpm test`, and `pnpm build:sovittu` was run and `src/sovittu/web/story.html` committed
- [ ] New behaviour has a test, and tests use only fictional data
- [ ] `CHANGELOG.md` updated under **Unreleased** for user-facing changes
- [ ] Privacy: nothing new leaves the machine, and no output scores or counts individual people (see [SECURITY.md](../SECURITY.md))
