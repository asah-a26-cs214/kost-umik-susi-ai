"""Routes for the internal testing UI.

The UI is served by the same FastAPI process as the API so the demo has no
separate build server. All data still comes from `/api/v1/*`.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

UI_DIR = Path(__file__).resolve().parent
TEMPLATES = Jinja2Templates(directory=str(UI_DIR / "templates"))

router = APIRouter(tags=["ui"])


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def index(request: Request) -> HTMLResponse:
    return TEMPLATES.TemplateResponse(
        request=request,
        name="index.html",
        context={"app_version": "1.0.0"},
    )


@router.get("/ui/health-check", response_class=HTMLResponse, include_in_schema=False)
def health_check_page() -> HTMLResponse:
    return HTMLResponse(
        """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Health Check | Kost Umik Susi</title>
  <link rel="stylesheet" href="/ui/static/css/app.css" />
</head>
<body class="bg-paper text-ink">
  <main class="mx-auto max-w-[720px] px-4 py-10">
    <p class="text-xs font-semibold uppercase tracking-[0.08em] text-accent">Diagnostik</p>
    <h1 class="mt-1 text-[32px] font-semibold">Health check layanan</h1>
    <p class="mt-2 text-sm text-muted">Halaman ini membaca status langsung dari endpoint kesehatan.</p>
    <pre id="health-output" class="surface-card mt-4 overflow-x-auto p-4 text-sm">Memuat...</pre>
    <p class="mt-4"><a class="font-semibold text-accent underline underline-offset-2" href="/">Kembali ke ruang uji</a></p>
  </main>
  <script>
    fetch('/api/v1/health')
      .then((response) => response.json())
      .then((payload) => {
        document.getElementById('health-output').textContent = JSON.stringify(payload, null, 2);
      })
      .catch((error) => {
        document.getElementById('health-output').textContent = String(error);
      });
  </script>
</body>
</html>""",
        status_code=200,
    )
