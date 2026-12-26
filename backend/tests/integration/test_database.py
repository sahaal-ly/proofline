import pytest
from fastapi.testclient import TestClient


@pytest.mark.integration
def test_ready_against_real_postgresql(client: TestClient) -> None:
    response = client.get("/api/health/ready")
    assert response.status_code == 200
    assert response.json()["database"] == "reachable"
