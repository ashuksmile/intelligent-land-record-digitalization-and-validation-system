from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

SAMPLE_IMAGE = Path("data/synthetic/samples/chain_0002_02_mutation/image.png")


def test_api_end_to_end_upload_review_query_metrics() -> None:
    """Verify JWT roles, upload, job status, SSE stream, review, query, and metrics."""
    client = TestClient(app)

    # Issue citizen token (cannot access reviewer queue)
    cit_tok = client.post("/api/v1/auth/token", json={"user_id": "cit1", "role": "citizen"}).json()[
        "access_token"
    ]
    rev_tok = client.post(
        "/api/v1/auth/token", json={"user_id": "rev1", "role": "reviewer"}
    ).json()["access_token"]

    forbidden = client.get(
        "/api/v1/review/queue",
        headers={"Authorization": f"Bearer {cit_tok}"},
    )
    assert forbidden.status_code == 403

    # Upload synthetic scan
    with SAMPLE_IMAGE.open("rb") as f:
        up = client.post(
            "/api/v1/documents",
            headers={"Authorization": f"Bearer {cit_tok}"},
            files={"file": ("mutation.png", f, "image/png")},
        )
    assert up.status_code == 200
    job_id = up.json()["job_id"]

    job_res = client.get(
        f"/api/v1/jobs/{job_id}",
        headers={"Authorization": f"Bearer {cit_tok}"},
    )
    assert job_res.status_code == 200
    job_data = job_res.json()
    assert job_data["record_id"] is not None

    sse = client.get(f"/api/v1/jobs/{job_id}/stream")
    assert sse.status_code == 200
    assert "data:" in sse.text

    rec_res = client.get(
        f"/api/v1/records/{job_data['record_id']}",
        headers={"Authorization": f"Bearer {cit_tok}"},
    )
    assert rec_res.status_code == 200
    assert len(rec_res.json()["audit_trail"]) >= 2

    # Reviewer queue & correction -> Learning Agent
    q_res = client.get(
        "/api/v1/review/queue",
        headers={"Authorization": f"Bearer {rev_tok}"},
    )
    assert q_res.status_code == 200
    tasks = q_res.json()
    if tasks:
        task_id = tasks[0]["task_id"]
        sub = client.post(
            f"/api/v1/review/{task_id}",
            headers={"Authorization": f"Bearer {rev_tok}"},
            json={
                "decision": "correct",
                "corrections": {"village": "Rampura Kalan"},
                "failure_tag": "ocr_script_correction",
            },
        )
        assert sub.status_code == 200
        assert sub.json()["learned_examples_added"] == 1

    # Query Agent & Metrics
    qry = client.post(
        "/api/v1/query",
        headers={"Authorization": f"Bearer {cit_tok}"},
        json={"question": "What is the mutation procedure and area?"},
    )
    assert qry.status_code == 200
    assert "not legal advice" in qry.json()["disclaimer"].lower()

    metrics = client.get("/api/v1/metrics")
    assert metrics.status_code == 200
    assert metrics.json()["total_jobs"] >= 1
