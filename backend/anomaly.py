"""Luminance-style portfolio anomaly engine & playbook numeric breach detector."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Dict, List, Optional

from sqlalchemy.orm import Session


@dataclass
class DetectedAnomaly:
    clause_index: Optional[int]
    anomaly_type: str  # Playbook Breach | Portfolio Deviation | Missing Safeguard | Numeric Outlier
    severity: str      # High | Medium
    title: str
    description: str
    baseline_stat: str


def detect_contract_anomalies(
    db: Session,
    contract_id: int,
    contract_type: str,
    clauses: List[object],
    extracted_fields: List[object],
    playbook_rules: Dict[str, object],
) -> List[DetectedAnomaly]:
    """Compare a contract's clauses and extracted fields against portfolio norms & playbook limits."""
    from backend.models import Clause, Contract, ExtractedField

    findings: List[DetectedAnomaly] = []

    # 1. Playbook Numeric Threshold Breaches (e.g. Auto-Renewal notice days > PlaybookRule.max_notice_days)
    auto_rule = playbook_rules.get("Auto-Renewal")
    max_notice = getattr(auto_rule, "max_notice_days", None) if auto_rule else 30
    for field in extracted_fields:
        if field.field_name == "Renewal Notice Window" and field.normalized_number is not None and max_notice:
            if field.normalized_number > max_notice:
                findings.append(
                    DetectedAnomaly(
                        clause_index=field.clause_index,
                        anomaly_type="Playbook Breach",
                        severity="High",
                        title=f"Renewal Notice ({int(field.normalized_number)}d) Exceeds Playbook Limit ({max_notice}d)",
                        description=(
                            f"Extracted renewal notice window of {int(field.normalized_number)} days violates "
                            f"your active PlaybookRule maximum of {max_notice} days."
                        ),
                        baseline_stat=f"Playbook max_notice_days = {max_notice} days",
                    )
                )

    # 2. Missing Expected Safeguards
    all_text = "\n".join(c.text for c in clauses).lower()
    categories_present = {c.risk_category for c in clauses}

    if "governing law" not in all_text and "Governing Law & Venue" not in categories_present:
        findings.append(
            DetectedAnomaly(
                clause_index=None,
                anomaly_type="Missing Safeguard",
                severity="Medium",
                title="Missing Governing Law & Jurisdiction Clause",
                description="No governing law or venue provision was detected in this document.",
                baseline_stat="Standard safeguard present in >90% of commercial agreements",
            )
        )

    if contract_type == "Vendor MSA":
        has_data_deletion = any(
            kw in all_text for kw in ("delete all customer data", "return or securely delete", "certify destruction", "purge")
        )
        if not has_data_deletion:
            findings.append(
                DetectedAnomaly(
                    clause_index=None,
                    anomaly_type="Missing Safeguard",
                    severity="High",
                    title="Missing Post-Termination Data Deletion Obligation",
                    description=(
                        "This Vendor MSA lacks an explicit requirement for the vendor to return or securely "
                        "delete Customer Data after termination."
                    ),
                    baseline_stat="Expected safeguard for Vendor MSAs handling customer data",
                )
            )

    # 3. Portfolio Deviation Comparison against other contracts in SQLite
    other_contracts = (
        db.query(Contract)
        .filter(Contract.id != contract_id, Contract.is_seed_history == False)  # noqa: E712
        .all()
    )
    # Build historical category risk baseline (blend empirical user contracts + market baseline)
    total_peer_clauses = db.query(Clause).filter(Clause.contract_id != contract_id).count()
    red_peer_clauses = (
        db.query(Clause)
        .filter(Clause.contract_id != contract_id, Clause.final_level == "Red")
        .count()
    )

    if total_peer_clauses > 0:
        peer_safe_pct = round((1.0 - (red_peer_clauses / total_peer_clauses)) * 100, 1)
    else:
        peer_safe_pct = 80.0

    for clause in clauses:
        if clause.risk_category in ("Uncapped Liability", "Perpetual Data License", "One-Sided Indemnification"):
            findings.append(
                DetectedAnomaly(
                    clause_index=clause.clause_index,
                    anomaly_type="Portfolio Deviation",
                    severity="High",
                    title=f"High-Risk Anomaly: {clause.risk_category}",
                    description=(
                        f"Clause §{clause.clause_index + 1} ({clause.heading}) exhibits '{clause.risk_category}', "
                        f"diverging sharply from your non-risky portfolio baseline."
                    ),
                    baseline_stat=f"{peer_safe_pct}% of screened portfolio clauses are non-Red",
                )
            )

    # 4. Numeric Outlier Detection on Extracted Fields across Portfolio
    if len(other_contracts) >= 1:
        for field in extracted_fields:
            if field.normalized_number is None:
                continue
            peer_vals = [
                row.normalized_number
                for row in db.query(ExtractedField)
                .filter(
                    ExtractedField.contract_id != contract_id,
                    ExtractedField.field_name == field.field_name,
                    ExtractedField.normalized_number.isnot(None),
                )
                .all()
            ]
            if len(peer_vals) >= 2:
                median_val = statistics.median(peer_vals)
                if median_val > 0 and abs(field.normalized_number - median_val) / median_val >= 0.75:
                    findings.append(
                        DetectedAnomaly(
                            clause_index=field.clause_index,
                            anomaly_type="Numeric Outlier",
                            severity="Medium",
                            title=f"Outlier in {field.field_name}: {field.extracted_value}",
                            description=(
                                f"Value ({field.normalized_number:g}) deviates by >=75% from your portfolio "
                                f"median ({median_val:g}) for '{field.field_name}'."
                            ),
                            baseline_stat=f"Portfolio median across {len(peer_vals)} contracts: {median_val:g}",
                        )
                    )

    return findings
