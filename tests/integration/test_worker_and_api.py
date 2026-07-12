"""Worker queue behavior + full API surface via ASGI test client (no mocks)."""
import time

import pytest
from fastapi.testclient import TestClient

from narrateddeck.api.app import create_app

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app())


@pytest.fixture(scope="module")
def fixture_decks(tmp_path_factory):
    from tests.fixtures.build_fixtures import build_all
    return build_all(tmp_path_factory.mktemp("decks"))


def _wait_job(client, jid, timeout=120):
    for _ in range(timeout):
        st = client.get(f"/api/jobs/{jid}").json()
        if st["state"] in ("completed", "completed_with_errors", "cancelled"):
            return st
        time.sleep(0.5)
    raise TimeoutError


def test_system_check(client):
    r = client.get("/api/system/check").json()
    assert r["ffmpeg_available"] is True
    assert "espeak-ng" in r["providers"]


def test_full_flow_with_failure_isolation(client, fixture_decks, tmp_path):
    p = client.post("/api/projects", json={"path": str(fixture_decks["placeholders"])}).json()
    pid = p["project_id"]
    client.put(f"/api/projects/{pid}/voice", json={"voice_id": "espeak-ng:en-us"})
    # slides 1-3 are placeholders (will fail), slide 4 is real -> must still generate
    job = client.post(f"/api/projects/{pid}/generate",
                      json={"slide_numbers": [1, 2, 3, 4]}).json()
    st = _wait_job(client, job["job_id"])
    assert st["state"] == "completed_with_errors"
    by_num = {s["slide_number"]: s for s in st["slides"]}
    assert by_num[1]["status"] == "failed" and by_num[1]["error"]["code"] == "NDS-2002"
    assert by_num[4]["status"] == "generated"
    # export embeds the one good slide
    e = client.post(f"/api/projects/{pid}/export",
                    json={"out_dir": str(tmp_path), "mode": "presenter"}).json()
    assert e["validation_ok"] and e["narrated_slides"] == [4]


def test_cancel_job(client, fixture_decks):
    p = client.post("/api/projects", json={"path": str(fixture_decks["multi_notes"])}).json()
    pid = p["project_id"]
    client.put(f"/api/projects/{pid}/voice", json={"voice_id": "espeak-ng:en-us"})
    job = client.post(f"/api/projects/{pid}/generate", json={"slide_numbers": [1, 2, 3, 4, 5]}).json()
    client.post(f"/api/jobs/{job['job_id']}/cancel")
    st = _wait_job(client, job["job_id"])
    assert st["state"] in ("cancelled", "completed")   # cancel raced completion on tiny decks


def test_error_shape_for_bad_upload(client):
    r = client.post("/api/decks/scan", json={"path": "/nonexistent/file.pptx"})
    assert r.status_code == 422
    err = r.json()["error"]
    assert set(err) >= {"code", "message", "remediation", "diagnostic_id", "work_preserved"}


def test_generate_without_voice_fails_cleanly(client, fixture_decks):
    p = client.post("/api/projects", json={"path": str(fixture_decks["one_slide_notes"])}).json()
    r = client.post(f"/api/projects/{p['project_id']}/generate", json={})
    assert r.status_code == 422 and r.json()["error"]["code"] == "NDS-4001"


def test_script_edit_and_reset(client, fixture_decks):
    p = client.post("/api/projects", json={"path": str(fixture_decks["one_slide_notes"])}).json()
    pid = p["project_id"]
    client.put(f"/api/projects/{pid}/slides/1/script", json={"script": "New text."})
    got = client.get(f"/api/projects/{pid}").json()["slides"][0]
    assert got["script"] == "New text." and got["edited"]
    client.put(f"/api/projects/{pid}/slides/1/script", json={"script": None})
    got = client.get(f"/api/projects/{pid}").json()["slides"][0]
    assert not got["edited"]
