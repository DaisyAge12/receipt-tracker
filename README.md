# Receipt Tracker v0.7.1 targeted source patch

This is **not** a complete Docker build context. Apply to the existing v0.7.0 GitHub repository with flat `app/` Python modules. It does not replace the Dockerfile, supervisor, API, OCR or MCP server.

## Purpose
- Clean `PLUMCAKE 1.79 x. 3` to `PLUMCAKE` for review/matching, while preserving the original OCR text and parsed quantity.
- Stage catalog-matched products from receipts even when financial totals are missing.
- Require **explicit approval** before observations contribute to purchase-history counts.
- One distinct product per receipt counts once, even if quantity is 3.
- Ignore duplicate receipts in approved history.
- Keep TEST_MODE and KitchenOwl/catalog mutation safeguards intact.

## Apply
1. Back up your existing repo and SQLite database.
2. Extract this ZIP to a temporary folder.
3. From the repository root: `python path/to/patch/apply_patch.py .` (replace path).
4. Run tests with `PYTHONPATH=app python -m unittest discover -s path/to/patch/tests -v` on Linux, or in PowerShell: `$env:PYTHONPATH='app'; python -m unittest discover -s path/to/patch/tests -v`.
5. Commit and push through GitHub Desktop, build your existing image, and recreate your container after backing up data.

## Approval and review
There is deliberately **no automatic approval**. Pending observations are stored in `habit_observations` and are visible with a read-only SQLite query. After explicit user approval, an operator can call `habit_history.approve_observation` for a specific receipt and exact product name. In TEST_MODE, do not call it, as it writes approval state. The existing MCP tool has not been extended to approve observations.

## Important limitations
- The supplied original v0.7.0 ZIP was not available to reopen in this workspace. The patcher checks known worker anchors and stops before changing files if they differ.
- `stage_receipt` runs before the worker's duplicate decision is committed. Approved history still excludes receipts flagged as duplicates.
- The worker's financial status remains `needs_rescan` when totals are absent. This does not prevent staging habit observations.
- Unknown products remain suggestions, not training observations. A product must already be in the approved catalog/alias map to be staged.
- `history_from_db` now returns only explicitly approved observations; existing inferred history is not migrated.
- A Docker build and integration test against your live DB were not possible here.
