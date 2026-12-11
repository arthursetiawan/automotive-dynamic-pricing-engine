# Portfolio demo → pricing API

The static portfolio UI lives at [https://arthursetiawan.github.io/demos/automotive-pricing/](https://arthursetiawan.github.io/demos/automotive-pricing/). This repo is the **real** FastAPI service. The demo can stay on mock data until you set a public API base URL; there are **no API keys** and nothing secret to embed in the Pages site.

## Contract

| Item | Value |
|------|--------|
| **Health** | `GET {base}/health` |
| **Predict** | `POST {base}/predict` — same JSON body as README curl examples |
| **Optimize** | `POST {base}/optimize-price` — quote fields + optional `target_margin` |
| **OpenAPI** | `{base}/docs` (Swagger) and `{base}/openapi.json` |
| **CORS** | Browser calls from `https://arthursetiawan.github.io` require the API to allow that origin (default in this service). |

`{base}` must **not** include a trailing slash.

### Example request bodies

```json
{
  "part_category": "brake",
  "base_cost": 80.0,
  "list_price": 160.0,
  "requested_discount": 0.10,
  "dealer_tier": "gold",
  "tariff_rate": 0.05
}
```

```json
{
  "part_category": "engine",
  "base_cost": 400.0,
  "list_price": 520.0,
  "requested_discount": 0.25,
  "dealer_tier": "platinum",
  "tariff_rate": 0.12,
  "target_margin": 0.15
}
```

## Pattern A — hosted API + build-time base URL (production)

1. Deploy this Docker image to any HTTPS host (Render, Fly, Cloud Run, etc.). No credentials are required for the public demo endpoints.
2. On the API host, keep or set CORS (comma-separated origins):

   ```bash
   ADPE_CORS_ORIGINS=https://arthursetiawan.github.io
   ```

   Defaults already include that origin and common localhost ports (see `.env.example`).

3. In the **portfolio** demo repo, configure the API base at **build** time (never commit production URLs as secrets—they are public endpoints):

   ```javascript
   // Example: Vite / static bundle
   const API_BASE = import.meta.env.VITE_ADPE_API_BASE?.replace(/\/$/, "") ?? "";
   ```

4. Wire the UI:

   ```javascript
   async function predict(quote) {
     const res = await fetch(`${API_BASE}/predict`, {
       method: "POST",
       headers: { "Content-Type": "application/json" },
       body: JSON.stringify(quote),
     });
     if (!res.ok) throw new Error(await res.text());
     return res.json();
   }

   async function optimizePrice(quote) {
     const res = await fetch(`${API_BASE}/optimize-price`, {
       method: "POST",
       headers: { "Content-Type": "application/json" },
       body: JSON.stringify(quote),
     });
     if (!res.ok) throw new Error(await res.text());
     return res.json();
   }
   ```

5. If `API_BASE` is empty, keep the existing **mock** path so the Pages site still works without a backend.

6. Smoke from your machine (replace `https://your-api.example.com`):

   ```bash
   API_BASE=https://your-api.example.com
   curl -sS "$API_BASE/health" | jq
   curl -sS -X OPTIONS "$API_BASE/predict" \
     -H "Origin: https://arthursetiawan.github.io" \
     -H "Access-Control-Request-Method: POST" \
     -D - -o /dev/null | grep -i access-control
   ```

## Pattern B — local API + browser (no proxy)

For local integration testing when the demo runs on `localhost` or `127.0.0.1`:

```bash
make serve   # API at http://127.0.0.1:8000
```

Point the demo at `http://127.0.0.1:8000` (or set `VITE_ADPE_API_BASE` for a local demo build). Default `ADPE_CORS_ORIGINS` already allows common dev server ports.

## Pattern C — local same-origin proxy (optional)

Use this when you serve the static demo on one port and want the browser to call **`/api/*` on the same origin** (avoids widening CORS during ad-hoc static hosting).

Terminal 1 — API:

```bash
make serve
```

Terminal 2 — proxy (strips `/api` prefix, forwards to the API):

```bash
PYTHONPATH=. python scripts/local_demo_proxy.py --listen 127.0.0.1:8787 --target http://127.0.0.1:8000
```

Terminal 3 — static demo (example):

```bash
cd /path/to/portfolio/demos/automotive-pricing
python -m http.server 5500
```

In the demo, set `API_BASE` to `http://127.0.0.1:8787/api` so requests hit `http://127.0.0.1:8787/api/predict` → proxied to `http://127.0.0.1:8000/predict`.

The proxy is for **local development only**; do not deploy it as production ingress.

## OpenAPI

With `make serve`, open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for interactive docs. Export the schema with `curl -sS http://127.0.0.1:8000/openapi.json | jq .info`.

For portfolio screenshots, capture `/docs` showing `POST /predict` and `POST /optimize-price` with request schemas expanded.