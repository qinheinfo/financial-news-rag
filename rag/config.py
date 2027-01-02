"""Central settings for the RAG side (Person B). Override any value with an env var."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[1]

# Kafka (same data contract as ingestion/producer.py)
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:39092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "financial-news")
KAFKA_GROUP_ID = os.getenv("KAFKA_GROUP_ID", "rag-indexer")

# Ollama: one server for both the embedding model and the LLM
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
# Instruct (non-thinking) variant: answers directly, no long <think> trace.
# qwen3:8b (5.2 GB) does not fit a 4 GB GPU, so 4B is the practical choice here.
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3:4b-instruct")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
# Embedding runs on CPU so the 4 GB GPU stays free for the LLM.
# Otherwise Ollama would swap models in and out of VRAM and add noise to latency.
EMBED_ON_CPU = os.getenv("EMBED_ON_CPU", "1") == "1"

# Chroma vector database (server mode, so consumer and query run as separate processes)
CHROMA_HOST = os.getenv("CHROMA_HOST", "127.0.0.1")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "financial_news")

# Retrieval
TOP_K = int(os.getenv("TOP_K", "5"))
RECENCY_CANDIDATES = int(os.getenv("RECENCY_CANDIDATES", "20"))
RECENCY_WEIGHT = float(os.getenv("RECENCY_WEIGHT", "0.1"))
RECENCY_HALF_LIFE_HOURS = float(os.getenv("RECENCY_HALF_LIFE_HOURS", "24"))

# How articles are found: vector | keyword | hybrid | hybrid_rerank
SEARCH = os.getenv("SEARCH", "vector")
HYBRID_POOL = int(os.getenv("HYBRID_POOL", "50"))              # taken from each search before merging
RERANK_CANDIDATES = int(os.getenv("RERANK_CANDIDATES", "20"))  # read by the reranker
RERANK_MODEL = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-base")
RERANK_CACHE = os.getenv("RERANK_CACHE", str(ROOT / ".local" / "fastembed"))

# Experiment logs (JSON lines, one record per article / per query)
LOG_DIR = Path(os.getenv("RAG_LOG_DIR", ROOT / "experiments" / "logs"))
INDEX_LOG = LOG_DIR / "index_latency.jsonl"
QUERY_LOG = LOG_DIR / "queries.jsonl"
