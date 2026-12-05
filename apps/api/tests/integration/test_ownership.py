import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def test_vocabulary_is_not_visible_to_another_user(
    api_client: TestClient, register_and_login
) -> None:
    _, owner_headers = register_and_login()
    _, other_headers = register_and_login()
    vocabulary_response = api_client.post(
        "/api/v1/vocabularies", json={"word": "sonder"}, headers=owner_headers
    )
    assert vocabulary_response.status_code == 201

    response = api_client.get(
        f"/api/v1/vocabularies/{vocabulary_response.json()['id']}",
        headers=other_headers,
    )

    assert response.status_code == 404
