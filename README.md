# Receipt Tracker v0.3: OCR reliability patch

This is an **incremental patch** for the existing v0.2 one-container GitHub repository, not a complete standalone project.

## Update

1. In the GitHub repository `daisyage12/receipt-tracker-2`, replace `app/ocr.py` and `app/worker.py` with the files in this archive, keeping the same folder layout.
2. Leave Dockerfile, Compose, .env, common.py, review_mcp.py, and the existing database unchanged.
3. Commit to `main` and wait for GitHub Actions to publish `ghcr.io/daisyage12/receipt-tracker-2:latest`.
4. On Windows, from `C:\Users\c-mat\Home Stack`:

```powershell
docker compose pull receipt-tracker
docker compose up -d --force-recreate receipt-tracker
docker compose logs -f receipt-tracker
```

## Improvements

- Validates embedded PDF text instead of blindly trusting text length.
- Falls back to Tesseract OCR with PSM 4, 6, 11 and two preprocessing variants, stopping early when a candidate is strong.
- Logs scores and chosen OCR methods without dumping personal details.
- Returns `needs_review` when store, total, products or basic OCR quality is inadequate.
- Returns `ocr_failed` for empty OCR output, `error` for technical failures.
- Existing MCP tool names, SQLite tables and iPhone upload endpoint stay the same.

## Notes

- `processed` means basic extraction checks passed, **not** that every item and price is correct. The parser in common.py is unchanged and may still miss Pama receipt lines.
- Old receipts (including #7) are **not automatically reprocessed**; status and historical data are preserved. To test the new OCR, upload a fresh scan or add a safe explicit reprocess feature later. Do not manually flip status to pending without clearing previous extracted items/suggestions, or they may duplicate.
- OCR remains CPU-only. If the container reaches its 0.5 CPU cap, a receipt may take longer. No GPU or Claude API required.
- No KitchenOwl shopping-list writes are enabled.
