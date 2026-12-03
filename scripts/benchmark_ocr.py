"""Benchmark OCR sur les documents scannés (format = pdf_scanne) : tesseract vs easyocr.
Qualité = rappel des mots de référence (eval/ocr_verite.json : mots clés par page, relevés à la main).
Usage : python scripts/benchmark_ocr.py"""
import json, re, sys, time
try:
    import resource
except ImportError:  # Windows
    resource = None
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config
from src.ingestion.extraire import charger_inventaire
from src.ingestion.ocr import ocr_page


def norm(s):
    return re.sub(r"[^\w±%]+", " ", s.lower())


def main():
    verite = json.loads(Path("eval/ocr_verite.json").read_text(encoding="utf-8"))
    inv = charger_inventaire()
    out = []
    for eng, licence in (("tesseract", "Apache 2.0"), ("easyocr", "Apache 2.0")):
        t0, tot, ok = time.time(), 0, 0
        for doc_id, pages in verite.items():
            with pymupdf.open(config.CORPUS / inv[doc_id]["fichier"]) as pdf:
                for p, mots in pages.items():
                    txt = norm(ocr_page(pdf[int(p) - 1], eng))
                    tot += len(mots); ok += sum(norm(m).strip() in txt for m in mots)
        out.append((eng, f"{ok}/{tot} mots retrouvés", f"{time.time()-t0:.0f} s",
                    (f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f} Mo (pic cumulé)" if resource else "non mesurée (Windows)"), licence))
    print("Composant,Option,Qualité,Temps,Mémoire,Licence")
    for o in out:
        print("OCR," + ",".join(o))
    print("Lancer chaque moteur dans un processus séparé pour une mémoire propre (OCR_ENGINE=... ).")


if __name__ == "__main__":
    main()