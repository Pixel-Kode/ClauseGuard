"""Dataset preparation & taxonomy mapping for ContractNLI (607 NDAs) and CUAD (510 contracts).

Usage:
    python ml/dataset_prep.py --output_dir ml/data/processed --source all
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Dict, List, Tuple

from backend.seed_data import CATEGORY_META, TRAINING_EXAMPLES

LABELS: List[str] = list(CATEGORY_META.keys())
LABEL2ID: Dict[str, int] = {label: idx for idx, label in enumerate(LABELS)}
ID2LABEL: Dict[int, str] = {idx: label for idx, label in enumerate(LABELS)}

# Mapping from ContractNLI hypothesis identifiers / text patterns to ClauseGuard taxonomy
CONTRACTNLI_MAP: Dict[str, str] = {
    "nda-1": "Confidentiality Scope",
    "nda-2": "Confidentiality Scope",
    "nda-3": "Confidentiality Scope",
    "nda-4": "Confidentiality Scope",
    "nda-5": "Confidentiality Scope",
    "nda-6": "Confidentiality Scope",
    "nda-7": "Confidentiality Scope",
    "nda-8": "Confidentiality Scope",
    "nda-10": "Perpetual Data License",
    "nda-11": "IP Ownership & Assignment",
    "nda-12": "Confidentiality Scope",
    "nda-13": "Confidentiality Scope",
    "nda-15": "Non-Compete / Exclusivity",
    "nda-16": "Governing Law & Venue",
    "nda-17": "Confidentiality Scope",
}

# Mapping from CUAD's 41 clause categories to ClauseGuard's 9 risk categories
CUAD_TO_CLAUSEGUARD: Dict[str, str] = {
    "Uncapped Liability": "Uncapped Liability",
    "Cap On Liability": "Standard / Safe",
    "Liquidated Damages": "Uncapped Liability",
    "Indemnification": "One-Sided Indemnification",
    "Non-Compete": "Non-Compete / Exclusivity",
    "Exclusivity": "Non-Compete / Exclusivity",
    "No-Solicit Of Employees": "Non-Compete / Exclusivity",
    "No-Solicit Of Customers": "Non-Compete / Exclusivity",
    "Renewal Term": "Auto-Renewal",
    "Notice Period To Terminate Renewal": "Auto-Renewal",
    "Post-Termination Services": "Standard / Safe",
    "Termination For Convenience": "Standard / Safe",
    "IP Ownership Assignment": "IP Ownership & Assignment",
    "Joint IP Ownership": "IP Ownership & Assignment",
    "License Grant": "Perpetual Data License",
    "Irrevocable Or Perpetual License": "Perpetual Data License",
    "Non-Transferable License": "Standard / Safe",
    "Governing Law": "Governing Law & Venue",
    "Dispute Resolution": "Governing Law & Venue",
    "Confidentiality": "Confidentiality Scope",
}


def load_cuad_and_contractnli(
    source: str = "all",
    max_samples_per_dataset: int = 2500,
    seed: int = 42,
) -> List[Dict[str, object]]:
    """Load ContractNLI & CUAD from Hugging Face Datasets, falling back cleanly to seed corpus."""
    records: List[Dict[str, object]] = []
    rng = random.Random(seed)

    if source in ("contractnli", "all"):
        try:
            from datasets import load_dataset

            print("[dataset_prep] Attempting to load ContractNLI from Hugging Face Hub...")
            ds = load_dataset("kiddothe2b/contract-nli", split="train")
            count = 0
            for row in ds:
                premise = (row.get("premise") or "").strip()
                hyp_id = str(row.get("hypothesis_id") or "").lower()
                label = row.get("label")
                if not premise or len(premise) < 35:
                    continue
                # Keep Entailment (0) or Contradiction (1) spans mapped to ClauseGuard labels
                if label not in (0, 1):
                    continue
                mapped_cat = CONTRACTNLI_MAP.get(hyp_id, "Confidentiality Scope")
                if label == 1 and mapped_cat == "Confidentiality Scope":
                    mapped_cat = "Standard / Safe"
                records.append({"text": premise[:1400], "label": mapped_cat, "source": "contractnli"})
                count += 1
                if count >= max_samples_per_dataset:
                    break
            print(f"[dataset_prep] Loaded {count} ContractNLI clause spans.")
        except Exception as exc:
            print(f"[dataset_prep] ContractNLI unavailable offline ({exc}); skipping HF download.")

    if source in ("cuad", "all"):
        try:
            from datasets import load_dataset

            print("[dataset_prep] Attempting to load CUAD from Hugging Face Hub...")
            ds = load_dataset("theatticusproject/cuad", split="train")
            count = 0
            for row in ds:
                question = str(row.get("question") or "")
                answers = row.get("answers") or {}
                texts = answers.get("text") or []
                if not texts:
                    continue
                matched_cat = None
                for cuad_key, cg_cat in CUAD_TO_CLAUSEGUARD.items():
                    if cuad_key.lower() in question.lower():
                        matched_cat = cg_cat
                        break
                if not matched_cat:
                    continue
                for span in texts:
                    clean_span = span.strip()
                    if len(clean_span) >= 35:
                        records.append(
                            {"text": clean_span[:1400], "label": matched_cat, "source": "cuad"}
                        )
                        count += 1
                        if count >= max_samples_per_dataset:
                            break
                if count >= max_samples_per_dataset:
                    break
            print(f"[dataset_prep] Loaded {count} CUAD clause spans.")
        except Exception as exc:
            print(f"[dataset_prep] CUAD unavailable offline ({exc}); skipping HF download.")

    # Always include curated seed patterns (augmented slightly if HF datasets are offline)
    for text, category, _ in TRAINING_EXAMPLES:
        records.append({"text": text, "label": category, "source": "clauseguard_seed"})

    rng.shuffle(records)
    return records


def build_splits(
    records: List[Dict[str, object]],
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
) -> Tuple[List[Dict[str, object]], List[Dict[str, object]], List[Dict[str, object]]]:
    """Create stratified-by-label train / validation / test splits."""
    rng = random.Random(seed)
    by_label: Dict[str, List[Dict[str, object]]] = {lbl: [] for lbl in LABELS}
    for rec in records:
        lbl = str(rec["label"])
        if lbl in by_label:
            by_label[lbl].append({"text": rec["text"], "label": lbl, "label_id": LABEL2ID[lbl]})

    train, val, test = [], [], []
    for lbl, items in by_label.items():
        rng.shuffle(items)
        n = len(items)
        if n < 3:
            train.extend(items)
            continue
        n_test = max(1, int(round(n * test_ratio)))
        n_val = max(1, int(round(n * val_ratio)))
        if n_test + n_val >= n:
            n_test = 1
            n_val = 1
        test.extend(items[:n_test])
        val.extend(items[n_test : n_test + n_val])
        train.extend(items[n_test + n_val :])

    rng.shuffle(train)
    rng.shuffle(val)
    rng.shuffle(test)
    return train, val, test


def save_splits(output_dir: Path, source: str = "all", max_samples: int = 2500) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    records = load_cuad_and_contractnli(source=source, max_samples_per_dataset=max_samples)
    train, val, test = build_splits(records)

    for split_name, split_rows in [("train", train), ("val", val), ("test", test)]:
        out_path = output_dir / f"{split_name}.jsonl"
        with out_path.open("w", encoding="utf-8") as fh:
            for row in split_rows:
                fh.write(json.dumps(row) + "\n")

    meta = {
        "labels": LABELS,
        "label2id": LABEL2ID,
        "id2label": ID2LABEL,
        "counts": {"train": len(train), "val": len(val), "test": len(test)},
    }
    (output_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[dataset_prep] Saved splits to {output_dir}: {meta['counts']}")
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare ContractNLI & CUAD splits for Legal-BERT.")
    parser.add_argument("--output_dir", type=Path, default=Path("ml/data/processed"))
    parser.add_argument("--source", choices=["all", "contractnli", "cuad", "seed"], default="all")
    parser.add_argument("--max_samples", type=int, default=2500)
    args = parser.parse_args()
    save_splits(args.output_dir, source=args.source, max_samples=args.max_samples)


if __name__ == "__main__":
    main()
