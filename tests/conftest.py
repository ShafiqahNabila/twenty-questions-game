import os
import tempfile

os.environ["TWENTY_NO_DOTENV"] = "1"
os.environ["OPENAI_MODEL"] = "practice"
os.environ["TWENTY_DATA_DIR"] = tempfile.mkdtemp(prefix="twenty-test-")
for name in ("OPENAI_API_KEY", "SMTP_EMAIL", "SMTP_PASSWORD", "SMTP_HOST", "SMTP_PORT"):
    os.environ.pop(name, None)

import pytest

from twenty import accounts, db


@pytest.fixture(autouse=True)
def fresh_database(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("TWENTY_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OPENAI_MODEL", "practice")
    for name in ("OPENAI_API_KEY", "SMTP_EMAIL", "SMTP_PASSWORD", "SMTP_HOST", "SMTP_PORT"):
        monkeypatch.delenv(name, raising=False)
    accounts._fails.clear()
    db.init()
    yield
