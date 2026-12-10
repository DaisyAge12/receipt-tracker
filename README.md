# Receipt Tracker v0.8.0 source candidate

This is built from the **11 Python modules you supplied**, plus the Dockerfile text. `supervisor.py` and `requirements.txt` are reconstructed and should be compared against your live repository before merging. It is **not** a validated live Docker deployment.

## What changed
- `app/habits_v08.py`: new SQLite tables for raw product observations, persistent approved mappings, receipt fingerprints, catalog proposals, audit log and future automation policy.
- `app/worker.py`: stores all recognizable product names, including unmatched items, and detects identical OCR scans (including old receipts when OCR text is retained). Financial parser and upload behavior remain unchanged.
- `app/history.py`: counts only approved, nonduplicate observations.
- `app/review_mcp.py`: adds read-only tools `get_unmatched_products`, `suggest_product_match`, `get_shopping_history`, `get_catalog_update_proposals`, and `get_automation_policy`. Existing tools remain.
- `app/optimizer.py`: original 70% shopping-trip consolidation preserved.
- `app/api.py`, `app/parser.py`, `app/ocr.py`: supplied implementations preserved.

## Safety and limits
- **TEST_MODE=true is required by the existing worker.** No KitchenOwl lists, foods or `catalog.md` are modified.
- New receipt observations are staged as `pending_match` during TEST_MODE. No approval mutation tool is exposed through MCP. The internal `approve_mapping` function requires an explicit confirmation and TEST_MODE=false; do not use it until a separate authorized release enables writes.
- `catalog_update_mode=approval` is stored in the database. `automatic` is reserved for future policy implementation, **not active**. `catalog_proposals` and audit tables are schema scaffolding; the current MCP returns calculated proposals without writing them.
- Approved mappings are reused for subsequent receipts when write mode is eventually enabled. Until then, history remains empty for new observations.
- Fingerprints are exact normalized OCR hashes. Different OCR output from the same physical receipt may not deduplicate. Transaction-ID matching is retained.
- The original receipt `needs_rescan` status is independent of product staging.
- Matching suggestions are supplied by Claude after searching KitchenOwl. Receipt Tracker does not call KitchenOwl itself or create custom foods.
- The existing API and MCP endpoints have **no built-in authentication** in the supplied files. Keep both ports loopback-only; do not expose remotely without an authenticated proxy.

## Deployment
1. Back up your GitHub repo and SQLite database before any replacement.
2. Extract into a separate directory and compare changes, especially your existing `supervisor.py`, `requirements.txt`, and GitHub Actions workflow. **Do not replace your current Compose stack.**
3. Copy only the changed app modules into the existing flat `app/` folder, keeping the same Dockerfile unless you explicitly want the included version.
4. Run `PYTHONPATH=app python -m pytest -q tests` in a development environment with pytest.
5. Commit and push through GitHub Desktop. Confirm the GHCR workflow successfully published the new image before pulling it.
6. Recreate the container with `TEST_MODE=true` and `CATALOG_PATH=/groceries/catalog.md` as already configured.
7. Upload a test receipt and inspect `get_unmatched_products` or query `purchase_observations`. Verify no catalog or KitchenOwl changes occurred.

## Expected logs
`stage=ocr`, `stage=parse`, `stage=habits staged=N`, `stage=dedup`, `stage=database`, and `worker=heartbeat`.
