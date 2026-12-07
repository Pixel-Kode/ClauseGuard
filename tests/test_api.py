"""End-to-end verification tests for ClauseGuard HITL."""

from __future__ import annotations

import io
import os
import tempfile
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

# Point SQLite to an isolated temporary database for testing
_TEST_DB_DIR = tempfile.mkdtemp(prefix="clauseguard_test_")
os.environ["CLAUSEGUARD_DB_URL"] = f"sqlite:///{(Path(_TEST_DB_DIR) / 'test_clauseguard.db').as_posix()}"

from backend.main import app  # noqa: E402
from backend.parser import extract_text_from_bytes, split_into_clauses  # noqa: E402
from backend.seed_data import SAMPLE_CONTRACTS  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_clause_splitting_and_docx_extraction():
    sample_text = SAMPLE_CONTRACTS[0]["text"]
    clauses = split_into_clauses(sample_text)
    assert len(clauses) == 8
    assert clauses[0].heading.startswith("1. Definitions")
    assert "unlimited and uncapped" in clauses[5].text

    # Build an in-memory DOCX and verify parser extracts clauses cleanly
    doc = Document()
    doc.add_paragraph("1. Confidentiality\nConfidential Information shall be protected with reasonable care.")
    doc.add_paragraph("2. Liability\nCustomer liability shall be unlimited and uncapped for all claims.")
    buf = io.BytesIO()
    doc.save(buf)
    extracted = extract_text_from_bytes("sample.docx", buf.getvalue())
    assert "Confidential Information" in extracted
    assert len(split_into_clauses(extracted)) == 2


def test_health_and_samples_routes(client: TestClient):
    res_health = client.get("/api/health")
    assert res_health.status_code == 200
    assert res_health.json()["status"] == "ok"

    res_samples = client.get("/api/samples")
    assert res_samples.status_code == 200
    samples = res_samples.json()["samples"]
    assert len(samples) == 3

    for route in ["/", "/sme-queue", "/evaluation", "/help"]:
        page = client.get(route)
        assert page.status_code == 200


def test_inference_returns_green_red_and_amber(client: TestClient):
    # Screen Sample 1 (Risky Vendor MSA) -> expect Green, Red, and Amber clauses
    sample1 = SAMPLE_CONTRACTS[0]
    res1 = client.post(
        "/api/contracts/analyze",
        json={
            "title": sample1["title"],
            "contract_type": sample1["contract_type"],
            "text": sample1["text"],
            "confidence_threshold": 0.85,
        },
    )
    assert res1.status_code == 200
    data1 = res1.json()
    levels1 = {c["predicted_level"] for c in data1["clauses"]}
    assert "Green" in levels1
    assert "Red" in levels1
    assert "Amber" in levels1
    for clause in data1["clauses"]:
        assert 0.0 <= clause["confidence"] <= 1.0
        assert len(clause["top_predictions"]) >= 1

    # Also verify Sample 2 and Sample 3 analyze cleanly and include Amber escalation
    for sample in SAMPLE_CONTRACTS[1:]:
        res = client.post(
            "/api/contracts/analyze",
            json={
                "title": sample["title"],
                "contract_type": sample["contract_type"],
                "text": sample["text"],
                "confidence_threshold": 0.85,
            },
        )
        assert res.status_code == 200
        levels = {c["predicted_level"] for c in res.json()["clauses"]}
        assert "Amber" in levels


def test_hitl_sme_escalation_verdict_and_evaluation_metrics(client: TestClient):
    # 1. Capture baseline evaluation metrics (seeded with 15 historical SME reviews)
    baseline = client.get("/api/evaluation/metrics").json()
    initial_reviews = baseline["kpis"]["total_sme_reviews"]
    assert initial_reviews >= 15

    # 2. Analyze Sample 1
    sample1 = SAMPLE_CONTRACTS[0]
    analyze_res = client.post(
        "/api/contracts/analyze",
        json={
            "title": "Test HITL MSA",
            "contract_type": "Vendor MSA",
            "text": sample1["text"],
            "confidence_threshold": 0.85,
        },
    )
    assert analyze_res.status_code == 200
    contract = analyze_res.json()
    contract_id = contract["id"]

    amber_clauses = [c for c in contract["clauses"] if c["predicted_level"] == "Amber"]
    red_clauses = [c for c in contract["clauses"] if c["predicted_level"] == "Red"]
    assert len(amber_clauses) >= 1
    assert len(red_clauses) >= 1

    target_amber = amber_clauses[0]
    target_red = red_clauses[0]

    # 3. Manually escalate a Red clause as well
    esc_res = client.post(
        "/api/clauses/escalate",
        json={"clause_ids": [target_red["id"]], "reason": "manual_flag"},
    )
    assert esc_res.status_code == 200

    # 4. Verify both appear in SME pending queue with context
    queue_res = client.get("/api/sme/queue?status=pending")
    assert queue_res.status_code == 200
    queue_ids = {item["clause"]["id"] for item in queue_res.json()}
    assert target_amber["id"] in queue_ids
    assert target_red["id"] in queue_ids

    # 5. Submit SME verdict on the Amber clause -> Approve (Safe)
    review_res = client.post(
        f"/api/sme/review/{target_amber['id']}",
        json={
            "verdict": "Approve (Safe)",
            "notes": "Transitional assistance language verified as commercially acceptable.",
        },
    )
    assert review_res.status_code == 200
    reviewed_clause = review_res.json()
    assert reviewed_clause["triage_status"] == "sme_resolved"
    assert reviewed_clause["final_level"] == "Green"
    assert reviewed_clause["sme_verdict"] == "Approve (Safe)"

    # 6. Verify Business User's contract endpoint reflects updated clause status
    updated_contract = client.get(f"/api/contracts/{contract_id}").json()
    matched = next(c for c in updated_contract["clauses"] if c["id"] == target_amber["id"])
    assert matched["final_level"] == "Green"
    assert matched["triage_status"] == "sme_resolved"

    # 7. Verify Evaluation Dashboard metrics & CSV export updated accurately
    after_metrics = client.get("/api/evaluation/metrics").json()
    assert after_metrics["kpis"]["total_sme_reviews"] == initial_reviews + 1
    assert after_metrics["kpis"]["automation_rate"] > 0

    csv_res = client.get("/api/evaluation/export")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Test HITL MSA" in csv_res.text

    # 8. Verify Markdown & HTML report downloads
    md_res = client.get(f"/api/contracts/{contract_id}/report?format=md")
    assert md_res.status_code == 200
    assert "ClauseGuard HITL" in md_res.text

    html_res = client.get(f"/api/contracts/{contract_id}/report?format=html")
    assert html_res.status_code == 200
    assert "<html" in html_res.text
