"""Build the actual LlamaIndex vector index from the checked-in corpus."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kship.retrieval import RetrievalService

if __name__ == "__main__":
    print(json.dumps(RetrievalService(ROOT).build_index(persist=True), ensure_ascii=False, indent=2))
