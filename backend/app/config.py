"""Settings. Every value can be changed with an environment variable."""
import os
from pathlib import Path

# repo root = folder that contains backend/, data/, genie/ ...
ROOT = Path(__file__).resolve().parents[2]


def _load_env_file() -> None:
    """Read KEY=VALUE lines from <repo>/.env. Real environment variables always win, empty values are skipped."""
    path = ROOT / ".env"
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.split(" #")[0].strip().strip('"').strip("'")
        if value:
            os.environ.setdefault(key.strip(), value)


_load_env_file()
DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'twiggy.db'}")
    # Hosting sites give "postgres://..." but SQLAlchemy wants the driver name too.
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


DATABASE_URL = _database_url()

# How fast the fake delivery clock runs. 30 means 1 real second = 30 "delivery seconds",
# so a 30 minute delivery takes about 1 real minute. Set SIM_SPEED=1 for real time.
SIM_SPEED = float(os.getenv("SIM_SPEED", "30"))
RUN_SIMULATOR = os.getenv("RUN_SIMULATOR", "1") == "1"

# A preview (confirmation id) stops working after this many seconds.
CONFIRMATION_TTL_SECONDS = int(os.getenv("CONFIRMATION_TTL_SECONDS", "300"))

# Orders above this many rupees need a second, extra "yes".
HIGH_VALUE_LIMIT = int(os.getenv("HIGH_VALUE_LIMIT", "2000"))

MAX_QTY_PER_ITEM = int(os.getenv("MAX_QTY_PER_ITEM", "50"))
TOKEN_TTL_DAYS = int(os.getenv("TOKEN_TTL_DAYS", "30"))

# The test-token endpoint is needed by the judges' tests. Turn it off in a real product.
ENABLE_EVAL_TOKEN = os.getenv("ENABLE_EVAL_TOKEN", "1") == "1"

# ---- Genie (the chat agent). Any OpenAI-compatible provider works: Groq, Gemini, OpenRouter, OpenAI...
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "")
# Price per million tokens, only used to estimate cost in the eval report (0 = free tier).
LLM_REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT", "")   # optional: minimal / low / medium / high (Gemini 3 and some others)
LLM_PRICE_IN_PER_M = float(os.getenv("LLM_PRICE_IN_PER_M", "0"))
LLM_PRICE_OUT_PER_M = float(os.getenv("LLM_PRICE_OUT_PER_M", "0"))
GENIE_MAX_STEPS = int(os.getenv("GENIE_MAX_STEPS", "8"))       # tool-call rounds per message
GENIE_MESSAGES_PER_MINUTE = int(os.getenv("GENIE_MESSAGES_PER_MINUTE", "30"))
# Where Genie finds the MCP server. It is this same app, so by default it calls itself.
MCP_URL = os.getenv("MCP_URL") or f"http://127.0.0.1:{os.getenv('PORT', '8000')}/mcp"
