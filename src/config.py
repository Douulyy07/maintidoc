"""Configuration centrale (valeurs surchargeables par variables d'environnement)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = Path(os.getenv("CORPUS_DIR", ROOT / "corpus"))
DATA = Path(os.getenv("DATA_DIR", ROOT / "data"))          # éléments extraits (ignoré par git)
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")  # ":memory:" pour les tests
MODELE_TEXTE = os.getenv("MODELE_TEXTE", "BAAI/bge-m3")
# Encodeur texte-image multilingue : jeu image + texte (voir benchmark_encodeurs.py)
MODELE_IMAGE = os.getenv("MODELE_IMAGE", "sentence-transformers/clip-ViT-B-32")
MODELE_IMAGE_TEXTE = os.getenv("MODELE_IMAGE_TEXTE", "sentence-transformers/clip-ViT-B-32-multilingual-v1")
OCR_ENGINE = os.getenv("OCR_ENGINE", "tesseract")
COL_TEXTE, COL_IMAGES = "maintidoc_texte", "maintidoc_images"
TAILLE_MAX_PASSAGE = 900   # caractères (voir README, section « Découpage »)
TOP_K = 5
