#!/bin/bash
# download_models.sh — Pre-download models for offline use
set -e

echo "📦 Downloading models for Stock Alert System..."
echo "   Required download: ~2.8 GB (Llama optional, see below)"
echo ""

# Activate virtual environment
source .venv/bin/activate 2>/dev/null || true

# 1. Phi-3.5-mini (Orchestrator + all agents) — ~2.3 GB  [REQUIRED]
echo "⬇️  [1/3] Phi-3.5-mini-instruct-4bit (~2.3 GB)..."
python3 -c "from mlx_lm import load; load('mlx-community/Phi-3.5-mini-instruct-4bit')"
echo "   ✅ Done"

# 2. FinBERT (Sentiment) — ~0.4 GB  [REQUIRED]
echo "⬇️  [2/3] ProsusAI/finbert (~0.4 GB)..."
python3 -c "from transformers import pipeline; pipeline('sentiment-analysis', model='ProsusAI/finbert')"
echo "   ✅ Done"

# 3. BGE-small (Embeddings, semantic memory) — ~0.1 GB  [OPTIONAL but small]
echo "⬇️  [3/3] BAAI/bge-small-en-v1.5 (~0.1 GB)..."
python3 -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5')"
echo "   ✅ Done"

# 4. Llama-3.1-8B (heavy reasoning) — ~4.7 GB  [OPTIONAL, not used by default]
# Gated Meta repo: requires `huggingface-cli login` and license acceptance.
# Only needed if you wire the "reasoning" model into the pipeline yourself.
if [ "${DOWNLOAD_LLAMA:-0}" = "1" ]; then
  echo "⬇️  [optional] Meta-Llama-3.1-8B-Instruct-4bit (~4.7 GB)..."
  python3 -c "from mlx_lm import load; load('mlx-community/Meta-Llama-3.1-8B-Instruct-4bit')"
  echo "   ✅ Done"
else
  echo "⏭️  Skipping Llama-3.1-8B (not used by default). Set DOWNLOAD_LLAMA=1 to fetch it."
fi

echo ""
echo "🎉 Required models downloaded (~2.8 GB)."
echo ""
echo "Verify MLX:"
python3 -c "import mlx.core as mx; f=getattr(getattr(mx,'metal',None),'is_available',None) or getattr(mx,'is_available',lambda:True); print(f'MLX GPU available: {f()}')"
