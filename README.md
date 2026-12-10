# Receipt Tracker v0.2: one container + GitHub Container Registry

One Docker image launches the upload API (8080), OCR worker (internal) and Claude MCP server (8090). Uses Tesseract CPU OCR and `pymupdf` rather than deprecated `fitz` import.

## Publish once to GitHub
1. Create a GitHub repository called `receipt-tracker` and upload **these project files**, including `.github/workflows/docker-publish.yml`. Do not upload `.env`, `data/`, receipt images, or credentials.
2. Push to `main`. In the GitHub repository Actions tab, check **Build and publish Docker image** succeeds.
3. GHCR image name is `ghcr.io/<your-username>/receipt-tracker:latest` (lowercase). If the package is private, authenticate Docker to GHCR with a read:packages-capable token; alternatively make the package public.
4. Copy `compose.example.yaml` service into your existing `C:\Users\c-mat\Home Stack\docker-compose.yml` under the existing `services:` key. Replace `YOUR_GITHUB_USERNAME`.
5. Remove the old `receipt-api`, `receipt-worker`, and `receipt-mcp` service definitions. Keep the existing `receipt-tracker/.env`, `receipt-tracker/data`, and main stack `.env` containing `GROCERIES_PATH=C:/Users/c-mat/kitchenowl-mcp/groceries`.
6. From Home Stack run `docker compose up -d receipt-tracker`. The old containers can be removed with `docker compose up -d --remove-orphans` **only after reviewing** other orphaned services in your stack.
7. Verify `http://localhost:9999/health` and `docker compose logs --tail=40 receipt-tracker`.

## Update without local builds
```
docker compose pull receipt-tracker
docker compose up -d receipt-tracker
```

## iPhone and Claude
Existing Tailscale Serve mapping `https://welcome2themachine.tail629af3.ts.net:9999` and Claude MCP URL `http://localhost:8090/mcp` remain unchanged. In Shortcuts share a Notes-scanned PDF to `Get Contents of URL` as POST Form with **one File field named `file`** and `X-Upload-Token` header. Old `text` form uploads remain supported.

## Compatibility and safety
- Database tables and field names are kept compatible with the original starter. Back up `receipt-tracker/data` before switching.
- The image runs as UID 10001; ensure the host `data/` bind mount is writable from the container. On Docker Desktop Windows bind mounts this normally works, but verify it.
- The MCP endpoint has no built-in authentication: keep port 8090 loopback-only, never publish via Tailscale/Funnel.
- Catalog folder is read-only. Suggestions are queued; approval does not automatically edit catalog.md.
- **Shopping list completion and KitchenOwl expense posting are not implemented yet.** OCR and parsing are preliminary; do not rely on receipt item extraction without checking samples.
- Limits: upload 12 MB, PDF 5 pages, OCR 30 seconds/page, worker capped to 0.5 CPU and 768 MB container memory. 768 MB is a ceiling, not idle usage.
- The GHCR workflow builds on GitHub-hosted runners, so the gaming PC only downloads the published image.
