"""Fine-tune nlpaueb/legal-bert-base-uncased with post-hoc Temperature Scaling calibration.

Usage:
    python ml/train_model.py --epochs 4 --batch_size 16 --lr 2e-5
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

import numpy as np
import torch
import torch.nn as nn
from scipy.optimize import minimize
from sklearn.metrics import classification_report, f1_score
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_cosine_schedule_with_warmup

from ml.dataset_prep import ID2LABEL, LABEL2ID, LABELS, save_splits

MODEL_NAME = "nlpaueb/legal-bert-base-uncased"
DEFAULT_OUTPUT_DIR = Path("ml/checkpoints/legalbert_clauseguard")


class ClauseDataset(Dataset):
    """Tokenized PyTorch dataset for legal clause classification."""

    def __init__(self, rows: List[Dict[str, object]], tokenizer, max_length: int = 256) -> None:
        self.rows = rows
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        row = self.rows[idx]
        enc = self.tokenizer(
            str(row["text"]),
            truncation=True,
            padding="max_length",
            max_length=self.max_length,
            return_tensors="pt",
        )
        return {
            "input_ids": enc["input_ids"].squeeze(0),
            "attention_mask": enc["attention_mask"].squeeze(0),
            "labels": torch.tensor(int(row["label_id"]), dtype=torch.long),
        }


def load_jsonl(path: Path) -> List[Dict[str, object]]:
    with path.open("r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def collect_logits(model, loader: DataLoader, device: torch.device):
    model.eval()
    all_logits = []
    all_labels = []
    with torch.no_grad():
        for batch in loader:
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            labels = batch["labels"].to(device)
            outputs = model(input_ids=input_ids, attention_mask=attention_mask)
            all_logits.append(outputs.logits.cpu())
            all_labels.append(labels.cpu())
    return torch.cat(all_logits, dim=0), torch.cat(all_labels, dim=0)


def fit_temperature_scaling(val_logits: torch.Tensor, val_labels: torch.Tensor) -> float:
    """Optimize scalar temperature T > 0 on validation logits by minimizing NLL."""
    criterion = nn.CrossEntropyLoss()
    logits_np = val_logits.numpy()
    labels_t = val_labels.long()

    def nll_loss(t_arr: np.ndarray) -> float:
        temp = float(max(t_arr[0], 0.05))
        scaled = torch.tensor(logits_np / temp, dtype=torch.float32)
        return float(criterion(scaled, labels_t).item())

    res = minimize(nll_loss, x0=np.array([1.0]), bounds=[(0.1, 5.0)], method="L-BFGS-B")
    return round(float(res.x[0]), 4)


def compute_ece(probs: np.ndarray, labels: np.ndarray, n_bins: int = 10) -> float:
    """Compute Expected Calibration Error (ECE) across confidence bins."""
    confidences = np.max(probs, axis=1)
    predictions = np.argmax(probs, axis=1)
    accuracies = (predictions == labels).astype(float)
    bin_edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for b in range(n_bins):
        mask = (confidences > bin_edges[b]) & (confidences <= bin_edges[b + 1])
        if np.any(mask):
            ece += (np.sum(mask) / len(labels)) * abs(
                float(np.mean(accuracies[mask])) - float(np.mean(confidences[mask]))
            )
    return round(float(ece), 4)


def train(args: argparse.Namespace) -> None:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[train_model] Using device: {device}")

    data_dir = args.data_dir
    if not (data_dir / "train.jsonl").exists():
        save_splits(data_dir, source=args.source, max_samples=args.max_samples)

    train_rows = load_jsonl(data_dir / "train.jsonl")
    val_rows = load_jsonl(data_dir / "val.jsonl")
    test_rows = load_jsonl(data_dir / "test.jsonl")

    tokenizer = AutoTokenizer.from_pretrained(args.model_name)
    model = AutoModelForSequenceClassification.from_pretrained(
        args.model_name,
        num_labels=len(LABELS),
        id2label=ID2LABEL,
        label2id=LABEL2ID,
    ).to(device)

    train_ds = ClauseDataset(train_rows, tokenizer, max_length=args.max_length)
    val_ds = ClauseDataset(val_rows, tokenizer, max_length=args.max_length)
    test_ds = ClauseDataset(test_rows, tokenizer, max_length=args.max_length)

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False)
    test_loader = DataLoader(test_ds, batch_size=args.batch_size, shuffle=False)

    # Inverse-frequency class weights to mitigate imbalance in legal risk labels
    counts = np.bincount([int(r["label_id"]) for r in train_rows], minlength=len(LABELS))
    weights = np.where(counts > 0, len(train_rows) / (len(LABELS) * np.maximum(counts, 1)), 1.0)
    class_weights = torch.tensor(weights, dtype=torch.float32, device=device)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights)

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    total_steps = max(1, len(train_loader) * args.epochs)
    scheduler = get_cosine_schedule_with_warmup(
        optimizer, num_warmup_steps=int(0.1 * total_steps), num_training_steps=total_steps
    )

    best_f1 = -1.0
    args.output_dir.mkdir(parents=True, exist_ok=True)

    for epoch in range(1, args.epochs + 1):
        model.train()
        running_loss = 0.0
        for batch in train_loader:
            optimizer.zero_grad()
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            labels = batch["labels"].to(device)
            outputs = model(input_ids=input_ids, attention_mask=attention_mask)
            loss = loss_fn(outputs.logits, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            running_loss += float(loss.item())

        val_logits, val_labels = collect_logits(model, val_loader, device)
        val_preds = torch.argmax(val_logits, dim=-1).numpy()
        macro_f1 = float(f1_score(val_labels.numpy(), val_preds, average="macro", zero_division=0))
        avg_loss = running_loss / max(1, len(train_loader))
        print(f"Epoch {epoch}/{args.epochs} | train_loss={avg_loss:.4f} | val_macro_f1={macro_f1:.4f}")

        if macro_f1 >= best_f1:
            best_f1 = macro_f1
            model.save_pretrained(args.output_dir)
            tokenizer.save_pretrained(args.output_dir)

    # Reload best checkpoint and perform post-hoc Temperature Scaling on validation set
    best_model = AutoModelForSequenceClassification.from_pretrained(args.output_dir).to(device)
    val_logits, val_labels = collect_logits(best_model, val_loader, device)
    temperature = fit_temperature_scaling(val_logits, val_labels)

    test_logits, test_labels = collect_logits(best_model, test_loader, device)
    raw_probs = torch.softmax(test_logits, dim=-1).numpy()
    cal_probs = torch.softmax(test_logits / temperature, dim=-1).numpy()
    ece_before = compute_ece(raw_probs, test_labels.numpy())
    ece_after = compute_ece(cal_probs, test_labels.numpy())

    test_preds = np.argmax(cal_probs, axis=1)
    report = classification_report(
        test_labels.numpy(),
        test_preds,
        labels=list(range(len(LABELS))),
        target_names=LABELS,
        zero_division=0,
    )
    print("\n[train_model] Test Classification Report:\n", report)
    print(f"[train_model] Learned Temperature T={temperature} | Test ECE: {ece_before} -> {ece_after}")

    calibration_payload = {
        "temperature": temperature,
        "labels": LABELS,
        "best_val_macro_f1": round(best_f1, 4),
        "test_ece_uncalibrated": ece_before,
        "test_ece_calibrated": ece_after,
    }
    (args.output_dir / "temperature.json").write_text(
        json.dumps(calibration_payload, indent=2), encoding="utf-8"
    )
    print(f"[train_model] Saved fine-tuned Legal-BERT + calibration artifact to {args.output_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune Legal-BERT for ClauseGuard HITL.")
    parser.add_argument("--model_name", type=str, default=MODEL_NAME)
    parser.add_argument("--data_dir", type=Path, default=Path("ml/data/processed"))
    parser.add_argument("--output_dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--source", choices=["all", "contractnli", "cuad", "seed"], default="all")
    parser.add_argument("--max_samples", type=int, default=2500)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch_size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--max_length", type=int, default=256)
    args = parser.parse_args()
    train(args)


if __name__ == "__main__":
    main()
