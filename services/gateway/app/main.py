import os
import re
import time
import httpx
import websockets
import asyncio
from urllib.parse import quote
from fastapi import FastAPI, Request, Response, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from app.config import settings

_docs_url = "/docs" if os.getenv("ENVIRONMENT", "development") != "production" else None

app = FastAPI(title="API Gateway", version="1.0.0", docs_url=_docs_url)

_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
_cors_all = "*" in _cors_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _cors_all else _cors_origins,
    allow_credentials=not _cors_all,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Route map ───────────────────────────────────────────────
ROUTES = {
    "/auth":            settings.AUTH_SERVICE_URL,
    "/settings":        settings.ORG_SERVICE_URL,
    "/orgs":            settings.ORG_SERVICE_URL,
    "/divisions":       settings.ORG_SERVICE_URL,
    "/projects":        settings.ORG_SERVICE_URL,
    "/enroll":          settings.FACE_CORE_URL,
    "/verify":          settings.FACE_CORE_URL,
    "/identify":        settings.FACE_CORE_URL,
    "/recognize":       settings.FACE_CORE_URL,
    "/persons":         settings.FACE_CORE_URL,
    "/project-persons": settings.FACE_CORE_URL,
    "/vectors":         settings.FACE_CORE_URL,
    "/compare":         settings.FACE_CORE_URL,
    "/snapshots":       settings.FACE_CORE_URL,
    "/photos":          settings.FACE_CORE_URL,
    "/analyze":         settings.FACE_CORE_URL,
    "/face-inspect":    settings.FACE_CORE_URL,
    "/identify/batch":  settings.FACE_CORE_URL,
    "/employees":       settings.FACE_CORE_URL,
    "/sessions":        settings.FACE_CORE_URL,
    "/session":         settings.FACE_CORE_URL,
    "/liveness":        settings.FACE_CORE_URL,
    "/logs":            settings.FACE_CORE_URL,
    "/stats":           settings.FACE_CORE_URL,
    "/analyze-emotion": settings.FACE_CORE_URL,
    "/compare-faces":   settings.FACE_CORE_URL,
    "/face-inspect":    settings.FACE_CORE_URL,
    "/check-face":      settings.FACE_CORE_URL,
}

# Face-core internal base URL for WebSocket (http→ws)
_WS_FACE_CORE = settings.FACE_CORE_URL.replace("http://", "ws://").replace("https://", "wss://")


def _normalize(path: str) -> str:
    """Strip /api prefix if present (direct gateway calls, no nginx in front)."""
    return path[4:] if path.startswith("/api/") else path


def _resolve(path: str) -> str | None:
    for prefix, target in ROUTES.items():
        if path.startswith(prefix):
            return target + path
    return None


# ─── Permission → path mapping ───────────────────────────────

PERM_PATHS: dict[str, list[tuple[str, str]]] = {
    "enroll":           [("/enroll", "post")],
    "enroll_batch":     [("/enroll/batch", "post")],
    "verify":           [("/verify", "post")],
    "identify":         [("/identify", "post")],
    "identify_batch":   [("/identify/batch", "post")],
    "analyze":          [("/analyze-emotion", "post"), ("/analyze-emotion/upload", "post")],
    "compare_faces":    [("/compare-faces", "post"), ("/compare-faces/upload", "post"),
                         ("/compare-faces/compare", "post")],
    "face_inspect":     [("/face-inspect", "post"), ("/face-inspect/upload", "post")],
    "employees_read":   [("/employees", "get"), ("/employees/{employee_id}", "get")],
    "employees_write":  [("/employees/import", "post"), ("/employees/{employee_id}/photo", "put")],
    "employees_delete": [("/employees/{employee_id}", "delete"), ("/employees", "delete")],
    "persons_read":     [
        ("/persons", "get"),
        ("/persons/count", "get"),
        ("/persons/duplicates", "get"),
        ("/persons/{person_id}", "get"),
        ("/persons/{person_id}/vectors", "get"),
        ("/vectors/count", "get"),
    ],
    "persons_delete":   [
        ("/persons/{person_id}", "delete"),
        ("/persons/{person_id}/vectors/{vector_id}", "delete"),
    ],
    "logs_read":        [("/logs", "get"), ("/logs/stats", "get")],
}

ALL_PERMS = list(PERM_PATHS.keys())

# ─── Path → permission reverse map (compiled regexes) ────────
# e.g. /persons/{person_id} → regex /persons/[^/]+$
_PATH_RULES: list[tuple[re.Pattern, str, str]] = []
for _perm, _entries in PERM_PATHS.items():
    for (_path_pat, _method) in _entries:
        _rx = re.compile(re.sub(r"\{[^}]+\}", "[^/]+", _path_pat) + r"$")
        _PATH_RULES.append((_rx, _method.upper(), _perm))


def _find_required_perm(path: str, method: str) -> str | None:
    """Returns required permission name for path+method, or None if unrestricted."""
    method = method.upper()
    for pattern, pat_method, perm in _PATH_RULES:
        if pat_method == method and pattern.match(path):
            return perm
    return None


# Simple TTL cache: api_key → (enabled_apis, expires_monotonic)
_PERM_CACHE: dict[str, tuple[list[str], float]] = {}
_CACHE_TTL = 30.0  # seconds


async def _get_perms_cached(api_key: str) -> list[str]:
    now = time.monotonic()
    if api_key in _PERM_CACHE:
        perms, expires = _PERM_CACHE[api_key]
        if now < expires:
            return perms
    perms = await _get_project_settings(api_key)
    if perms is None:
        # Transient xato — cache'lamaymiz, shu so'rov uchun deny
        return []
    _PERM_CACHE[api_key] = (perms, now + _CACHE_TTL)
    return perms


async def _get_project_settings(project_key: str) -> list[str] | None:
    """Loyiha yoqilgan API'lari. FAIL CLOSED.
      - 200 → enabled_apis (yo'q bo'lsa bo'sh ro'yxat), cache'lanadi
      - 404/boshqa status → [] (noma'lum kalit), cache'lanadi
      - tarmoq xatosi/timeout → None (transient) — cache'lanmaydi, shu so'rov
        rad etiladi, keyingi so'rov qayta uriladi (org blip'ida uzoq bloklamaslik uchun)"""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{settings.ORG_SERVICE_URL}/projects/by-key/{project_key}")
            if r.status_code == 200:
                data = r.json().get("settings", {})
                return data.get("enabled_apis", [])
            return []
    except Exception:
        return None


# Ruxsat tizimiga bog'lanmagan, har bir loyiha hujjatida DOIM ko'rinadigan
# endpointlar (gateway ularni PERM_PATHS'da yo'qligi uchun bloklamaydi ham).
_ALWAYS_VISIBLE: set[tuple[str, str]] = {
    ("/liveness/check", "post"),
}


def _filter_spec(spec: dict, enabled: list[str]) -> dict:
    import copy
    spec = copy.deepcopy(spec)
    allowed: set[tuple[str, str]] = set(_ALWAYS_VISIBLE)
    for perm in enabled:
        for path_method in PERM_PATHS.get(perm, []):
            allowed.add(path_method)

    new_paths: dict = {}
    for path, methods in spec.get("paths", {}).items():
        new_methods: dict = {}
        for method, op in methods.items():
            if (path, method) in allowed:
                new_methods[method] = op
        if new_methods:
            new_paths[path] = new_methods
    spec["paths"] = new_paths

    # Remove x-api-key from all endpoint parameters (auto-injected by project Swagger)
    for path_item in new_paths.values():
        for op in path_item.values():
            if "parameters" in op:
                op["parameters"] = [
                    p for p in op["parameters"]
                    if not (p.get("in") == "header" and p.get("name") == "x-api-key")
                ]

    # Remove security schemes (key is auto-injected, no need to show Authorize button)
    spec.get("components", {}).pop("securitySchemes", None)
    spec.pop("security", None)
    for path_item in new_paths.values():
        for op in path_item.values():
            op.pop("security", None)

    # Simplify EnrollRequest: remove metadata field (it's auto-managed per org)
    schemas = spec.get("components", {}).get("schemas", {})
    if "EnrollRequest" in schemas:
        enroll_schema = schemas["EnrollRequest"]
        enroll_schema.get("properties", {}).pop("metadata", None)
        if "metadata" in enroll_schema.get("required", []):
            enroll_schema["required"].remove("metadata")
        if "example" in enroll_schema:
            enroll_schema["example"].pop("metadata", None)
    if "BatchEnrollItem" in schemas:
        item_schema = schemas["BatchEnrollItem"]
        item_schema.get("properties", {}).pop("metadata", None)
        if "metadata" in item_schema.get("required", []):
            item_schema["required"].remove("metadata")

    return spec


# ─── Face-core spec (global, filtrsiz) ───────────────────────

@app.get("/face-spec")
async def face_spec():
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(settings.FACE_CORE_URL + "/openapi.json")
    return Response(content=resp.content, media_type="application/json")


# ─── Face-core spec (project uchun filtrlangan) ───────────────

@app.get("/face-spec/{project_key}")
async def face_spec_project(project_key: str):
    import json
    enabled = await _get_project_settings(project_key)
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(settings.FACE_CORE_URL + "/openapi.json")
    spec = _filter_spec(resp.json(), enabled)
    # Relative server URL — Swagger uses current origin automatically
    spec["servers"] = [{"url": "/api", "description": "Gateway"}]
    return Response(content=json.dumps(spec), media_type="application/json")


# ─── Per-project Swagger UI ───────────────────────────────────

@app.get("/project-docs/{project_key}", response_class=HTMLResponse)
async def project_docs(project_key: str):
    html = f"""<!DOCTYPE html>
<html lang="uz">
<head>
  <title>API Docs — {project_key}</title>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css">
  <style>
    :root {{
      --bg: #09090b;
      --surface: #18181b;
      --surface2: #27272a;
      --border: #3f3f46;
      --accent: #6366f1;
      --accent-light: #818cf8;
      --text: #f4f4f5;
      --muted: #71717a;
      --success: #22c55e;
      --danger: #ef4444;
    }}

    * {{ box-sizing: border-box; }}
    body {{ margin: 0; background: var(--bg); font-family: 'Inter', system-ui, sans-serif; }}

    /* ── Top bar ── */
    #topbar {{
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 12px 24px;
      display: flex;
      align-items: center;
      gap: 16px;
      position: sticky;
      top: 0;
      z-index: 100;
    }}
    #topbar .logo {{
      width: 32px; height: 32px;
      background: linear-gradient(135deg, var(--accent), #4f46e5);
      border-radius: 10px;
      display: flex; align-items: center; justify-content: center;
      font-size: 16px;
    }}
    #topbar .title {{ color: var(--text); font-weight: 700; font-size: 15px; }}
    #topbar .subtitle {{ color: var(--muted); font-size: 12px; margin-top: 1px; }}
    #topbar .key-badge {{
      margin-left: auto;
      background: var(--surface2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 6px 12px;
      display: flex; align-items: center; gap-8px;
      gap: 8px;
      cursor: pointer;
      transition: background .15s;
    }}
    #topbar .key-badge:hover {{ background: #3f3f46; }}
    #topbar .key-badge span {{
      font-family: monospace; font-size: 12px; color: var(--accent-light);
    }}
    #topbar .key-badge svg {{ width: 14px; height: 14px; color: var(--muted); }}
    #copied-toast {{
      position: fixed; bottom: 24px; right: 24px;
      background: var(--success); color: white;
      padding: 10px 18px; border-radius: 10px;
      font-size: 13px; font-weight: 600;
      opacity: 0; pointer-events: none;
      transition: opacity .2s;
      z-index: 9999;
    }}
    #copied-toast.show {{ opacity: 1; }}

    /* ── Swagger overrides ── */
    .swagger-ui {{ background: transparent !important; }}
    .swagger-ui .wrapper {{ padding: 0 24px 48px; max-width: 1200px; margin: 0 auto; }}

    /* Topbar hide */
    .swagger-ui .topbar {{ display: none !important; }}

    /* Info block */
    .swagger-ui .info {{ margin: 24px 0 16px; }}
    .swagger-ui .info .title {{
      color: var(--text) !important;
      font-size: 22px !important;
      font-weight: 700 !important;
    }}
    .swagger-ui .info .description p {{
      color: var(--muted) !important;
      font-size: 13px !important;
    }}

    /* Hide auth / security */
    .swagger-ui .auth-wrapper {{ display: none !important; }}
    .swagger-ui .authorization__btn {{ display: none !important; }}

    /* Hide x-api-key header param row */
    .swagger-ui tr.parameters:has([data-param-name="x-api-key"]) {{ display: none !important; }}
    .swagger-ui .parameters-col_name:has(~ .parameters-col_description [data-param-name="x-api-key"]) {{ display: none !important; }}

    /* Operation blocks */
    .swagger-ui .opblock {{
      background: var(--surface) !important;
      border: 1px solid var(--border) !important;
      border-radius: 12px !important;
      margin-bottom: 10px !important;
      box-shadow: none !important;
    }}
    .swagger-ui .opblock .opblock-summary {{
      border-radius: 12px !important;
      padding: 10px 16px !important;
    }}
    .swagger-ui .opblock .opblock-summary-method {{
      border-radius: 6px !important;
      font-weight: 700 !important;
      font-size: 12px !important;
      min-width: 64px !important;
      text-align: center !important;
    }}
    .swagger-ui .opblock-summary-description {{
      color: var(--text) !important;
      font-size: 13px !important;
    }}
    .swagger-ui .opblock-body {{ background: var(--surface2) !important; border-radius: 0 0 12px 12px !important; }}

    /* Tags */
    .swagger-ui .opblock-tag {{
      color: var(--text) !important;
      font-size: 14px !important;
      font-weight: 700 !important;
      border-bottom: 1px solid var(--border) !important;
      padding: 16px 0 8px !important;
      margin-top: 8px !important;
    }}
    .swagger-ui .opblock-tag:hover {{ background: transparent !important; }}

    /* Models */
    .swagger-ui section.models {{
      background: var(--surface) !important;
      border: 1px solid var(--border) !important;
      border-radius: 12px !important;
      margin-top: 24px !important;
    }}
    .swagger-ui section.models h4 {{
      color: var(--text) !important;
      font-size: 14px !important;
    }}

    /* Inputs */
    .swagger-ui input, .swagger-ui textarea, .swagger-ui select {{
      background: var(--surface2) !important;
      border: 1px solid var(--border) !important;
      color: var(--text) !important;
      border-radius: 8px !important;
    }}
    .swagger-ui input:focus, .swagger-ui textarea:focus {{
      border-color: var(--accent) !important;
      outline: none !important;
    }}

    /* Buttons */
    .swagger-ui .btn {{
      border-radius: 8px !important;
      font-weight: 600 !important;
      font-size: 13px !important;
    }}
    .swagger-ui .btn.execute {{
      background: var(--accent) !important;
      border-color: var(--accent) !important;
      color: white !important;
    }}
    .swagger-ui .btn.execute:hover {{ background: #4f46e5 !important; }}
    .swagger-ui .btn.cancel {{
      background: transparent !important;
      border-color: var(--border) !important;
      color: var(--muted) !important;
    }}
    .swagger-ui .btn.try-out__btn {{
      background: transparent !important;
      border-color: var(--accent) !important;
      color: var(--accent-light) !important;
    }}

    /* Response */
    .swagger-ui .responses-wrapper {{ background: transparent !important; }}
    .swagger-ui .response-col_status {{ color: var(--text) !important; }}
    .swagger-ui .highlight-code {{
      background: #0d0d0f !important;
      border-radius: 8px !important;
    }}
    .swagger-ui .microlight {{ background: #0d0d0f !important; color: #a5b4fc !important; }}

    /* Parameter labels */
    .swagger-ui .parameters-col_name {{
      color: var(--text) !important;
    }}
    .swagger-ui .parameter__name {{ color: var(--text) !important; font-weight: 600 !important; }}
    .swagger-ui .parameter__type {{ color: var(--accent-light) !important; }}
    .swagger-ui table.parameters td {{ border-color: var(--border) !important; }}

    /* Scrollbar */
    ::-webkit-scrollbar {{ width: 6px; height: 6px; }}
    ::-webkit-scrollbar-track {{ background: var(--bg); }}
    ::-webkit-scrollbar-thumb {{ background: var(--border); border-radius: 3px; }}
  </style>
</head>
<body>

<div id="topbar">
  <div class="logo">🔍</div>
  <div>
    <div class="title">NDT API</div>
    <div class="subtitle">Loyiha: <strong style="color:var(--accent-light)">{project_key}</strong></div>
  </div>
  <button class="key-badge" onclick="copyKey()" title="API kalitni nusxalash">
    <span id="key-display">{project_key[:12]}••••</span>
    <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
      <rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
    </svg>
  </button>
</div>

<div id="swagger-ui"></div>
<div id="copied-toast">✓ Nusxalandi</div>

<script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
<script>
const PROJECT_KEY = '{project_key}';

function copyKey() {{
  navigator.clipboard.writeText(PROJECT_KEY);
  const t = document.getElementById('copied-toast');
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2000);
}}

window.onload = function() {{
  const ui = SwaggerUIBundle({{
    url: window.location.origin + "/api/face-spec/" + PROJECT_KEY,
    dom_id: '#swagger-ui',
    presets: [SwaggerUIBundle.presets.apis, SwaggerUIBundle.SwaggerUIStandalonePreset],
    layout: "BaseLayout",
    deepLinking: true,
    displayRequestDuration: true,
    defaultModelsExpandDepth: 0,
    requestInterceptor: function(req) {{
      req.headers['x-api-key'] = PROJECT_KEY;
      var origin = window.location.origin;
      if (req.url.startsWith(origin + '/') && !req.url.startsWith(origin + '/api/')) {{
        req.url = origin + '/api' + req.url.slice(origin.length);
      }}
      return req;
    }},
    onComplete: function() {{
      ui.preauthorizeApiKey('ApiKeyHeader', PROJECT_KEY);
    }}
  }});
  window.ui = ui;
}};
</script>
</body>
</html>"""
    return HTMLResponse(html)


# ─── Health ───────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "service": "gateway"}


@app.get("/health/detailed")
async def health_detailed():
    services = {
        "auth":         settings.AUTH_SERVICE_URL + "/health",
        "organization": settings.ORG_SERVICE_URL + "/health",
        "face-core":    settings.FACE_CORE_URL + "/health",
    }
    results = {}
    async with httpx.AsyncClient(timeout=5) as client:
        for name, url in services.items():
            t0 = asyncio.get_event_loop().time()
            try:
                r = await client.get(url)
                latency = int((asyncio.get_event_loop().time() - t0) * 1000)
                results[name] = {"status": "ok" if r.status_code == 200 else "error", "latency_ms": latency}
            except Exception as e:
                results[name] = {"status": "down", "error": str(e)}

    all_ok = all(v["status"] == "ok" for v in results.values())
    return {
        "status": "ok" if all_ok else "degraded",
        "gateway": "ok",
        "services": results,
    }


# ─── WebSocket proxy helpers ─────────────────────────────────

async def _ws_log_stream_handler(websocket: WebSocket):
    await websocket.accept()
    api_key = websocket.query_params.get("api_key", "")
    token = websocket.query_params.get("token", "") or websocket.cookies.get("access_token", "")
    qs = f"api_key={quote(api_key, safe='')}" if api_key else ""
    if token:
        qs += ("&" if qs else "") + f"token={quote(token, safe='')}"
    target_ws = f"{_WS_FACE_CORE}/logs/stream?{qs}"
    try:
        async with websockets.connect(target_ws) as upstream:
            async for msg in upstream:
                await websocket.send_text(msg)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"[ws_log_stream] upstream xato: {e}")


async def _ws_identify_handler(websocket: WebSocket):
    await websocket.accept()
    api_key = websocket.query_params.get("api_key", "")
    target_ws = f"{_WS_FACE_CORE}/identify/ws?api_key={quote(api_key, safe='')}"
    try:
        async with websockets.connect(target_ws, max_size=10 * 1024 * 1024) as upstream:
            async def c2u():
                try:
                    async for msg in websocket.iter_text():
                        await upstream.send(msg)
                except Exception:
                    pass
            async def u2c():
                try:
                    async for msg in upstream:
                        await websocket.send_text(msg)
                except Exception:
                    pass
            done, pending = await asyncio.wait(
                [asyncio.ensure_future(c2u()), asyncio.ensure_future(u2c())],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"[ws_identify] upstream xato: {e}")


async def _ws_liveness_handler(websocket: WebSocket):
    await websocket.accept()
    api_key = websocket.query_params.get("api_key", "")
    person_id = websocket.query_params.get("person_id", "")
    # Injection oldini olish: faqat harf, raqam, defis, pastki chiziq
    person_id_safe = re.sub(r"[^\w\-]", "", person_id)[:128]
    pid_param = f"&person_id={quote(person_id_safe, safe='')}" if person_id_safe else ""
    target_ws = f"{_WS_FACE_CORE}/liveness/ws?api_key={quote(api_key, safe='')}{pid_param}"
    try:
        async with websockets.connect(target_ws, max_size=10 * 1024 * 1024) as upstream:
            async def c2u():
                try:
                    async for msg in websocket.iter_text():
                        await upstream.send(msg)
                except Exception:
                    pass
            async def u2c():
                try:
                    async for msg in upstream:
                        await websocket.send_text(msg)
                except Exception:
                    pass
            done, pending = await asyncio.wait(
                [asyncio.ensure_future(c2u()), asyncio.ensure_future(u2c())],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for t in pending:
                t.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"[ws_liveness] upstream xato: {e}")


# ─── WebSocket routes (with and without /api/ prefix) ────────

@app.websocket("/logs/stream")
async def ws_log_stream(websocket: WebSocket):
    await _ws_log_stream_handler(websocket)

@app.websocket("/api/logs/stream")
async def ws_log_stream_api(websocket: WebSocket):
    await _ws_log_stream_handler(websocket)


@app.websocket("/identify/ws")
async def ws_identify(websocket: WebSocket):
    await _ws_identify_handler(websocket)

@app.websocket("/api/identify/ws")
async def ws_identify_api(websocket: WebSocket):
    await _ws_identify_handler(websocket)


@app.websocket("/liveness/ws")
async def ws_liveness(websocket: WebSocket):
    await _ws_liveness_handler(websocket)

@app.websocket("/api/liveness/ws")
async def ws_liveness_api(websocket: WebSocket):
    await _ws_liveness_handler(websocket)


# ─── HTTP proxy (catch-all) ───────────────────────────────────

@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(path: str, request: Request):
    full_path = _normalize("/" + path)
    target_url = _resolve(full_path)
    if not target_url:
        raise HTTPException(status_code=404, detail=f"Route topilmadi: {full_path}")

    # ── Permission enforcement for project API keys ──────────
    api_key = request.headers.get("x-api-key", "")
    if api_key:
        required_perm = _find_required_perm(full_path, request.method)
        if required_perm is not None:
            enabled = await _get_perms_cached(api_key)
            if required_perm not in enabled:
                raise HTTPException(
                    status_code=403,
                    detail=f"Bu funksiya ushbu loyihada yoqilmagan ({required_perm})"
                )

    body = await request.body()
    headers = dict(request.headers)
    for h in ("host", "content-length", "transfer-encoding"):
        headers.pop(h, None)

    # If no Authorization header, check for access_token cookie
    if "authorization" not in headers and "Authorization" not in headers:
        access_token = request.cookies.get("access_token")
        if access_token:
            headers["authorization"] = f"Bearer {access_token}"

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.request(
            method=request.method,
            url=target_url,
            headers=headers,
            content=body,
            params=dict(request.query_params),
        )

    # Build response headers, excluding hop-by-hop and set-cookie (handled separately)
    _skip = {"set-cookie", "transfer-encoding", "content-encoding", "content-length"}
    resp_headers = {k: v for k, v in resp.headers.items() if k.lower() not in _skip}
    response = Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=resp_headers,
        media_type=resp.headers.get("content-type"),
    )
    # Forward all Set-Cookie headers from upstream (httpx uses multi_items())
    for key, value in resp.headers.multi_items():
        if key.lower() == "set-cookie":
            response.headers.append("set-cookie", value)
    return response
