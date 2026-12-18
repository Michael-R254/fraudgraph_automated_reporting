# Files, accounts and keys needed

Tick an item only after it has been shown to work.
Never put a password or key in this file or in chat. Keys go in `.env` only.

## Needed now

- [x] **`.env` with two database passwords** (required). Both logins tested in stage 1
- [x] **Motor data** (required). Made by `uv run python simulator/make_data.py`, so nothing to supply

The Kaggle healthcare files are no longer needed by the current version. Only the `healthcare-study` tag uses them.

## Needed later

- [ ] **LLM provider, monthly limit and API key** (required for generated wording, stage 6)
  - Why: words the reports. Reports still work without it, with a "summary unavailable" note.
  - Where from: the provider you choose.
  - Save to: `.env`, as `LLM_API_KEY`.
- [ ] **n8n owner login** (required, stage 7)
  - Why: n8n runs on your computer and asks you to create a login on first use.
  - Where from: you choose it.
  - Save to: your password manager.
- [ ] **5 to 8 people for the reader test** (required for RQ3, stage 8)
  - Why: to compare tailored reports with a generic summary.
  - Where from: people you know.
  - Save to: nothing to save. Do not record names in the repository.
- [ ] **Dissertation report code or templates** (optional, stage 6)
  - Why: could save time, if it is yours to publish.
  - Where from: your own files.
  - Save to: agree a place before copying anything in.
