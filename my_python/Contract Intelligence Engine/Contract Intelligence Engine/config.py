"""STEP 1 - Central configuration. Every other module imports from here."""
import os
from dotenv import load_dotenv

load_dotenv()

# ---------- MySQL ----------
MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "contract_engine"),
}
POOL_SIZE = 5

# ---------- Embeddings / retrieval ----------
EMBED_MODEL_NAME = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
TOP_K = 5
DENSE_WEIGHT = 0.75          # hybrid score = 0.75*semantic + 0.25*keyword
CHUNK_MAX_CHARS = 1500       # long clauses are split below this size

# ---------- LLM ----------
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-5-5")
LLM_MAX_TOKENS = 900

# ---------- Auth ----------
BCRYPT_ROUNDS = 12
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 10

# ---------- Upload ----------
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_UPLOAD_MB = 20

# ---------- App ----------
APP_HOST = os.getenv("APP_HOST", "127.0.0.1")
APP_PORT = int(os.getenv("APP_PORT", "7860"))
