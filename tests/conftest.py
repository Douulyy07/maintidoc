import os, sys
from pathlib import Path

os.environ["EMBEDDER"] = "fake"
os.environ["QDRANT_URL"] = ":memory:"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
