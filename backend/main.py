"""FastAPI application for ClauseGuard HITL."""

from __future__ import annotations

import csv
import html
import io
import json
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from backend.anomaly import detect_contract_anomalies
from backend.database import get_db, init_db
from backend.extractor import extract_fields_from_clauses
from backend.inference import engine_instance
from backend.models import (
    AnalyzeTextRequest,
    AnomalyFinding,
    AnomalyFindingResponse,
    Clause,
    ClauseResponse,
    Contract,
    ContractResponse,
    ContractSummary,
    EscalateClausesRequest,
    ExtractedField,
    ExtractedFieldResponse,
    ModelModeRequest,
    PlaybookRule,
    PlaybookRuleCreateRequest,
    PlaybookRuleResponse,
    PlaybookRuleUpdateRequest,
    SMEQueueItem,
    SMEReviewLog,
    SMEReviewSubmitRequest,
    ThresholdUpdateRequest,
    TopPrediction,
)
from backend.parser import extract_text_from_bytes, split_into_clauses
from backend.seed_data import CATEGORY_META, SAMPLE_CONTRACTS, seed_default_playbook_rules

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="ClauseGuard HITL API",
    description="NDA & Vendor Contract Risk Screener with Human-in-the-Loop Legal SME Review",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _clause_to_response(clause: Clause) -> ClauseResponse:
    try:
        raw_preds = json.loads(clause.top_predictions_json or "[]")
    except json.JSONDecodeError:
        raw_preds = []
    return ClauseResponse(
        id=clause.id,
        contract_id=clause.contract_id,
        clause_index=clause.clause_index,
        heading=clause.heading,
        text=clause.text,
        risk_category=clause.risk_category,
        raw_predicted_level=clause.raw_predicted_level,
        predicted_level=clause.predicted_level,
        confidence=clause.confidence,
        top_predictions=[TopPrediction(**p) for p in raw_preds],
        explanation=clause.explanation,
        fallback_clause=clause.fallback_clause,
        triage_status=clause.triage_status,
        escalated_manually=clause.escalated_manually,
        escalation_reason=clause.escalation_reason,
        sme_verdict=clause.sme_verdict,
        sme_notes=clause.sme_notes,
        sme_redline_text=clause.sme_redline_text,
        final_level=clause.final_level,
        reviewed_at=clause.reviewed_at,
    )


def _load_playbook_map(db: Session) -> Dict[str, PlaybookRule]:
    rules = db.query(PlaybookRule).all()
    if not rules:
        seed_default_playbook_rules(db)
        rules = db.query(PlaybookRule).all()
    return {r.category_name: r for r in rules}


def _rule_to_response(rule: PlaybookRule) -> PlaybookRuleResponse:
    try:
        kws = json.loads(rule.keywords_json or "[]")
    except json.JSONDecodeError:
        kws = []
    return PlaybookRuleResponse(
        id=rule.id,
        category_name=rule.category_name,
        default_level=rule.default_level,
        preferred_position=rule.preferred_position,
        explanation=rule.explanation,
        fallback_clause=rule.fallback_clause,
        max_notice_days=rule.max_notice_days,
        keywords=kws,
        is_active=rule.is_active,
        is_custom=rule.is_custom,
        updated_at=rule.updated_at,
    )


def _contract_to_response(contract: Contract) -> ContractResponse:
    clauses = sorted(contract.clauses, key=lambda c: c.clause_index)
    clause_responses = [_clause_to_response(c) for c in clauses]

    green_count = sum(1 for c in clauses if c.final_level == "Green")
    red_count = sum(1 for c in clauses if c.final_level == "Red")
    amber_count = sum(1 for c in clauses if c.final_level == "Amber")
    pending_sme = sum(1 for c in clauses if c.triage_status == "pending_sme")
    sme_resolved = sum(1 for c in clauses if c.triage_status == "sme_resolved")

    fields = [
        ExtractedFieldResponse(
            id=f.id,
            contract_id=f.contract_id,
            clause_id=f.clause_id,
            field_name=f.field_name,
            extracted_value=f.extracted_value,
            normalized_number=f.normalized_number,
            source_snippet=f.source_snippet,
            confidence=f.confidence,
            verified_by_sme=f.verified_by_sme,
        )
        for f in contract.extracted_fields
    ]
    anomalies = [
        AnomalyFindingResponse(
            id=a.id,
            contract_id=a.contract_id,
            clause_id=a.clause_id,
            anomaly_type=a.anomaly_type,
            severity=a.severity,
            title=a.title,
            description=a.description,
            baseline_stat=a.baseline_stat,
        )
        for a in contract.anomalies
    ]

    return ContractResponse(
        id=contract.id,
        title=contract.title,
        contract_type=contract.contract_type,
        raw_text=contract.raw_text,
        confidence_threshold=contract.confidence_threshold,
        inference_mode=contract.inference_mode,
        created_at=contract.created_at,
        summary=ContractSummary(
            total_clauses=len(clauses),
            auto_approved_green=green_count,
            high_risk_red=red_count,
            escalated_amber=amber_count,
            pending_sme=pending_sme,
            sme_resolved=sme_resolved,
        ),
        clauses=clause_responses,
        extracted_fields=fields,
        anomalies=anomalies,
    )


def _create_analyzed_contract(
    db: Session,
    title: str,
    contract_type: str,
    raw_text: str,
    confidence_threshold: float,
) -> ContractResponse:
    parsed_clauses = split_into_clauses(raw_text)
    if not parsed_clauses:
        raise HTTPException(status_code=400, detail="No valid contract clauses could be parsed.")

    playbook_map = _load_playbook_map(db)

    contract = Contract(
        title=title.strip() or "Uploaded Contract",
        contract_type=contract_type,
        raw_text=raw_text,
        confidence_threshold=confidence_threshold,
        inference_mode=engine_instance.mode,
        is_seed_history=False,
    )
    db.add(contract)
    db.flush()

    created_clauses: List[Clause] = []
    clause_id_by_idx: Dict[int, int] = {}

    for item in parsed_clauses:
        pred = engine_instance.predict_clause(
            item.text,
            confidence_threshold=confidence_threshold,
            playbook_rules=playbook_map,
        )
        if pred.predicted_level == "Amber":
            triage_status = "pending_sme"
            escalation_reason = "low_confidence"
        elif pred.predicted_level == "Red":
            triage_status = "auto_flagged"
            escalation_reason = None
        else:
            triage_status = "auto_approved"
            escalation_reason = None

        clause_row = Clause(
            contract_id=contract.id,
            clause_index=item.clause_index,
            heading=item.heading,
            text=item.text,
            risk_category=pred.risk_category,
            raw_predicted_level=pred.raw_predicted_level,
            predicted_level=pred.predicted_level,
            confidence=pred.confidence,
            top_predictions_json=json.dumps(pred.top_predictions),
            explanation=pred.explanation,
            fallback_clause=pred.fallback_clause,
            triage_status=triage_status,
            escalated_manually=False,
            escalation_reason=escalation_reason,
            final_level=pred.predicted_level,
        )
        db.add(clause_row)
        created_clauses.append(clause_row)

    db.flush()
    for c_row in created_clauses:
        clause_id_by_idx[c_row.clause_index] = c_row.id

    # Extract structured fields (Kira-style)
    extracted_spans = extract_fields_from_clauses(created_clauses)
    extracted_rows: List[ExtractedField] = []
    for span in extracted_spans:
        f_row = ExtractedField(
            contract_id=contract.id,
            clause_id=clause_id_by_idx.get(span.clause_index),
            field_name=span.field_name,
            extracted_value=span.extracted_value,
            normalized_number=span.normalized_number,
            source_snippet=span.source_snippet,
            confidence=span.confidence,
            verified_by_sme=False,
        )
        db.add(f_row)
        extracted_rows.append(f_row)

    # Run portfolio anomaly & playbook breach detection (Luminance-style)
    detected_anomalies = detect_contract_anomalies(
        db=db,
        contract_id=contract.id,
        contract_type=contract_type,
        clauses=created_clauses,
        extracted_fields=extracted_spans,
        playbook_rules=playbook_map,
    )
    for anom in detected_anomalies:
        db.add(
            AnomalyFinding(
                contract_id=contract.id,
                clause_id=clause_id_by_idx.get(anom.clause_index) if anom.clause_index is not None else None,
                anomaly_type=anom.anomaly_type,
                severity=anom.severity,
                title=anom.title,
                description=anom.description,
                baseline_stat=anom.baseline_stat,
            )
        )

    db.commit()
    db.refresh(contract)
    return _contract_to_response(contract)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "model": engine_instance.get_status()}


@app.get("/api/samples")
def list_samples():
    return {"samples": SAMPLE_CONTRACTS}


@app.get("/api/model-status")
def get_model_status():
    return engine_instance.get_status()


@app.post("/api/model-mode")
def switch_model_mode(payload: ModelModeRequest):
    try:
        return engine_instance.set_mode(payload.mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/contracts/analyze", response_model=ContractResponse)
def analyze_contract_text(payload: AnalyzeTextRequest, db: Session = Depends(get_db)):
    return _create_analyzed_contract(
        db=db,
        title=payload.title,
        contract_type=payload.contract_type,
        raw_text=payload.text,
        confidence_threshold=payload.confidence_threshold,
    )


@app.post("/api/contracts/upload", response_model=ContractResponse)
async def upload_contract_file(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    contract_type: str = Form(default="Mutual NDA"),
    confidence_threshold: float = Form(default=0.85),
    db: Session = Depends(get_db),
):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        extracted_text = extract_text_from_bytes(file.filename or "contract.txt", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    doc_title = (title or "").strip() or (file.filename or "Uploaded Contract")
    return _create_analyzed_contract(
        db=db,
        title=doc_title,
        contract_type=contract_type,
        raw_text=extracted_text,
        confidence_threshold=min(0.99, max(0.5, float(confidence_threshold))),
    )


@app.get("/api/contracts", response_model=List[ContractResponse])
def list_contracts(db: Session = Depends(get_db)):
    contracts = (
        db.query(Contract)
        .filter(Contract.is_seed_history == False)  # noqa: E712
        .order_by(Contract.created_at.desc())
        .limit(25)
        .all()
    )
    return [_contract_to_response(c) for c in contracts]


@app.get("/api/contracts/{contract_id}", response_model=ContractResponse)
def get_contract(contract_id: int, db: Session = Depends(get_db)):
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found.")
    return _contract_to_response(contract)


@app.post("/api/contracts/{contract_id}/threshold", response_model=ContractResponse)
def update_contract_threshold(
    contract_id: int,
    payload: ThresholdUpdateRequest,
    db: Session = Depends(get_db),
):
    """Dynamically re-route unresolved clauses using an updated confidence threshold."""
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found.")

    contract.confidence_threshold = payload.confidence_threshold
    playbook_map = _load_playbook_map(db)
    for clause in contract.clauses:
        if clause.triage_status == "sme_resolved" or clause.escalated_manually:
            continue
        rule = playbook_map.get(clause.risk_category)
        base_exp = (
            rule.explanation
            if rule
            else CATEGORY_META.get(clause.risk_category, CATEGORY_META["Standard / Safe"])["explanation"]
        )
        if clause.confidence < payload.confidence_threshold:
            clause.predicted_level = "Amber"
            clause.final_level = "Amber"
            clause.triage_status = "pending_sme"
            clause.escalation_reason = "low_confidence"
            clause.explanation = (
                f"Low AI confidence ({round(clause.confidence * 100, 1)}% < {round(payload.confidence_threshold * 100)}% threshold) "
                f"for '{clause.risk_category}'. Escalated to Legal SME to verify context and edge-case risk. {base_exp}"
            )
        else:
            clause.predicted_level = clause.raw_predicted_level
            clause.final_level = clause.raw_predicted_level
            clause.triage_status = "auto_flagged" if clause.raw_predicted_level == "Red" else "auto_approved"
            clause.escalation_reason = None
            clause.explanation = base_exp

    db.commit()
    db.refresh(contract)
    return _contract_to_response(contract)


@app.post("/api/clauses/escalate", response_model=ContractResponse)
def escalate_clauses_to_sme(payload: EscalateClausesRequest, db: Session = Depends(get_db)):
    clauses = db.query(Clause).filter(Clause.id.in_(payload.clause_ids)).all()
    if not clauses:
        raise HTTPException(status_code=404, detail="No matching clauses found.")

    contract_id = clauses[0].contract_id
    for clause in clauses:
        if clause.triage_status != "sme_resolved":
            clause.triage_status = "pending_sme"
            clause.escalated_manually = True
            clause.escalation_reason = payload.reason or "manual_flag"

    db.commit()
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    return _contract_to_response(contract)


@app.get("/api/sme/queue", response_model=List[SMEQueueItem])
def get_sme_queue(
    status: str = Query(default="pending", pattern="^(pending|resolved|all)$"),
    db: Session = Depends(get_db),
):
    query = db.query(Clause).join(Contract).filter(Contract.is_seed_history == False)  # noqa: E712
    if status == "pending":
        query = query.filter(Clause.triage_status == "pending_sme")
    elif status == "resolved":
        query = query.filter(Clause.triage_status == "sme_resolved")
    else:
        query = query.filter(Clause.triage_status.in_(["pending_sme", "sme_resolved"]))

    clauses = query.order_by(Clause.id.desc()).all()

    items: List[SMEQueueItem] = []
    for clause in clauses:
        siblings = sorted(clause.contract.clauses, key=lambda c: c.clause_index)
        idx_map = {c.clause_index: c.text for c in siblings}
        c_anoms = [
            AnomalyFindingResponse(
                id=a.id,
                contract_id=a.contract_id,
                clause_id=a.clause_id,
                anomaly_type=a.anomaly_type,
                severity=a.severity,
                title=a.title,
                description=a.description,
                baseline_stat=a.baseline_stat,
            )
            for a in clause.contract.anomalies
            if a.clause_id == clause.id
        ]
        c_fields = [
            ExtractedFieldResponse(
                id=f.id,
                contract_id=f.contract_id,
                clause_id=f.clause_id,
                field_name=f.field_name,
                extracted_value=f.extracted_value,
                normalized_number=f.normalized_number,
                source_snippet=f.source_snippet,
                confidence=f.confidence,
                verified_by_sme=f.verified_by_sme,
            )
            for f in clause.contract.extracted_fields
            if f.clause_id == clause.id
        ]
        items.append(
            SMEQueueItem(
                clause=_clause_to_response(clause),
                contract_title=clause.contract.title,
                contract_type=clause.contract.contract_type,
                confidence_threshold=clause.contract.confidence_threshold,
                previous_clause_text=idx_map.get(clause.clause_index - 1),
                next_clause_text=idx_map.get(clause.clause_index + 1),
                clause_anomalies=c_anoms,
                clause_extracted_fields=c_fields,
            )
        )
    return items


@app.post("/api/sme/review/{clause_id}", response_model=ClauseResponse)
def submit_sme_review(
    clause_id: int,
    payload: SMEReviewSubmitRequest,
    db: Session = Depends(get_db),
):
    clause = db.query(Clause).filter(Clause.id == clause_id).first()
    if not clause:
        raise HTTPException(status_code=404, detail="Clause not found.")

    verdict_to_level = {
        "Approve (Safe)": "Green",
        "Reject (High Risk)": "Red",
        "Request Redline": "Amber",
    }
    if payload.verdict not in verdict_to_level:
        raise HTTPException(
            status_code=400,
            detail="Verdict must be 'Approve (Safe)', 'Reject (High Risk)', or 'Request Redline'.",
        )

    ground_truth_level = verdict_to_level[payload.verdict]
    now = datetime.now(timezone.utc)

    # Agreement check:
    # - If AI routed Amber (uncertain), requesting redline or confirming the raw direction counts thoughtfully:
    #   exact level match OR (AI predicted Amber and SME requested Redline, or AI raw direction matched).
    #   To keep the Confusion Matrix crisp and transparent, we compare `ai_predicted_level == sme_ground_truth_level`
    #   for the matrix, and track agreement cleanly on exact match OR raw-level alignment when AI escalated Amber
    #   and SME marked Reject/Approve? Wait: standard academic confusion matrix compares `ai_predicted_level` vs `sme_ground_truth_level`,
    #   so exact match `clause.predicted_level == ground_truth_level` is completely consistent with the confusion matrix diagonal!
    agreed = clause.predicted_level == ground_truth_level

    clause.sme_verdict = payload.verdict
    clause.sme_notes = payload.notes.strip()
    clause.sme_redline_text = payload.redline_text.strip() if payload.redline_text else None
    clause.final_level = ground_truth_level
    clause.triage_status = "sme_resolved"
    clause.reviewed_at = now

    log = SMEReviewLog(
        clause_id=clause.id,
        contract_title=clause.contract.title,
        contract_type=clause.contract.contract_type,
        clause_text=clause.text,
        clause_category=clause.risk_category,
        ai_predicted_level=clause.predicted_level,
        ai_raw_level=clause.raw_predicted_level,
        ai_confidence=clause.confidence,
        escalation_reason=clause.escalation_reason or "low_confidence",
        sme_verdict=payload.verdict,
        sme_ground_truth_level=ground_truth_level,
        sme_notes=clause.sme_notes,
        agreed_with_ai=agreed,
        reviewed_at=now,
    )
    db.add(log)
    db.commit()
    db.refresh(clause)
    return _clause_to_response(clause)


@app.get("/api/evaluation/metrics")
def get_evaluation_metrics(db: Session = Depends(get_db)):
    total_clauses = db.query(Clause).count()
    auto_resolved_clauses = (
        db.query(Clause)
        .filter(Clause.triage_status.in_(["auto_approved", "auto_flagged"]))
        .count()
    )
    pending_sme_count = (
        db.query(Clause)
        .join(Contract)
        .filter(Contract.is_seed_history == False, Clause.triage_status == "pending_sme")  # noqa: E712
        .count()
    )

    logs = db.query(SMEReviewLog).order_by(SMEReviewLog.reviewed_at.desc(), SMEReviewLog.id.desc()).all()
    total_reviews = len(logs)
    agreed_count = sum(1 for row in logs if row.agreed_with_ai)

    automation_rate = round((auto_resolved_clauses / total_clauses) * 100, 1) if total_clauses else 0.0
    agreement_rate = round((agreed_count / total_reviews) * 100, 1) if total_reviews else 0.0

    # 3x3 Confusion Matrix: AI Predicted Level (rows) vs SME Ground Truth Level (cols)
    levels = ["Green", "Amber", "Red"]
    matrix: Dict[str, Dict[str, int]] = {
        ai_lvl: {sme_lvl: 0 for sme_lvl in levels} for ai_lvl in levels
    }
    category_breakdown: Dict[str, Dict[str, int]] = {}
    confidence_sum = 0.0

    for row in logs:
        ai_lvl = row.ai_predicted_level if row.ai_predicted_level in levels else "Amber"
        sme_lvl = row.sme_ground_truth_level if row.sme_ground_truth_level in levels else "Amber"
        matrix[ai_lvl][sme_lvl] += 1
        confidence_sum += float(row.ai_confidence)

        cat = row.clause_category
        if cat not in category_breakdown:
            category_breakdown[cat] = {
                "total_escalations": 0,
                "approved_safe": 0,
                "rejected_high_risk": 0,
                "requested_redline": 0,
            }
        category_breakdown[cat]["total_escalations"] += 1
        if row.sme_verdict == "Approve (Safe)":
            category_breakdown[cat]["approved_safe"] += 1
        elif row.sme_verdict == "Reject (High Risk)":
            category_breakdown[cat]["rejected_high_risk"] += 1
        else:
            category_breakdown[cat]["requested_redline"] += 1

    category_list = [
        {"category": cat, **counts}
        for cat, counts in sorted(
            category_breakdown.items(), key=lambda kv: kv[1]["total_escalations"], reverse=True
        )
    ]

    mean_escalated_confidence = round((confidence_sum / total_reviews) * 100, 1) if total_reviews else 0.0

    return {
        "kpis": {
            "total_clauses_screened": total_clauses,
            "auto_resolved_clauses": auto_resolved_clauses,
            "automation_rate": automation_rate,
            "total_sme_reviews": total_reviews,
            "pending_sme_count": pending_sme_count,
            "ai_sme_agreement_rate": agreement_rate,
            "mean_escalated_confidence": mean_escalated_confidence,
        },
        "confusion_matrix": {
            "labels": levels,
            "matrix": matrix,
        },
        "category_breakdown": category_list,
        "recent_logs": [
            {
                "id": row.id,
                "contract_title": row.contract_title,
                "contract_type": row.contract_type,
                "clause_category": row.clause_category,
                "clause_text": row.clause_text,
                "ai_predicted_level": row.ai_predicted_level,
                "ai_raw_level": row.ai_raw_level,
                "ai_confidence": row.ai_confidence,
                "escalation_reason": row.escalation_reason,
                "sme_verdict": row.sme_verdict,
                "sme_ground_truth_level": row.sme_ground_truth_level,
                "sme_notes": row.sme_notes,
                "agreed_with_ai": row.agreed_with_ai,
                "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
            }
            for row in logs
        ],
    }


@app.get("/api/evaluation/export")
def export_evaluation_csv(db: Session = Depends(get_db)):
    logs = db.query(SMEReviewLog).order_by(SMEReviewLog.id.asc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "review_id",
            "reviewed_at",
            "contract_title",
            "contract_type",
            "clause_category",
            "ai_predicted_level",
            "ai_raw_level",
            "ai_confidence",
            "escalation_reason",
            "sme_verdict",
            "sme_ground_truth_level",
            "agreed_with_ai",
            "sme_notes",
            "clause_text",
        ]
    )
    for row in logs:
        writer.writerow(
            [
                row.id,
                row.reviewed_at.isoformat() if row.reviewed_at else "",
                row.contract_title,
                row.contract_type,
                row.clause_category,
                row.ai_predicted_level,
                row.ai_raw_level,
                round(float(row.ai_confidence), 4),
                row.escalation_reason,
                row.sme_verdict,
                row.sme_ground_truth_level,
                row.agreed_with_ai,
                row.sme_notes,
                row.clause_text,
            ]
        )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="clauseguard_evaluation_log.csv"'},
    )


@app.get("/api/contracts/{contract_id}/report")
def download_contract_report(
    contract_id: int,
    format: str = Query(default="md", pattern="^(md|html)$"),
    db: Session = Depends(get_db),
):
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found.")

    clauses = sorted(contract.clauses, key=lambda c: c.clause_index)
    safe_slug = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in contract.title).strip("_") or "contract"

    if format == "md":
        lines = [
            f"# ClauseGuard HITL — Redline Risk Report",
            "",
            f"- **Contract:** {contract.title}",
            f"- **Contract Type:** {contract.contract_type}",
            f"- **Confidence Threshold:** {round(contract.confidence_threshold * 100)}%",
            f"- **Inference Engine:** {contract.inference_mode}",
            f"- **Screened At:** {contract.created_at.isoformat()}",
            "",
            "## Summary",
            f"- Total Clauses: {len(clauses)}",
            f"- Safe (Green): {sum(1 for c in clauses if c.final_level == 'Green')}",
            f"- High Risk (Red): {sum(1 for c in clauses if c.final_level == 'Red')}",
            f"- Escalated / Needs Redline (Amber): {sum(1 for c in clauses if c.final_level == 'Amber')}",
            "",
            "## Clause-by-Clause Triage & Redlines",
            "",
        ]
        for c in clauses:
            lines.extend(
                [
                    f"### {c.clause_index + 1}. {c.heading or 'Clause'} [{c.final_level}]",
                    f"- **Risk Category:** {c.risk_category}",
                    f"- **AI Prediction:** {c.predicted_level} ({round(c.confidence * 100, 1)}% confidence)",
                    f"- **Triage Status:** {c.triage_status}",
                    f"- **Clause Text:** {c.text}",
                    f"- **Risk Explanation:** {c.explanation}",
                    f"- **Suggested Fallback Clause:** {c.fallback_clause}",
                ]
            )
            if c.sme_verdict:
                lines.append(f"- **Legal SME Verdict:** {c.sme_verdict}")
            if c.sme_notes:
                lines.append(f"- **Legal SME Notes:** {c.sme_notes}")
            if c.sme_redline_text:
                lines.append(f"- **SME Custom Redline:** {c.sme_redline_text}")
            lines.append("")

        return PlainTextResponse(
            content="\n".join(lines),
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}_risk_report.md"'},
        )

    # Standalone HTML report
    badge_colors = {
        "Green": ("#ecfdf5", "#065f46", "#a7f3d0"),
        "Red": ("#fff1f2", "#9f1239", "#fecdd3"),
        "Amber": ("#fffbeb", "#92400e", "#fde68a"),
    }
    cards_html = []
    for c in clauses:
        bg, fg, border = badge_colors.get(c.final_level, badge_colors["Amber"])
        sme_block = ""
        if c.sme_verdict:
            sme_block = (
                f"<p><strong>Legal SME Verdict:</strong> {html.escape(c.sme_verdict)} "
                f"— {html.escape(c.sme_notes or 'No additional notes.')}</p>"
            )
        cards_html.append(
            f"""
            <div class="card" style="border-left: 5px solid {fg};">
              <div class="card-head">
                <strong>{c.clause_index + 1}. {html.escape(c.heading or 'Clause')}</strong>
                <span class="badge" style="background:{bg};color:{fg};border:1px solid {border};">
                  {html.escape(c.final_level)} · {html.escape(c.risk_category)} ({round(c.confidence * 100, 1)}%)
                </span>
              </div>
              <p class="clause-text">{html.escape(c.text)}</p>
              <p><strong>Explanation:</strong> {html.escape(c.explanation)}</p>
              <p><strong>Suggested Fallback:</strong> {html.escape(c.fallback_clause)}</p>
              {sme_block}
            </div>
            """
        )

    report_html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>ClauseGuard Risk Report - {html.escape(contract.title)}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; color: #0f172a; background: #f8fafc; margin: 0; padding: 32px; }}
    .wrap {{ max-width: 920px; margin: 0 auto; background: #fff; padding: 32px; border-radius: 12px; border: 1px solid #e2e8f0; }}
    h1 {{ margin-top: 0; font-size: 24px; }}
    .meta {{ color: #475569; font-size: 14px; margin-bottom: 24px; }}
    .card {{ border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; margin-bottom: 16px; background: #fff; }}
    .card-head {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 10px; }}
    .badge {{ padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
    .clause-text {{ background: #f8fafc; padding: 10px 12px; border-radius: 6px; font-size: 14px; line-height: 1.5; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>ClauseGuard HITL — Redline Risk Report</h1>
    <div class="meta">
      <strong>Contract:</strong> {html.escape(contract.title)} &nbsp;|&nbsp;
      <strong>Type:</strong> {html.escape(contract.contract_type)} &nbsp;|&nbsp;
      <strong>Threshold:</strong> {round(contract.confidence_threshold * 100)}% &nbsp;|&nbsp;
      <strong>Clauses:</strong> {len(clauses)}
    </div>
    {''.join(cards_html)}
  </div>
</body>
</html>"""
    return Response(
        content=report_html,
        media_type="text/html",
        headers={"Content-Disposition": f'attachment; filename="{safe_slug}_risk_report.html"'},
    )


# --- Playbook Studio Endpoints (User-Editable PlaybookRule) ---


@app.get("/api/playbook", response_model=List[PlaybookRuleResponse])
def list_playbook_rules(db: Session = Depends(get_db)):
    rules = db.query(PlaybookRule).order_by(PlaybookRule.is_custom.asc(), PlaybookRule.id.asc()).all()
    if not rules:
        seed_default_playbook_rules(db)
        rules = db.query(PlaybookRule).order_by(PlaybookRule.is_custom.asc(), PlaybookRule.id.asc()).all()
    return [_rule_to_response(r) for r in rules]


@app.post("/api/playbook", response_model=PlaybookRuleResponse)
def create_playbook_rule(payload: PlaybookRuleCreateRequest, db: Session = Depends(get_db)):
    if payload.default_level not in ("Green", "Red"):
        raise HTTPException(status_code=400, detail="default_level must be 'Green' or 'Red'.")
    existing = db.query(PlaybookRule).filter(PlaybookRule.category_name == payload.category_name.strip()).first()
    if existing:
        raise HTTPException(status_code=409, detail="A playbook rule with this category name already exists.")
    rule = PlaybookRule(
        category_name=payload.category_name.strip(),
        default_level=payload.default_level,
        preferred_position=payload.preferred_position.strip(),
        explanation=payload.explanation.strip(),
        fallback_clause=payload.fallback_clause.strip(),
        max_notice_days=payload.max_notice_days,
        keywords_json=json.dumps([k.strip() for k in payload.keywords if k.strip()]),
        is_active=payload.is_active,
        is_custom=True,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return _rule_to_response(rule)


@app.put("/api/playbook/{rule_id}", response_model=PlaybookRuleResponse)
def update_playbook_rule(
    rule_id: int,
    payload: PlaybookRuleUpdateRequest,
    db: Session = Depends(get_db),
):
    rule = db.query(PlaybookRule).filter(PlaybookRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Playbook rule not found.")
    if payload.default_level is not None:
        if payload.default_level not in ("Green", "Red"):
            raise HTTPException(status_code=400, detail="default_level must be 'Green' or 'Red'.")
        rule.default_level = payload.default_level
    if payload.preferred_position is not None:
        rule.preferred_position = payload.preferred_position.strip()
    if payload.explanation is not None:
        rule.explanation = payload.explanation.strip()
    if payload.fallback_clause is not None:
        rule.fallback_clause = payload.fallback_clause.strip()
    if "max_notice_days" in payload.model_fields_set:
        rule.max_notice_days = payload.max_notice_days
    if payload.keywords is not None:
        rule.keywords_json = json.dumps([k.strip() for k in payload.keywords if k.strip()])
    if payload.is_active is not None:
        rule.is_active = payload.is_active
    rule.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rule)
    return _rule_to_response(rule)


@app.delete("/api/playbook/{rule_id}")
def delete_custom_playbook_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = db.query(PlaybookRule).filter(PlaybookRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Playbook rule not found.")
    if not rule.is_custom:
        raise HTTPException(status_code=400, detail="Built-in rules cannot be deleted; disable or edit them instead.")
    db.delete(rule)
    db.commit()
    return {"deleted": True, "id": rule_id}


@app.post("/api/playbook/reset", response_model=List[PlaybookRuleResponse])
def reset_playbook_rules(db: Session = Depends(get_db)):
    seed_default_playbook_rules(db, force_reset=True)
    rules = db.query(PlaybookRule).order_by(PlaybookRule.id.asc()).all()
    return [_rule_to_response(r) for r in rules]


# --- Portfolio Batch Screening, ExtractedFields & Anomaly Endpoints ---


@app.get("/api/portfolio")
def get_portfolio_overview(db: Session = Depends(get_db)):
    contracts = (
        db.query(Contract)
        .filter(Contract.is_seed_history == False)  # noqa: E712
        .order_by(Contract.created_at.desc())
        .all()
    )
    items = []
    all_anomalies = []
    for c in contracts:
        resp = _contract_to_response(c)
        field_map = {f.field_name: f for f in resp.extracted_fields}
        items.append(
            {
                "id": resp.id,
                "title": resp.title,
                "contract_type": resp.contract_type,
                "created_at": resp.created_at.isoformat(),
                "summary": resp.summary.model_dump(),
                "extracted_fields": [f.model_dump() for f in resp.extracted_fields],
                "field_map": {k: v.extracted_value for k, v in field_map.items()},
                "anomaly_count": len(resp.anomalies),
                "high_severity_anomalies": sum(1 for a in resp.anomalies if a.severity == "High"),
                "anomalies": [a.model_dump() for a in resp.anomalies],
            }
        )
        for a in resp.anomalies:
            all_anomalies.append(
                {
                    "contract_id": resp.id,
                    "contract_title": resp.title,
                    **a.model_dump(),
                }
            )

    return {
        "total_contracts": len(items),
        "total_extracted_fields": sum(len(i["extracted_fields"]) for i in items),
        "total_anomalies": len(all_anomalies),
        "contracts": items,
        "anomalies": all_anomalies,
    }


@app.post("/api/portfolio/upload-zip")
async def upload_portfolio_zip(
    file: UploadFile = File(...),
    contract_type: str = Form(default="Vendor MSA"),
    confidence_threshold: float = Form(default=0.85),
    db: Session = Depends(get_db),
):
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded ZIP archive is empty.")
    thresh = min(0.99, max(0.5, float(confidence_threshold)))
    processed: List[Dict[str, object]] = []
    skipped: List[Dict[str, str]] = []

    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="Invalid ZIP archive.") from exc

    with zf:
        members = [m for m in zf.infolist() if not m.is_dir()][:100]
        for member in members:
            name = member.filename
            base = Path(name).name
            if not base or base.startswith(".") or "__MACOSX" in name:
                continue
            if not base.lower().endswith((".pdf", ".docx", ".txt", ".md")):
                skipped.append({"filename": base, "reason": "Unsupported extension"})
                continue
            try:
                content = zf.read(member)
                text = extract_text_from_bytes(base, content)
                if len(text.strip()) < 20:
                    skipped.append({"filename": base, "reason": "Insufficient readable text"})
                    continue
                res = _create_analyzed_contract(
                    db=db,
                    title=base,
                    contract_type=contract_type,
                    raw_text=text,
                    confidence_threshold=thresh,
                )
                processed.append(
                    {
                        "id": res.id,
                        "title": res.title,
                        "clauses": res.summary.total_clauses,
                        "red": res.summary.high_risk_red,
                        "amber": res.summary.escalated_amber,
                        "extracted_fields": len(res.extracted_fields),
                        "anomalies": len(res.anomalies),
                    }
                )
            except Exception as exc:
                skipped.append({"filename": base, "reason": str(exc)})

    return {
        "processed_count": len(processed),
        "skipped_count": len(skipped),
        "processed": processed,
        "skipped": skipped,
    }


@app.post("/api/portfolio/upload-batch")
async def upload_portfolio_batch(
    files: List[UploadFile] = File(...),
    contract_type: str = Form(default="Vendor MSA"),
    confidence_threshold: float = Form(default=0.85),
    db: Session = Depends(get_db),
):
    thresh = min(0.99, max(0.5, float(confidence_threshold)))
    processed: List[Dict[str, object]] = []
    skipped: List[Dict[str, str]] = []
    for f in files[:100]:
        fname = f.filename or "contract.txt"
        try:
            content = await f.read()
            text = extract_text_from_bytes(fname, content)
            res = _create_analyzed_contract(
                db=db,
                title=Path(fname).name,
                contract_type=contract_type,
                raw_text=text,
                confidence_threshold=thresh,
            )
            processed.append(
                {
                    "id": res.id,
                    "title": res.title,
                    "clauses": res.summary.total_clauses,
                    "extracted_fields": len(res.extracted_fields),
                    "anomalies": len(res.anomalies),
                }
            )
        except Exception as exc:
            skipped.append({"filename": fname, "reason": str(exc)})
    return {
        "processed_count": len(processed),
        "skipped_count": len(skipped),
        "processed": processed,
        "skipped": skipped,
    }


@app.post("/api/portfolio/load-demo")
def load_demo_portfolio(db: Session = Depends(get_db)):
    existing_titles = {
        row[0]
        for row in db.query(Contract.title).filter(Contract.is_seed_history == False).all()  # noqa: E712
    }
    created = []
    for sample in SAMPLE_CONTRACTS:
        if sample["title"] in existing_titles:
            continue
        res = _create_analyzed_contract(
            db=db,
            title=sample["title"],
            contract_type=sample["contract_type"],
            raw_text=sample["text"],
            confidence_threshold=0.85,
        )
        created.append({"id": res.id, "title": res.title})
    return {"loaded_count": len(created), "loaded": created}


@app.get("/api/portfolio/export")
def export_portfolio_csv(db: Session = Depends(get_db)):
    contracts = (
        db.query(Contract)
        .filter(Contract.is_seed_history == False)  # noqa: E712
        .order_by(Contract.created_at.desc())
        .all()
    )
    field_columns = [
        "Governing Law",
        "Liability Cap",
        "Renewal Term",
        "Renewal Notice Window",
        "Confidentiality Survival",
        "Payment Terms",
        "Data & AI Training Rights",
        "Indemnification Posture",
    ]
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "contract_id",
            "title",
            "contract_type",
            "total_clauses",
            "green_clauses",
            "red_clauses",
            "amber_clauses",
            "anomaly_count",
            *field_columns,
        ]
    )
    for c in contracts:
        resp = _contract_to_response(c)
        fmap = {f.field_name: f.extracted_value for f in resp.extracted_fields}
        writer.writerow(
            [
                resp.id,
                resp.title,
                resp.contract_type,
                resp.summary.total_clauses,
                resp.summary.auto_approved_green,
                resp.summary.high_risk_red,
                resp.summary.escalated_amber,
                len(resp.anomalies),
                *[fmap.get(col, "") for col in field_columns],
            ]
        )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="clauseguard_portfolio_extraction.csv"'},
    )


@app.post("/api/extracted-fields/{field_id}/verify", response_model=ExtractedFieldResponse)
def verify_extracted_field(field_id: int, db: Session = Depends(get_db)):
    field = db.query(ExtractedField).filter(ExtractedField.id == field_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Extracted field not found.")
    field.verified_by_sme = True
    db.commit()
    db.refresh(field)
    return ExtractedFieldResponse(
        id=field.id,
        contract_id=field.contract_id,
        clause_id=field.clause_id,
        field_name=field.field_name,
        extracted_value=field.extracted_value,
        normalized_number=field.normalized_number,
        source_snippet=field.source_snippet,
        confidence=field.confidence,
        verified_by_sme=field.verified_by_sme,
    )


# --- Frontend SPA Static Serving (Zero CORS / Single Command Run) ---
if (FRONTEND_DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST_DIR / "assets")), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    index_file = FRONTEND_DIST_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return Response(
        content=(
            "<html><body style='font-family:sans-serif;padding:2rem;'>"
            "<h1>ClauseGuard HITL Backend Running</h1>"
            "<p>Frontend build not found at <code>frontend/dist</code>. "
            "Run <code>cd frontend && npm install && npm run build</code> or use Vite dev server.</p>"
            "</body></html>"
        ),
        media_type="text/html",
    )
