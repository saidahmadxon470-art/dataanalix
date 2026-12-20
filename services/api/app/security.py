"""Response headers every API answer carries.

The API only speaks JSON (and file downloads the web app passes on), so nothing it sends should
ever be rendered, framed, cached by a shared cache or guessed at by a browser.
"""

from fastapi import FastAPI, Request

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
}
# The interactive documentation (development only) needs scripts and styles.
_DOCS = ("/docs", "/openapi.json")


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def add_headers(request: Request, call_next):
        response = await call_next(request)
        documentation = request.url.path.startswith(_DOCS)
        for name, value in HEADERS.items():
            if documentation and name == "Content-Security-Policy":
                continue
            response.headers.setdefault(name, value)
        return response
