# The code

```
src/sovittu/
  cli/        the `sovittu` command: app (parser, audit, run), fetch, share, leaks, options, text, picker
  inputs/     reading an export: the zip, channel choice, conversations (units), reactions, due dates,
              links to pull requests and issues, OCR
  fetch/      Slack, GitHub, Linear and Notion into one export-shaped zip; the zip writer, incremental fetch,
              linking people across tools, and the message pieces every fetcher shares
  privacy/    pseudonyms, and the leak check that runs before anything is sent
  pipeline/   the model client and each audit step: prepare, extract, group, classify, evidence, topics, shipped
  analysis/   what the audit found with your review choices (results), and the year's story (insights)
  outputs/    the report pages (explorer and story), share.json, and the agent export
  review.py   the local review page
  files.py    reading JSON that may be missing, and owner-only writes
  web/        the built story bundle (from web/ at the repository root)
```

Lowest first: `files` (owner-only writes, JSON) and `inputs` import nothing from the rest of Sovittu; then `fetch`, `privacy`, `pipeline`, `analysis`, `outputs`, `review` and `cli`, each importing only from layers below it (`tests/test_layers.py` checks). Imports are absolute (`from sovittu.pipeline import model`).

`bench/` (outside the package) measures how well a model finds decisions, commitments and open questions, on a made-up workspace with an answer key: see [bench/README.md](../bench/README.md).

Checks, the same as CI:

```bash
uv run pytest -q
uvx ruff@0.17.7 check src tests bench && uvx ruff@0.17.7 format --check src tests bench   # the version CI pins
cd web && pnpm typecheck && pnpm test && pnpm build:sovittu   # then commit src/sovittu/web/story.html
```
