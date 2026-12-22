# Files, accounts and keys needed

Tick an item only after it has been shown to work.
Never put a password or key in this file or in chat. Keys go in `.env` only.

## Needed now

- [x] **`.env` with two database passwords** (required). Both logins tested in stage 1
- [x] **Motor data** (required). Made by `uv run python simulator/make_data.py`, so nothing to supply

- [x] **Ollama with the model `granite4.2:8b`** (optional, for summaries). No account, key or payment
  - Why: words the summaries. Reports still work without it, with a "summary unavailable" note.
  - Where from: [ollama.com](https://ollama.com/download), then `ollama pull granite4.2:8b`. It needs about 10 GB in all.
  - Keep it private: set `OLLAMA_HOST` to `127.0.0.1`, so other devices cannot reach it.

The Kaggle healthcare files are no longer needed by the current version. Only the `healthcare-study` tag uses them.

## Needed later

- [x] **n8n owner login** (required, stage 7). Created and tested after a restart
  - Why: n8n runs on your computer and asks you to create a login on first use.
  - Where from: you choose it.
  - Save to: your password manager.
- [x] **`REVIEW_API_KEY` in `.env`** (required, stage 7). Lets n8n save decisions. Made by the owner and pasted into n8n's "FraudAI review key" credential
- [ ] **5 to 8 people for the reader test** (required for RQ3, stage 8)
  - Why: to compare tailored reports with a generic summary.
  - Where from: people you know.
  - Save to: nothing to save. Do not record names in the repository.
- [ ] **Dissertation report code or templates** (optional, stage 6)
  - Why: could save time, if it is yours to publish.
  - Where from: your own files.
  - Save to: agree a place before copying anything in.
