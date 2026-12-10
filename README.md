# Receipt Tracker v0.4 (strict testing mode)

Single-container, CPU-only OCR with layout-aware Tesseract word boxes, receipt metadata, SQLite migrations, duplicate transaction checks, and read-only Claude MCP tools.

## Install via GitHub / GHCR

1. Back up `C:\Users\c-mat\Home Stack\receipt-tracker\data` **before updating**.
2. Replace repository contents with this ZIP's contents (preserve `.github/workflows/docker-publish.yml`). **Never upload `.env` or `data`.**
3. Commit to `main` in your `daisyage12/receipt-tracker` repository (if your actual repository is `receipt-tracker-2`, adjust the Compose image name accordingly).
4. Wait for the GitHub Actions Docker publish workflow to succeed and ensure the GHCR package is accessible.
5. In the existing `receipt-tracker/.env`, add `TEST_MODE=true` and retain `UPLOAD_TOKEN`.
6. In `C:\Users\c-mat\Home Stack` run:

```powershell
docker compose pull receipt-tracker
docker compose up -d --force-recreate receipt-tracker
docker compose logs -f --tail=40 receipt-tracker
```

Your iPhone upload URL, Tailscale Serve, Docker ports 9999/8090, existing SQLite database and Claude MCP connection remain unchanged.

## Testing mode

The container **cannot** write to `catalog.md` because it is mounted read-only, and has no KitchenOwl write adapter. The MCP `decide_suggestion` tool always refuses mutations. Existing Claude filesystem MCP is separate and can still write to your groceries directory, so keep its explicit no-edit testing instructions.

## New behavior

- OCR runs on PDF/image scans with Tesseract TSV bounding-box reconstruction and quality-based retries.
- The worker marks `processing`, then `processed`, `partial`, `needs_rescan`, `duplicate` or `error`.
- Metadata: `created_at`, `purchase_datetime` (date only currently), `transaction_id`, `duplicate_of`, `ocr_score`.
- Exact file hashes and `(store,date,transaction_id)` detect duplicate receipts. New scan rows are retained with `duplicate_of`.
- Line items now support `quantity`, `unit_price`, `price`, `source_line` and `price_source`.
- Deposits and shopping bags are excluded from catalog suggestions. Reconciliation includes detected BCRS deposits where possible.
- Existing `get_receipt`, `list_receipts`, `list_suggestions` MCP tool names are preserved.
- The API also supports authenticated `GET /receipts/{id}/status` using the same `X-Upload-Token` header.

## Limitations

- **This is a test release.** Layout reconstruction is heuristic; receipts with separated price columns, faded print, missing prices or multiplier lines may still be `partial` or `needs_rescan`.
- Reconciliation gaps are diagnostic, never used to invent a product price. Prices inferred from totals require manual review.
- Only new receipts are processed. Historical receipts are not automatically reprocessed.
- Privacy redaction masks common card/loyalty lines in newly processed OCR text, but **original PDF files and historical OCR records remain unredacted**. Secure your data folder and backups.
- `processed` means basic validation passed, not guaranteed product accuracy.
- The `TEST_MODE` guard is mandatory; it cannot be disabled in v0.4.
- The code does not yet provide a full GUI or KitchenOwl shopping-list completion. No external AI model or GPU is used.
