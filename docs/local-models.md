# Local models (agy)

agy has an MCP server called **`local-models`** (source: private repo `dmic7995/local-models`, built as the Docker image `local-models:latest` on Daniel's Mac). It runs three Hugging Face models on the Mac's CPU, reading the weights from `/Volumes/DANIEL'S HD/huggingface-models`:

| Tool | Model | Use it for |
|---|---|---|
| `ocr(path, pages, task)` | GLM-OCR | Scanned PDF pages or images → Markdown text (`task="text"`), LaTeX (`"formula"`) or tables (`"table"`). Max 20 pages per call. |
| `semantic_rank(query, passages, top_k)` | Qwen3-Embedding-0.6B | Rank passages by meaning; dedupe near-identical items; pick relevant chunks before summarizing. |
| `embed_file(input_path, output_path)` | Qwen3-Embedding-0.6B | Embed a .jsonl/.txt file to a .npy matrix for a search index. |
| `sentiment(texts)` | FinBERT | Positive / negative / neutral tone of finance sentences. |
| `status()` | - | Check the models are found before a long job. |

Paths are ordinary Mac paths (`/Users/danielmichael/...`, `/Volumes/DANIEL'S HD/...`). The external drive is read-only to the tools; write outputs inside this repo or elsewhere under the home folder.

## Rules

- Prefer these tools over sending bulk OCR, dedupe or tagging work to a cloud model: they cost no tokens.
- They run on the CPU and are slow: OCR is roughly 10–60 s per page. Call `status()` first, test 2–3 pages, then batch.
- OCR output is a draft. Proofread it against the scan before quoting, citing or publishing it; mark anything unverified.
- FinBERT reads tone only. Never present it as a rating, recommendation or buy/sell signal.
- If a tool reports the model folder missing, DANIEL'S HD is not plugged in, or Docker Desktop is not running. Stop and report it; do not download models.
- Never commit model weights, .npy files over 50 MB, or OCR of copyrighted books to a public repo.
- This repo's own sourcing, citation and house-style rules still govern anything built from these outputs.

## In this repo

- `sentiment` on headlines and newsletter facts per ticker, as an internal tone signal for coverage notes (never shown as a rating).
- `semantic_rank` / `embed_file` to search coverage notes, Seeking Alpha research and Tabula Mercatuum notes by meaning, and to dedupe wire items.
- `ocr` for charts or scanned filings saved as images/PDFs (`task="table"` for tables).
