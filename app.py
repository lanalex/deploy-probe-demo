"""Deploy Probe — a minimal 2-service app used to test real deployments.

Follows the project guidelines: type hints everywhere, yoda-style naming,
Loguru loggers created inside functions (never module-level), and NO
inner try/except — exceptions bubble to the single uppermost handler, which
logs the FULL stacktrace and surfaces a user-facing toast.
"""

import os
import socket
from datetime import datetime, timezone
from typing import Any

import redis
from flask import Flask, Response, render_template_string
from loguru import logger

app = Flask(__name__)

PAGE_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
  <title>Deploy Probe</title>
  <style>
    :root { color-scheme: dark; --ok:#2ecc71; --bad:#e74c3c; --bg:#0f1220; --card:#1b2034; --fg:#e8ecf5; }
    * { box-sizing: border-box; }
    html, body { margin: 0; height: 100%; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: radial-gradient(1200px 600px at 50% -10%, #243056, var(--bg));
      color: var(--fg); display: flex; align-items: center; justify-content: center;
      padding: max(16px, env(safe-area-inset-top)) 16px max(16px, env(safe-area-inset-bottom));
    }
    .card {
      width: 100%; max-width: 460px; background: var(--card); border-radius: 18px;
      padding: clamp(20px, 6vw, 36px); box-shadow: 0 20px 60px rgba(0,0,0,.45);
      border: 1px solid rgba(255,255,255,.06);
    }
    h1 { font-size: clamp(20px, 6vw, 28px); margin: 0 0 4px; }
    .sub { color: #9aa3c0; font-size: 14px; margin: 0 0 24px; }
    .count { font-size: clamp(48px, 18vw, 88px); font-weight: 800; line-height: 1; letter-spacing: -2px; }
    .count-label { color: #9aa3c0; font-size: 13px; text-transform: uppercase; letter-spacing: 1px; }
    .badge {
      display: inline-flex; align-items: center; gap: 8px; margin-top: 20px;
      padding: 8px 14px; border-radius: 999px; font-weight: 600; font-size: 14px;
      background: rgba(46,204,113,.12); color: var(--ok); border: 1px solid rgba(46,204,113,.35);
    }
    .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--ok); }
    .meta { margin-top: 22px; display: grid; gap: 8px; font-size: 13px; color: #b8c0db; }
    .meta div { display: flex; justify-content: space-between; gap: 12px;
      border-top: 1px solid rgba(255,255,255,.06); padding-top: 8px; }
    .meta code { color: #e8ecf5; }
    .toast {
      margin-bottom: 18px; padding: 12px 14px; border-radius: 12px; font-size: 14px;
      background: rgba(231,76,60,.14); color: var(--bad); border: 1px solid rgba(231,76,60,.4);
    }
  </style>
</head>
<body>
  <main class="card">
    {% if error %}<div class="toast" role="alert">⚠️ {{ error }}</div>{% endif %}
    <h1>Deploy Probe ✅</h1>
    <p class="sub">If you can read this from a real URL, the deploy worked.</p>
    <div class="count-label">Hit count (Redis)</div>
    <div class="count" id="hit-count">{{ hits }}</div>
    <div class="badge" id="db-status"><span class="dot"></span> Redis connected</div>
    <div class="meta">
      <div><span>Served by host</span><code id="hostname">{{ hostname }}</code></div>
      <div><span>Server time (UTC)</span><code id="server-time">{{ server_time }}</code></div>
    </div>
  </main>
</body>
</html>"""


def redis_client_get() -> redis.Redis:
    """Build a Redis client from REDIS_URL. No try/except — let it bubble."""
    redis_url: str = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    return redis.Redis.from_url(redis_url, socket_connect_timeout=3, socket_timeout=3)


def hit_count_increment() -> int:
    """Increment and return the shared hit counter. Errors bubble up."""
    client: redis.Redis = redis_client_get()
    return int(client.incr("deploy_probe:hits"))


@app.route("/")
def index_render() -> str:
    """Top-level route. Any failure here bubbles to error_page_handle."""
    logger.info("Serving index page")
    hits: int = hit_count_increment()
    return render_template_string(
        PAGE_TEMPLATE,
        hits=hits,
        hostname=socket.gethostname(),
        server_time=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        error=None,
    )


@app.route("/healthz")
def health_check_handle() -> tuple[Response, int]:
    """Liveness + Redis reachability probe for the platform health checks."""
    redis_client_get().ping()
    return app.response_class('{"status":"ok"}', mimetype="application/json"), 200


@app.errorhandler(Exception)
def error_page_handle(exc: Exception) -> tuple[str, int]:
    """THE uppermost bound: log full stacktrace + surface a UX toast."""
    logger.exception("Unhandled error while serving request")
    page: str = render_template_string(
        PAGE_TEMPLATE,
        hits="—",
        hostname=socket.gethostname(),
        server_time=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        error=f"{type(exc).__name__}: {exc}",
    )
    return page, 500


def main() -> None:
    logger.info("Starting Deploy Probe in dev mode")
    port: int = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
