import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def test_create_vocabulary_and_add_it_to_a_collection(
    api_client: TestClient, register_and_login
) -> None:
    _, headers = register_and_login()
    collection_response = api_client.post(
        "/api/v1/collections", json={"name": "Travel"}, headers=headers
    )
    assert collection_response.status_code == 201
    collection_id = collection_response.json()["id"]

    vocabulary_response = api_client.post(
        "/api/v1/vocabularies",
        json={
            "word": "serendipity",
            "senses": [{"meaning_vi": "sự tình cờ may mắn", "part_of_speech": "noun"}],
            "collection_ids": [collection_id],
        },
        headers=headers,
    )
    assert vocabulary_response.status_code == 201
    vocabulary = vocabulary_response.json()
    assert vocabulary["status"] == "New"
    assert vocabulary["collection_ids"] == [collection_id]

    collection = api_client.get(f"/api/v1/collections/{collection_id}", headers=headers)
    assert collection.status_code == 200
    assert collection.json()["word_count"] == 1
