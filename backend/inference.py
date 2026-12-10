"""Dual-mode clause risk inference engine (Instant calibrated classifier + Legal-BERT)."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from backend.seed_data import CATEGORY_META, TRAINING_EXAMPLES

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CHECKPOINT_DIR = BASE_DIR / "ml" / "checkpoints" / "legalbert_clauseguard"

# Hedging or mixed-signal legal terms that reduce classifier certainty and warrant SME inspection
AMBIGUITY_PATTERNS = [
    re.compile(r"\bcontextual interpretation\b", re.I),
    re.compile(r"\bunaided memory\b", re.I),
    re.compile(r"\bresiduals?\b", re.I),
    re.compile(r"\bunspecified\b", re.I),
    re.compile(r"\breasonable commercial discretion\b", re.I),
    re.compile(r"\bloosely subject to\b", re.I),
    re.compile(r"\bwithout obligation to notify\b", re.I),
    re.compile(r"\bstatistical reconciliation\b", re.I),
    re.compile(r"\bcommercial feasibility\b|\btechnical feasibility\b", re.I),
    re.compile(r"\bcaching\b|\bbenchmarking\b|\btelemetry\b", re.I),
    re.compile(r"\barchival retention\b", re.I),
    re.compile(r"\bunless\s+(?:disclosing|customer)\s+party\s+submits\b", re.I),
]


@dataclass
class ClausePrediction:
    risk_category: str
    raw_predicted_level: str  # Green | Red
    predicted_level: str      # Green | Red | Amber (after threshold gating)
    confidence: float
    top_predictions: List[Dict[str, object]]
    explanation: str
    fallback_clause: str


def _softmax_with_temperature(logits: np.ndarray, temperature: float) -> np.ndarray:
    scaled = logits / max(temperature, 1e-3)
    shifted = scaled - np.max(scaled)
    exps = np.exp(shifted)
    return exps / np.sum(exps)


class DualModeInferenceEngine:
    """Calibrated clause risk classifier supporting Instant TF-IDF+LogReg and Legal-BERT."""

    def __init__(self, checkpoint_dir: Optional[Path] = None) -> None:
        self.checkpoint_dir = checkpoint_dir or Path(
            os.environ.get("CLAUSEGUARD_CHECKPOINT_DIR", str(DEFAULT_CHECKPOINT_DIR))
        )
        self.mode: str = os.environ.get("CLAUSEGUARD_MODEL_MODE", "instant").lower()
        if self.mode not in ("instant", "legalbert"):
            self.mode = "instant"

        # Instant mode state
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._clf: Optional[LogisticRegression] = None
        self._classes: List[str] = []
        self._instant_temperature: float = 0.36

        # Legal-BERT mode state
        self._bert_tokenizer = None
        self._bert_model = None
        self._bert_labels: List[str] = []
        self._bert_temperature: float = 1.0

        self._fit_instant_model()
        if self.mode == "legalbert":
            if not self._try_load_legalbert():
                self.mode = "instant"

    def _fit_instant_model(self) -> None:
        texts = [ex[0] for ex in TRAINING_EXAMPLES]
        labels = [ex[1] for ex in TRAINING_EXAMPLES]

        self._vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True,
            max_features=8000,
            stop_words="english",
        )
        X = self._vectorizer.fit_transform(texts)
        self._clf = LogisticRegression(
            C=7.5,
            max_iter=1000,
            class_weight="balanced",
            random_state=42,
        )
        self._clf.fit(X, labels)
        self._classes = list(self._clf.classes_)

    def is_legalbert_available(self) -> bool:
        config_file = self.checkpoint_dir / "config.json"
        weights_bin = self.checkpoint_dir / "pytorch_model.bin"
        weights_safe = self.checkpoint_dir / "model.safetensors"
        return config_file.exists() and (weights_bin.exists() or weights_safe.exists())

    def _try_load_legalbert(self) -> bool:
        if not self.is_legalbert_available():
            return False
        try:
            import torch  # noqa: F401
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            self._bert_tokenizer = AutoTokenizer.from_pretrained(str(self.checkpoint_dir))
            self._bert_model = AutoModelForSequenceClassification.from_pretrained(
                str(self.checkpoint_dir)
            )
            self._bert_model.eval()

            temp_path = self.checkpoint_dir / "temperature.json"
            if temp_path.exists():
                payload = json.loads(temp_path.read_text(encoding="utf-8"))
                self._bert_temperature = float(payload.get("temperature", 1.0))
                self._bert_labels = payload.get("labels", [])
            if not self._bert_labels:
                id2label = getattr(self._bert_model.config, "id2label", {})
                self._bert_labels = [id2label[i] for i in sorted(id2label.keys())]
            return True
        except Exception:
            return False

    def set_mode(self, mode: str) -> Dict[str, object]:
        normalized = mode.strip().lower()
        if normalized not in ("instant", "legalbert"):
            raise ValueError("Mode must be 'instant' or 'legalbert'.")
        if normalized == "legalbert":
            if not self._try_load_legalbert():
                raise RuntimeError(
                    "Fine-tuned Legal-BERT weights not found at "
                    f"{self.checkpoint_dir}. Run `python ml/train_model.py` first."
                )
        self.mode = normalized
        return self.get_status()

    def get_status(self) -> Dict[str, object]:
        return {
            "active_mode": self.mode,
            "active_model_name": (
                "nlpaueb/legal-bert-base-uncased (Fine-Tuned + Temp Scaled)"
                if self.mode == "legalbert"
                else "ClauseGuard Hybrid TF-IDF + Calibrated LogReg (CUAD/ContractNLI Seed)"
            ),
            "legalbert_available": self.is_legalbert_available(),
            "checkpoint_dir": str(self.checkpoint_dir),
            "categories": list(CATEGORY_META.keys()),
        }

    def _predict_instant_probs(self, text: str) -> Dict[str, float]:
        assert self._vectorizer is not None and self._clf is not None
        vec = self._vectorizer.transform([text])
        logits = self._clf.decision_function(vec)[0]
        probs = _softmax_with_temperature(logits, self._instant_temperature)
        prob_map = {cls: float(p) for cls, p in zip(self._classes, probs)}

        # Check ambiguity / mixed risk markers to ensure realistic calibration on grey-area text
        ambiguity_hits = sum(1 for pat in AMBIGUITY_PATTERNS if pat.search(text))
        has_risk_and_safe = (
            bool(re.search(r"\b(unlimited|perpetual|exclusive|indemnif|auto.?renew)\b", text, re.I))
            and bool(re.search(r"\b(except|provided|reasonable|mutual|indirect|archival)\b", text, re.I))
        )

        if ambiguity_hits > 0 or (has_risk_and_safe and max(prob_map.values()) < 0.94):
            # Dampen overconfidence via temperature smoothing so ambiguous clauses route to Amber (< 0.85)
            damping_temp = 1.0 + (0.45 * min(ambiguity_hits, 3)) + (0.25 if has_risk_and_safe else 0.0)
            smoothed = _softmax_with_temperature(logits, self._instant_temperature * damping_temp)
            prob_map = {cls: float(p) for cls, p in zip(self._classes, smoothed)}
            # Cap extreme confidence when explicit ambiguity markers are present
            top_cls = max(prob_map, key=prob_map.get)
            if ambiguity_hits >= 1 and prob_map[top_cls] >= 0.84:
                excess = prob_map[top_cls] - 0.76
                prob_map[top_cls] = 0.76
                other_keys = [k for k in prob_map if k != top_cls]
                share = excess / max(1, len(other_keys))
                for k in other_keys:
                    prob_map[k] += share

        return prob_map

    def _predict_legalbert_probs(self, text: str) -> Dict[str, float]:
        import torch

        inputs = self._bert_tokenizer(
            text,
            truncation=True,
            max_length=512,
            padding=True,
            return_tensors="pt",
        )
        with torch.no_grad():
            outputs = self._bert_model(**inputs)
            logits = outputs.logits[0].cpu().numpy()
        probs = _softmax_with_temperature(logits, self._bert_temperature)
        return {label: float(p) for label, p in zip(self._bert_labels, probs)}

    def predict_clause(
        self,
        text: str,
        confidence_threshold: float = 0.85,
        playbook_rules: Optional[Dict[str, object]] = None,
    ) -> ClausePrediction:
        """Predict risk category, calibrated confidence, and HITL routing for a single clause."""
        if self.mode == "legalbert" and self._bert_model is not None:
            prob_map = self._predict_legalbert_probs(text)
        else:
            prob_map = self._predict_instant_probs(text)

        sorted_preds = sorted(prob_map.items(), key=lambda kv: kv[1], reverse=True)
        top_category, top_prob = sorted_preds[0]
        confidence = round(float(top_prob), 4)

        # Check custom user-created PlaybookRules (keyword matching) if present
        text_lower = text.lower()
        matched_custom_rule = None
        if playbook_rules:
            for rule in playbook_rules.values():
                if not getattr(rule, "is_active", True):
                    continue
                if getattr(rule, "is_custom", False):
                    try:
                        kws = json.loads(getattr(rule, "keywords_json", "[]") or "[]")
                    except json.JSONDecodeError:
                        kws = []
                    hits = sum(1 for kw in kws if kw.strip() and kw.strip().lower() in text_lower)
                    if hits >= 1:
                        matched_custom_rule = rule
                        top_category = rule.category_name
                        confidence = round(min(0.94, 0.82 + 0.05 * hits), 4)
                        break

        meta = CATEGORY_META.get(top_category, CATEGORY_META["Standard / Safe"])
        active_rule = matched_custom_rule or (playbook_rules.get(top_category) if playbook_rules else None)

        if active_rule is not None and getattr(active_rule, "is_active", True):
            raw_level = str(getattr(active_rule, "default_level", meta["default_level"]))
            base_explanation = str(getattr(active_rule, "explanation", meta["explanation"]))
            fallback_text = str(getattr(active_rule, "fallback_clause", meta["fallback"]))
        else:
            raw_level = meta["default_level"]
            base_explanation = meta["explanation"]
            fallback_text = meta["fallback"]

        # HITL Confidence Gate: route uncertain predictions (< threshold) to Amber
        predicted_level = raw_level if confidence >= confidence_threshold else "Amber"

        top_predictions = [
            {
                "category": cat,
                "risk_level": (
                    str(getattr(playbook_rules[cat], "default_level"))
                    if playbook_rules and cat in playbook_rules
                    else CATEGORY_META.get(cat, CATEGORY_META["Standard / Safe"])["default_level"]
                ),
                "probability": round(float(prob), 4),
            }
            for cat, prob in sorted_preds[:3]
        ]

        explanation = base_explanation
        if predicted_level == "Amber":
            explanation = (
                f"Low AI confidence ({round(confidence * 100, 1)}% < {round(confidence_threshold * 100)}% threshold) "
                f"for '{top_category}'. Escalated to Legal SME to verify context and edge-case risk. {base_explanation}"
            )

        return ClausePrediction(
            risk_category=top_category,
            raw_predicted_level=raw_level,
            predicted_level=predicted_level,
            confidence=confidence,
            top_predictions=top_predictions,
            explanation=explanation,
            fallback_clause=fallback_text,
        )


# Singleton instance used across FastAPI endpoints
engine_instance = DualModeInferenceEngine()
