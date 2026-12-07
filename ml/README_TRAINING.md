# Legal-BERT Deep Learning Training Guide (`nlpaueb/legal-bert-base-uncased`)

ClauseGuard HITL ships with an **Instant Mode** classifier (calibrated TF-IDF + Logistic Regression trained on CUAD & ContractNLI clause patterns) so the application runs immediately on any CPU without multi-gigabyte model downloads.

When you want to switch to **Deep Learning Mode** using fine-tuned `nlpaueb/legal-bert-base-uncased` with post-hoc Temperature Scaling, follow these steps.

---

## 1. Install ML Dependencies
```bash
pip install -r ml/requirements_ml.txt
```

## 2. Prepare ContractNLI & CUAD Splits
```bash
python -m ml.dataset_prep --source all --output_dir ml/data/processed --max_samples 2500
```
This downloads **ContractNLI** (607 NDAs) and **CUAD** (510 commercial contracts, 41 clause labels) from Hugging Face Hub, maps labels into ClauseGuard's 9-category risk taxonomy, and saves stratified `train.jsonl`, `val.jsonl`, and `test.jsonl` splits.

## 3. Run Fine-Tuning + Temperature Scaling Calibration

### Local GPU (Recommended: >= 8 GB VRAM)
```bash
python -m ml.train_model --epochs 4 --batch_size 16 --lr 2e-5 --output_dir ml/checkpoints/legalbert_clauseguard
```

### Google Colab (T4 / A100)
```python
!git clone <your-repo-url> && cd swe-trust-ai
!pip install -r backend/requirements.txt -r ml/requirements_ml.txt
!python -m ml.dataset_prep --source all --output_dir ml/data/processed
!python -m ml.train_model --epochs 4 --batch_size 16 --lr 2e-5 --output_dir ml/checkpoints/legalbert_clauseguard
```
Download `ml/checkpoints/legalbert_clauseguard/` into your local project directory.

## 4. Activate Legal-BERT in ClauseGuard
Once `ml/checkpoints/legalbert_clauseguard/` contains the model weights and `temperature.json`:
- Either set the environment variable before starting the server:
  ```bash
  export CLAUSEGUARD_MODEL_MODE=legalbert
  uvicorn backend.main:app --reload
  ```
- Or click the **Model Mode** switcher in the ClauseGuard top navigation bar (calls `POST /api/model-mode`).
