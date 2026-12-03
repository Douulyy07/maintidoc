"""Relance toute l'ingestion : python scripts/ingest.py --corpus corpus/ [--no-index]"""
import argparse, json, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config
from src.ingestion.extraire import ingerer_corpus


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=str(config.CORPUS))
    ap.add_argument("--data", default=str(config.DATA))
    ap.add_argument("--ocr", default=config.OCR_ENGINE, choices=["tesseract", "easyocr"])
    ap.add_argument("--no-index", action="store_true", help="extraction seule, sans embeddings ni Qdrant")
    ap.add_argument("--index", default="texte,images", help="collections à ré-indexer : texte,images | texte | images")
    a = ap.parse_args()
    t0 = time.time()
    els = ingerer_corpus(a.corpus, a.data, a.ocr)
    Path(a.data).mkdir(parents=True, exist_ok=True)
    (Path(a.data) / "elements.json").write_text(json.dumps(els, ensure_ascii=False, indent=1), encoding="utf-8")
    from collections import Counter
    print(f"{len(els)} éléments en {time.time()-t0:.1f}s :", dict(Counter(e['type_element'] for e in els)))
    if not a.no_index:
        from src.indexation.indexer import indexer
        t1 = time.time()
        indexer(els, index=tuple(a.index.split(',')))
        print(f"Indexation : {time.time()-t1:.1f}s")


if __name__ == "__main__":
    main()
