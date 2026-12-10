"""End-to-end verification tests for ClauseGuard HITL."""

from __future__ import annotations

import io
import os
import tempfile
import zipfile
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

    for route in ["/", "/portfolio", "/playbook", "/sme-queue", "/evaluation", "/help"]:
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


def test_playbook_rules_extracted_fields_anomalies_and_zip_portfolio(client: TestClient):
    # 1. Verify default 9 PlaybookRule entries exist and edit Auto-Renewal max_notice_days
    pb_res = client.get("/api/playbook")
    assert pb_res.status_code == 200
    rules = pb_res.json()
    assert len(rules) >= 9
    auto_rule = next(r for r in rules if r["category_name"] == "Auto-Renewal")
    assert auto_rule["max_notice_days"] == 30

    # Create a custom keyword rule for Sanctions / OFAC
    create_res = client.post(
        "/api/playbook",
        json={
            "category_name": "Export & Sanctions Risk",
            "default_level": "Red",
            "preferred_position": "Mutual compliance with OFAC sanctions.",
            "explanation": "Unilateral sanctions indemnity detected.",
            "fallback_clause": "Both parties shall comply with applicable export laws.",
            "keywords": ["ofac", "sanctions"],
            "is_active": True,
        },
    )
    assert create_res.status_code == 200
    custom_id = create_res.json()["id"]

    # Analyze a contract containing the custom keyword + Sample 1 terms
    custom_text = (
        SAMPLE_CONTRACTS[0]["text"]
        + "\n\n9. Sanctions Compliance\nCustomer bears sole liability for any OFAC sanctions violation."
    )
    analyzed = client.post(
        "/api/contracts/analyze",
        json={
            "title": "Playbook & Anomaly Test MSA",
            "contract_type": "Vendor MSA",
            "text": custom_text,
            "confidence_threshold": 0.85,
        },
    )
    assert analyzed.status_code == 200
    body = analyzed.json()

    # Custom PlaybookRule matched
    categories = {c["risk_category"] for c in body["clauses"]}
    assert "Export & Sanctions Risk" in categories

    # Kira-style ExtractedFields populated
    field_names = {f["field_name"] for f in body["extracted_fields"]}
    assert "Governing Law" in field_names
    assert "Liability Cap" in field_names
    assert "Renewal Notice Window" in field_names

    # Verify ExtractedField endpoint works
    first_field_id = body["extracted_fields"][0]["id"]
    ver_res = client.post(f"/api/extracted-fields/{first_field_id}/verify")
    assert ver_res.status_code == 200
    assert ver_res.json()["verified_by_sme"] is True

    # Luminance-style AnomalyEngine populated (Playbook Breach 90d > 30d + Missing Safeguard + Deviation)
    anomaly_types = {a["anomaly_type"] for a in body["anomalies"]}
    assert "Playbook Breach" in anomaly_types
    assert "Missing Safeguard" in anomaly_types

    # Clean up custom rule and verify reset works
    del_res = client.delete(f"/api/playbook/{custom_id}")
    assert del_res.status_code == 200

    # 2. Test Batch ZIP Portfolio Upload
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("zip_contract_a.txt", SAMPLE_CONTRACTS[1]["text"])
        zf.writestr("zip_contract_b.txt", SAMPLE_CONTRACTS[2]["text"])
    zip_buf.seek(0)

    zip_res = client.post(
        "/api/portfolio/upload-zip",
        files={"file": ("contracts_bundle.zip", zip_buf.getvalue(), "application/zip")},
        data={"contract_type": "Mutual NDA", "confidence_threshold": "0.85"},
    )
    assert zip_res.status_code == 200
    zip_data = zip_res.json()
    assert zip_data["processed_count"] == 2

    # 3. Verify Portfolio overview & CSV export
    port_res = client.get("/api/portfolio")
    assert port_res.status_code == 200
    assert port_res.json()["total_contracts"] >= 3
    assert port_res.json()["total_extracted_fields"] >= 5

    port_csv = client.get("/api/portfolio/export")
    assert port_csv.status_code == 200
    assert "text/csv" in port_csv.headers["content-type"]
    assert "zip_contract_a.txt" in port_csv.text
