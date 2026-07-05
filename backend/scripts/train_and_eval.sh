#!/bin/bash
# Week-6 fine-tune loop: train a LoRA adapter with MLX, then measure
# base vs adapter on the frozen test set (same script as the Ollama baseline,
# so all three numbers are apples-to-apples).
#
# Prereqs: base model cached (hf download mlx-community/Qwen2.5-7B-Instruct-4bit),
# data/finetune/{train,valid}.jsonl exported, Ollama model UNLOADED (RAM!).
#
# Usage: backend/scripts/train_and_eval.sh [adapter_dir] [iters]
set -euo pipefail

cd "$(dirname "$0")/../.."          # project root
PY=backend/.venv/bin/python
ADAPTER=${1:-data/adapters/hard_600}
ITERS=${2:-600}

echo "== 1/3 Train LoRA adapter -> $ADAPTER ($ITERS iters) =="
$PY -m mlx_lm lora \
  --model mlx-community/Qwen2.5-7B-Instruct-4bit \
  --train --data data/finetune \
  --iters "$ITERS" --batch-size 1 --grad-checkpoint \
  --adapter-path "$ADAPTER" --steps-per-report 25

echo "== 2/3 Eval BASE 4-bit model (no adapter) =="
KMRL_LLM_BACKEND=mlx \
  $PY backend/scripts/evaluate_classifier.py --label mlx_base_hard

echo "== 3/3 Eval FINE-TUNED (base + adapter) =="
KMRL_LLM_BACKEND=mlx KMRL_MLX_ADAPTER_PATH="$ADAPTER" \
  $PY backend/scripts/evaluate_classifier.py --label mlx_finetuned_hard

echo "Done. Compare data/results/mlx_base_hard.json and"
echo "data/results/mlx_finetuned_hard.json against baseline_hard.json (Ollama)."
