# Receipt Tracker v0.7.0 (standalone reconstructed repository)

This is a **complete source tree** with a single-container API, worker, OCR, read-only MCP tools, optimizer, tests, Dockerfile and GitHub Actions workflow. It was reconstructed from the three provided v0.4.1 Python files plus new code. It is **not guaranteed compatible with the original unpublished repository or database**. Back up your existing data and deploy to a separate test directory first.

## Setup
1. Extract the archive into a NEW directory (do not overwrite your current Home Stack).
2. Create `Groceries/catalog.md` containing your real existing catalog. Do not commit it to Git.
3. `docker compose up -d --build` (requires Docker; image builds locally).
4. `docker compose logs -f --tail=100 receipt-tracker`.
5. `http://localhost:9999/health`, `http://localhost:9999/status`.
6. Upload a scanned PDF as multipart field **`file`** to `POST /receipts`. Returns `id` and `pending`. Check `GET /receipts/{id}`.
7. MCP endpoint: `http://localhost:8090/mcp` on loopback only. Connect through your existing authenticated bridge if remote access is needed.

## Safety
- `TEST_MODE=true` is required by the worker. The MCP server is read-only; no KitchenOwl catalog or list mutation occurs.
- The mounted `catalog.md` is read-only; missing catalog prevents processing and optimization rather than inventing assignments.
- `receipt-data` persists SQLite and uploaded receipts and is gitignored.
- Do not publish ports externally without authentication and access control. A reverse proxy is not authentication.
- The original database schema was not supplied. Automatic column additions are conservative but a copy of the real database must be tested before migration.
- The iPhone shortcut may need its upload field adjusted to `file`; this new API is not guaranteed to match the prior endpoint's request body.

## Logging
Logs include supervisor service starts/exits, receipt uploads, worker polling/heartbeat, OCR page progress, parsing, duplicate detection, habit candidates, DB commits, and optimizer calls. Set `LOG_LEVEL=DEBUG` for more verbosity. `WORKER_HEARTBEAT_SECONDS=60` controls idle status messages.

## Tests
`PYTHONPATH=app python -m pytest -q tests` (pytest for local development; not required in the runtime image).

## Limitations
- OCR is CPU-based Tesseract and PDF rendering via PyMuPDF; no heavy AI models.
- Existing financial parser behavior is retained. Partial readable receipts with no total are not yet guaranteed to contribute to history, and no receipt-to-KitchenOwl purchase marking occurs. This remains proposal-only by design.
- Store history requires catalog matches and distinct receipt observations. Duplicate detection without a readable transaction ID remains limited.
- This reconstructed MCP server exposes `receipt_status`, `pending_suggestions`, and `optimize_shopping_list`. It may not include all review tools from your original server.
- GitHub Actions publishes images on version tags; no registry login or secrets are stored in the repo.
