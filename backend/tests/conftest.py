"""Test setup: a fresh throwaway database, no AI keys (deterministic), no cloud storage."""
import os
import sys
import tempfile

_tmp = tempfile.mkdtemp(prefix="partwise-tests-")
os.environ["PARTWISE_DB"] = os.path.join(_tmp, "test.db")
# Empty values win over backend/.env (llm.py only fills variables that are missing).
for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "COHERE_API_KEY", "OPENROUTER_API_KEY", "LLM_API_KEY", "BLOB_READ_WRITE_TOKEN",
          "DEMO_PASSWORD", "TWILIO_ACCOUNT_SID"):
    os.environ[k] = ""
os.environ.pop("VERCEL", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import db, seed  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    """Fresh seeded database for every test."""
    db.reset()
    seed.seed()
    c = TestClient(app)
    yield c


def login(client, username):
    r = client.post("/api/auth/login", json={"username": username, "password": "partwise"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


@pytest.fixture()
def staff(client):
    return {u: login(client, u) for u in ("sneha", "ravi", "asha", "meera", "admin")}
