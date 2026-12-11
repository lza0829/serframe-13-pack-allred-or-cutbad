"""FastAPI 层冒烟：口径切换、名册、互证、门禁端点行为正确。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from harness import batch_policy

from app.main import app


@pytest.fixture(autouse=True)
def _isolated_policy(tmp_path, monkeypatch):
    monkeypatch.setattr(batch_policy, "POLICY_FILE", tmp_path / "batch_policy.json")
    yield


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_roster_default_cutbad(client):
    r = client.get("/api/batch/roster")
    assert r.status_code == 200
    data = r.json()
    assert data["policy"] == batch_policy.CUTBAD
    mid = next(d for d in data["details"] if d["sample"] == "two_good_bad_mid")
    assert mid["roster"] == ["job_green_head", "job_green_tail"]


def test_policy_switch_roundtrip(client):
    r = client.post("/api/batch/policy/batch_allred", json={})
    assert r.status_code == 200
    red = r.json()
    mid = next(d for d in red["details"] if d["sample"] == "two_good_bad_mid")
    assert mid["roster"] == []
    assert batch_policy.current_policy() == batch_policy.ALLRED

    r2 = client.post("/api/batch/policy/batch_cutbad", json={})
    mid2 = next(d for d in r2.json()["details"] if d["sample"] == "two_good_bad_mid")
    assert mid2["roster"] == ["job_green_head", "job_green_tail"]


def test_unknown_policy_rejected(client):
    r = client.post("/api/batch/policy/nonsense", json={})
    body = r.json()
    assert body["ok"] is False


def test_crosscheck_aligned(client):
    for rule in batch_policy.POLICIES:
        client.post(f"/api/batch/policy/{rule}", json={})
        r = client.get("/api/batch/crosscheck")
        assert r.status_code == 200
        assert r.json()["ok"] is True


def test_rx_and_parity_pages_carry_batch_claims(client):
    client.post("/api/batch/policy/batch_allred", json={})
    rx = client.get("/api/rxbytes").json()
    assert "batch_table" in rx
    illegal = {
        d["sample"]
        for d in batch_policy.judge_all(batch_policy.ALLRED)
        if d["has_illegal"]
    }
    for row in rx["batch_table"]["rows"]:
        if row[0] in illegal:
            assert row[3] != "过"
