"""Le lanceur de démonstration sert l'API et le cockpit depuis la même adresse."""

from pathlib import Path

from fastapi.testclient import TestClient

from scripts.demo import build_demo_app


def test_demo_serves_api_and_cockpit(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<title>cockpit</title>", encoding="utf-8")
    client = TestClient(build_demo_app(tmp_path, dist), headers={"X-Sentinel-Role": "analyst"})
    assert "cockpit" in client.get("/").text
    assert "cockpit" in client.get("/fiches/FD-1").text
    assert client.get("/api/v1/inconnu").status_code == 404
    situation = client.get("/api/v1/treasury/situation?entity_id=BQ-A").json()
    assert situation["position"]["is_synthetic"] is True
    assert len(situation["projection"]) == 31
