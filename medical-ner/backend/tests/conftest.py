import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

# Settings require these; unit tests never touch a real database.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:1/test")
os.environ.setdefault("SECRET_KEY", "unit-test-secret-key-that-is-long-enough-123")

collect_ignore = ["smoke_api.py"]  # needs a running server; run it directly
