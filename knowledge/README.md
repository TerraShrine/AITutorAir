# 本地知识库（Knowledge Base）

The tutor can inject locally built study notes (handouts, methodology cards,
your own notes) as context to the LLM.

> **Important:** the public repository does **not** include any third-party
> textbook excerpts, publisher material, or personal handouts. The sliced
> knowledge files (`chunks.jsonl`, `catalog.json`, `sources/`, caches) are
> git-ignored and live only on your own machine.

## Build your own KB

1. Collect materials you are licensed to use (your own notes, open-licensed
   texts, approved handouts).
2. Run the local build tool to slice and index them:

```bash
python3 tools/build_kb.py
```

3. The tutor (`tutor/kb.py`) performs a lightweight local BM25 lookup and
   injects the most relevant slices into the prompt.

## Privacy

- All KB lookup runs locally; no corpus text is sent to the cloud unless you
  choose to send the final prompt.
- Do not commit third-party textbook PDFs, excerpts, or personal answer banks.
