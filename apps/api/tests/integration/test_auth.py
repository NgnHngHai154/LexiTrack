import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def test_register_login_and_read_current_user(api_client: TestClient, register_and_login) -> None:
    registered, headers = register_and_login()

    response = api_client.get("/api/v1/users/me", headers=headers)

    assert response.status_code == 200
    assert response.json()["id"] == registered["id"]
