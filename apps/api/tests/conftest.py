import os
import sys
import uuid
from collections.abc import Callable, Iterator
from importlib import import_module
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))
if TEST_DATABASE_URL:
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL


@pytest.fixture(scope="session", autouse=True)
def migrate_test_database() -> None:
    if not TEST_DATABASE_URL:
        return
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "alembic"))
    command.upgrade(config, "head")


@pytest.fixture
def api_client() -> Iterator[TestClient]:
    if not TEST_DATABASE_URL:
        pytest.skip("Set TEST_DATABASE_URL to run database integration tests")
    app = import_module("app.main").app
    with TestClient(app) as client:
        yield client


@pytest.fixture
def register_and_login(
    api_client: TestClient,
) -> Callable[[], tuple[dict[str, Any], dict[str, str]]]:
    def create_account() -> tuple[dict[str, Any], dict[str, str]]:
        email = f"{uuid.uuid4().hex}@example.com"
        registration = api_client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "StrongPass123!", "full_name": "Test User"},
        )
        assert registration.status_code == 201
        login = api_client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "StrongPass123!"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        return registration.json(), {"Authorization": f"Bearer {token}"}

    return create_account
