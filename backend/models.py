"""SQLAlchemy ORM models and Pydantic schemas for ClauseGuard HITL."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, Field
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Contract(Base):
    """Represents an uploaded or pasted NDA / Vendor contract."""

    __tablename__ = "contracts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    contract_type = Column(String(64), nullable=False, default="Mutual NDA")
    raw_text = Column(Text, nullable=False)
    confidence_threshold = Column(Float, nullable=False, default=0.85)
    inference_mode = Column(String(32), nullable=False, default="instant")
    is_seed_history = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    clauses = relationship(
        "Clause",
        back_populates="contract",
        cascade="all, delete-orphan",
        order_by="Clause.clause_index",
    )
    extracted_fields = relationship(
        "ExtractedField",
        back_populates="contract",
        cascade="all, delete-orphan",
        order_by="ExtractedField.id",
    )
    anomalies = relationship(
        "AnomalyFinding",
        back_populates="contract",
        cascade="all, delete-orphan",
        order_by="AnomalyFinding.id",
    )


class Clause(Base):
    """Represents a single parsed clause and its AI/SME triage state."""

    __tablename__ = "clauses"

    id = Column(Integer, primary_key=True, index=True)
    contract_id = Column(Integer, ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    clause_index = Column(Integer, nullable=False)
    heading = Column(String(255), nullable=False, default="")
    text = Column(Text, nullable=False)

    risk_category = Column(String(128), nullable=False)
    raw_predicted_level = Column(String(16), nullable=False)  # Green | Red
    predicted_level = Column(String(16), nullable=False)      # Green | Red | Amber (after threshold)
    confidence = Column(Float, nullable=False)
    top_predictions_json = Column(Text, nullable=False, default="[]")
    explanation = Column(Text, nullable=False, default="")
    fallback_clause = Column(Text, nullable=False, default="")

    triage_status = Column(String(32), nullable=False, default="auto_approved")
    escalated_manually = Column(Boolean, nullable=False, default=False)
    escalation_reason = Column(String(32), nullable=True)

    sme_verdict = Column(String(64), nullable=True)
    sme_notes = Column(Text, nullable=True)
    sme_redline_text = Column(Text, nullable=True)
    final_level = Column(String(16), nullable=False)  # Green | Red | Amber
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    contract = relationship("Contract", back_populates="clauses")


class SMEReviewLog(Base):
    """Audit and evaluation log tracking AI predictions vs. Legal SME ground-truth verdicts."""

    __tablename__ = "sme_review_logs"

    id = Column(Integer, primary_key=True, index=True)
    clause_id = Column(Integer, ForeignKey("clauses.id", ondelete="SET NULL"), nullable=True, index=True)
    contract_title = Column(String(255), nullable=False)
    contract_type = Column(String(64), nullable=False)
    clause_text = Column(Text, nullable=False)
    clause_category = Column(String(128), nullable=False)

    ai_predicted_level = Column(String(16), nullable=False)  # Green | Red | Amber
    ai_raw_level = Column(String(16), nullable=False)        # Green | Red
    ai_confidence = Column(Float, nullable=False)
    escalation_reason = Column(String(32), nullable=False, default="low_confidence")

    sme_verdict = Column(String(64), nullable=False)            # Approve (Safe) | Reject (High Risk) | Request Redline
    sme_ground_truth_level = Column(String(16), nullable=False) # Green | Red | Amber
    sme_notes = Column(Text, nullable=False, default="")
    agreed_with_ai = Column(Boolean, nullable=False)
    reviewed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class PlaybookRule(Base):
    """User-editable corporate legal playbook rule governing clause risk & fallbacks."""

    __tablename__ = "playbook_rules"

    id = Column(Integer, primary_key=True, index=True)
    category_name = Column(String(128), unique=True, nullable=False, index=True)
    default_level = Column(String(16), nullable=False, default="Red")  # Green | Red
    preferred_position = Column(String(255), nullable=False, default="")
    explanation = Column(Text, nullable=False, default="")
    fallback_clause = Column(Text, nullable=False, default="")
    max_notice_days = Column(Integer, nullable=True)  # Optional numeric threshold (e.g. 30 days)
    keywords_json = Column(Text, nullable=False, default="[]")  # Optional custom trigger keywords
    is_active = Column(Boolean, nullable=False, default=True)
    is_custom = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ExtractedField(Base):
    """Kira-style structured legal metadata span extracted from a contract."""

    __tablename__ = "extracted_fields"

    id = Column(Integer, primary_key=True, index=True)
    contract_id = Column(Integer, ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    clause_id = Column(Integer, ForeignKey("clauses.id", ondelete="SET NULL"), nullable=True, index=True)
    field_name = Column(String(128), nullable=False, index=True)
    extracted_value = Column(String(255), nullable=False)
    normalized_number = Column(Float, nullable=True)
    source_snippet = Column(Text, nullable=False, default="")
    confidence = Column(Float, nullable=False, default=0.9)
    verified_by_sme = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    contract = relationship("Contract", back_populates="extracted_fields")


class AnomalyFinding(Base):
    """Luminance-style portfolio anomaly or missing-safeguard finding for a contract."""

    __tablename__ = "anomaly_findings"

    id = Column(Integer, primary_key=True, index=True)
    contract_id = Column(Integer, ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    clause_id = Column(Integer, ForeignKey("clauses.id", ondelete="SET NULL"), nullable=True, index=True)
    anomaly_type = Column(String(64), nullable=False)  # Portfolio Deviation | Missing Safeguard | Playbook Breach | Numeric Outlier
    severity = Column(String(16), nullable=False, default="Medium")  # High | Medium
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    baseline_stat = Column(String(255), nullable=False, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    contract = relationship("Contract", back_populates="anomalies")


# --- Pydantic Schemas ---


class TopPrediction(BaseModel):
    category: str
    risk_level: str
    probability: float


class ClauseResponse(BaseModel):
    id: int
    contract_id: int
    clause_index: int
    heading: str
    text: str
    risk_category: str
    raw_predicted_level: str
    predicted_level: str
    confidence: float
    top_predictions: List[TopPrediction]
    explanation: str
    fallback_clause: str
    triage_status: str
    escalated_manually: bool
    escalation_reason: Optional[str] = None
    sme_verdict: Optional[str] = None
    sme_notes: Optional[str] = None
    sme_redline_text: Optional[str] = None
    final_level: str
    reviewed_at: Optional[datetime] = None


class ContractSummary(BaseModel):
    total_clauses: int
    auto_approved_green: int
    high_risk_red: int
    escalated_amber: int
    pending_sme: int
    sme_resolved: int


class ExtractedFieldResponse(BaseModel):
    id: int
    contract_id: int
    clause_id: Optional[int] = None
    field_name: str
    extracted_value: str
    normalized_number: Optional[float] = None
    source_snippet: str
    confidence: float
    verified_by_sme: bool


class AnomalyFindingResponse(BaseModel):
    id: int
    contract_id: int
    clause_id: Optional[int] = None
    anomaly_type: str
    severity: str
    title: str
    description: str
    baseline_stat: str


class ContractResponse(BaseModel):
    id: int
    title: str
    contract_type: str
    raw_text: str
    confidence_threshold: float
    inference_mode: str
    created_at: datetime
    summary: ContractSummary
    clauses: List[ClauseResponse]
    extracted_fields: List[ExtractedFieldResponse] = []
    anomalies: List[AnomalyFindingResponse] = []


class AnalyzeTextRequest(BaseModel):
    title: str = Field(default="Uploaded Contract", min_length=1, max_length=255)
    contract_type: str = Field(default="Mutual NDA")
    text: str = Field(..., min_length=20)
    confidence_threshold: float = Field(default=0.85, ge=0.5, le=0.99)


class ThresholdUpdateRequest(BaseModel):
    confidence_threshold: float = Field(ge=0.5, le=0.99)


class EscalateClausesRequest(BaseModel):
    clause_ids: List[int] = Field(..., min_length=1)
    reason: str = Field(default="manual_flag")


class SMEReviewSubmitRequest(BaseModel):
    verdict: str  # "Approve (Safe)" | "Reject (High Risk)" | "Request Redline"
    notes: str = Field(default="")
    redline_text: Optional[str] = Field(default=None)


class SMEQueueItem(BaseModel):
    clause: ClauseResponse
    contract_title: str
    contract_type: str
    confidence_threshold: float
    previous_clause_text: Optional[str] = None
    next_clause_text: Optional[str] = None
    clause_anomalies: List[AnomalyFindingResponse] = []
    clause_extracted_fields: List[ExtractedFieldResponse] = []


class ModelModeRequest(BaseModel):
    mode: str  # "instant" | "legalbert"


class PlaybookRuleResponse(BaseModel):
    id: int
    category_name: str
    default_level: str
    preferred_position: str
    explanation: str
    fallback_clause: str
    max_notice_days: Optional[int] = None
    keywords: List[str] = []
    is_active: bool
    is_custom: bool
    updated_at: datetime


class PlaybookRuleCreateRequest(BaseModel):
    category_name: str = Field(..., min_length=2, max_length=128)
    default_level: str = Field(default="Red")
    preferred_position: str = Field(default="")
    explanation: str = Field(..., min_length=5)
    fallback_clause: str = Field(..., min_length=5)
    max_notice_days: Optional[int] = Field(default=None, ge=1, le=365)
    keywords: List[str] = Field(default_factory=list)
    is_active: bool = True


class PlaybookRuleUpdateRequest(BaseModel):
    default_level: Optional[str] = None
    preferred_position: Optional[str] = None
    explanation: Optional[str] = None
    fallback_clause: Optional[str] = None
    max_notice_days: Optional[int] = Field(default=None, ge=1, le=365)
    keywords: Optional[List[str]] = None
    is_active: Optional[bool] = None
