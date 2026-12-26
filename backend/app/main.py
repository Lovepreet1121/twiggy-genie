"""The web app. Run with:  uvicorn app.main:app   (from the backend/ folder)

One server, one address:
  /api/...   the shop (REST)
  /mcp       the MCP server (for AI assistants)
  /          the Genie chat page (added later)
"""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from . import config
from .api import router
from .db import SessionLocal, init_db
from .errors import ServiceError
from .mcp_server import build_mcp_asgi_app, mcp
from .seed import seed_if_empty
from .simulator import simulator_loop

mcp_asgi_app = build_mcp_asgi_app()   # must be built before the lifespan starts


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_if_empty(db)
    task = asyncio.create_task(simulator_loop(SessionLocal)) if config.RUN_SIMULATOR else None
    async with mcp.session_manager.run():       # starts the MCP engine
        yield
    if task:
        task.cancel()


app = FastAPI(title="Twiggy", description="Food delivery shop API + MCP server + Genie agent", lifespan=lifespan)

# Logins use a Bearer header (not cookies), so allowing any website to call the API is safe.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["Mcp-Session-Id", "WWW-Authenticate"])
app.include_router(router)


@app.exception_handler(ServiceError)
async def service_error_handler(request: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.http_status, content={"error": exc.as_dict()})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    where = ".".join(str(p) for p in first.get("loc", []) if p != "body")
    return JSONResponse(status_code=422, content={"error": {
        "code": "INVALID_INPUT", "message": f"{where}: {first.get('msg', 'invalid input')}".strip(": ")}})


@app.get("/api/info")
def info():
    return {"app": "Twiggy", "docs": "/docs", "health": "/api/health", "mcp": "/mcp", "genie": "/",
            "model": config.LLM_MODEL or None}


@app.get("/", include_in_schema=False)
def genie_page():
    """The Genie chat page."""
    return FileResponse(config.ROOT / "genie" / "index.html", media_type="text/html")


# Keep this LAST: it answers every address not handled above (that is how /mcp is served).
app.mount("/", mcp_asgi_app)
