"""Extraction PyMuPDF -> éléments recherchables (texte, tableau, figure, page, ocr)."""
import csv
import hashlib
import re
from pathlib import Path

import pymupdf

from src import config
from src.ingestion.ocr import ocr_page


def charger_inventaire(chemin=None):
    chemin = Path(chemin or config.CORPUS / "inventaire.csv")
    with open(chemin, encoding="utf-8", newline="") as f:
        return {r["document_id"]: r for r in csv.DictReader(f)}


def _meta(row):
    return {
        "document_id": row["document_id"], "version": row["version"],
        "equipement_id": [e.strip() for e in row["equipement_id"].split(";") if e.strip()],
        "famille": row["famille_equipement"], "type_document": row["type_document"],
        "groupes": [g.strip() for g in row["groupe_acces"].split(";") if g.strip()],
    }


def _eid(doc, page, kind, n):
    return f"{doc}_p{page:02d}_{kind}{n:02d}"


def _passages(page, taille_max):
    """Découpage par structure : un titre ouvre un passage ; les blocs suivants s'y ajoutent
    jusqu'à taille_max caractères. Pas de chevauchement (le titre est répété dans chaque passage)."""
    d = page.get_text("dict", sort=True)
    corps = [s["size"] for b in d["blocks"] if b["type"] == 0 for l in b["lines"] for s in l["spans"]]
    if not corps:
        return []
    ref = sorted(corps)[len(corps) // 2]
    titre, courant, out = "", "", []
    for b in d["blocks"]:
        if b["type"] != 0:
            continue
        # les spans d'un même mot peuvent être fragmentés (crénage) : on les joint SANS espace
        txt = " ".join("".join(s["text"] for s in l["spans"]).strip() for l in b["lines"]).strip()
        if not txt or re.match(r"^(MEDIXA SYST|Medixa Syst)", txt) or re.match(r"^Page \d+ / \d+", txt):
            continue
        size = max(s["size"] for l in b["lines"] for s in l["spans"])
        if size >= ref + 1.2 and len(txt) < 120:      # titre
            if courant.strip():
                out.append((titre, courant.strip()))
            titre, courant = txt, ""
            continue
        if len(courant) + len(txt) > taille_max and courant.strip():
            out.append((titre, courant.strip()))
            courant = ""
        courant += txt + "\n"
    if courant.strip():
        out.append((titre, courant.strip()))
    return out


def _tableaux(page):
    try:
        return [t for t in page.find_tables().tables if t.row_count >= 2]
    except Exception:
        return []


def _bbox_figure(page):
    """Boîte englobant les tracés vectoriels et images du corps de page.
    On ignore : en-tête/pied de page, cadres de tableaux, encadrés pleine largeur."""
    H, W = page.rect.height, page.rect.width
    zone = pymupdf.Rect(0, 0.08 * H, W, 0.93 * H)
    tabs = [pymupdf.Rect(t.bbox) for t in _tableaux(page)]
    rects = [d["rect"] for d in page.get_drawings() if d["rect"].width > 2 and d["rect"].height > 2]
    rects += [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
    rects = [r for r in rects if zone.contains(r) and r.width < W * 0.75 and not any(t.intersects(r) for t in tabs)]
    if len(rects) < 8:
        return None
    r = rects[0]
    for x in rects[1:]:
        r |= x
    return r if r.width > 120 and r.height > 90 else None


def ingerer_pdf(chemin_pdf, row, dossier_sortie, engine="tesseract", taille_max=None):
    taille_max = taille_max or config.TAILLE_MAX_PASSAGE
    meta, doc_id = _meta(row), row["document_id"]
    figs = Path(dossier_sortie) / "figures"
    figs.mkdir(parents=True, exist_ok=True)
    elements = []
    with pymupdf.open(chemin_pdf) as pdf:
        for num, page in enumerate(pdf, start=1):
            base = {**meta, "page": num}
            texte = page.get_text("text").strip()
            if len(texte) < 30:   # page scannée -> OCR
                t = ocr_page(page, engine)
                t = "\n".join(l for l in t.splitlines() if not re.match(r"^(MEDIXA SYST|Medixa Syst)", l.strip(), re.I))
                for n, chunk in enumerate(_decouper_texte_brut(t, taille_max), 1):
                    elements.append({**base, "element_id": _eid(doc_id, num, "ocr", n), "type_element": "ocr", "texte": chunk})
            else:
                for n, (titre, corps) in enumerate(_passages(page, taille_max), 1):
                    elements.append({**base, "element_id": _eid(doc_id, num, "txt", n), "type_element": "texte",
                                     "texte": (titre + "\n" + corps).strip(), "titre": titre})
                for n, t in enumerate(_tableaux(page), 1):
                    lignes = [" | ".join((c or "").replace("\n", " ") for c in r) for r in t.extract()]
                    elements.append({**base, "element_id": _eid(doc_id, num, "tab", n), "type_element": "tableau",
                                     "texte": "\n".join(lignes)})
            # figure vectorielle ou image intégrée -> PNG recadré, lien vers la page d'origine
            bb = _bbox_figure(page)
            if bb:
                f = figs / f"{doc_id}_p{num:02d}_fig01.png"
                page.get_pixmap(dpi=130, clip=bb + (-6, -6, 6, 6)).save(f)
                legende = " ".join(re.findall(r"(?:Figure|Fig\.)[^\n]{0,120}", texte)[:1])
                elements.append({**base, "element_id": _eid(doc_id, num, "fig", 1), "type_element": "figure",
                                 "image": str(f), "texte": legende})
            # page entière (utile pour schémas denses et scans) : un rendu par page
            f = figs / f"{doc_id}_p{num:02d}_page.png"
            page.get_pixmap(dpi=90).save(f)
            elements.append({**base, "element_id": _eid(doc_id, num, "page", 1), "type_element": "page",
                             "image": str(f), "texte": ""})
    return elements


def _decouper_texte_brut(t, taille_max):
    out, cur = [], ""
    for para in re.split(r"\n\s*\n", t):
        if len(cur) + len(para) > taille_max and cur:
            out.append(cur.strip()); cur = ""
        cur += para + "\n"
    if cur.strip():
        out.append(cur.strip())
    return out


def ingerer_image(chemin, row, dossier_sortie):
    meta = _meta(row)
    return [{**meta, "page": 1, "element_id": f"{row['document_id']}_p01_photo01", "type_element": "photo",
             "image": str(chemin), "texte": row["titre"]}]


def ingerer_corpus(corpus=None, sortie=None, engine=None, ids=None):
    corpus = Path(corpus or config.CORPUS)
    sortie = Path(sortie or config.DATA)
    engine = engine or config.OCR_ENGINE
    inv = charger_inventaire(corpus / "inventaire.csv")
    tous = []
    for doc_id, row in inv.items():
        if ids and doc_id not in ids:
            continue
        p = corpus / row["fichier"]
        if not p.exists():
            print(f"[WARN] fichier absent : {p}")
            continue
        if row["format"] == "image":
            tous += ingerer_image(p, row, sortie)
        else:
            tous += ingerer_pdf(p, row, sortie, engine)
    return tous
