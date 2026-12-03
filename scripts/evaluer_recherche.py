"""Évaluation : texte seul vs texte+images. Écrit resultats_evaluation.csv, imprime Recall@5 et MRR@10.
Usage : python scripts/evaluer_recherche.py [--questions eval/questions_test.csv] [--sortie eval/resultats_evaluation.csv]"""
import argparse, csv, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.acces.controle import groupes_document, groupes_utilisateur
from src.recherche.moteur import rechercher

CONFIGS = ["texte", "texte+images"]


def attendus(s):
    if s.startswith("aucun"):
        return []
    return [(m.group(1), int(m.group(2))) for m in re.finditer(r"(\S+)\s+p\.(\d+)", s)]


def rang_premier_bon(res, att):
    for i, r in enumerate(res, 1):
        if (r["document_id"], r["page"]) in att:
            return i
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default="eval/questions_test.csv")
    ap.add_argument("--sortie", default="eval/resultats_evaluation.csv")
    a = ap.parse_args()
    qs = list(csv.DictReader(open(a.questions, encoding="utf-8")))
    lignes, stats = [], {c: {"hit5": [], "rr": []} for c in CONFIGS}
    fuites = 0
    for q in qs:
        att = attendus(q["elements_attendus"])
        photo = q["photo"] if q["photo"] and Path(q["photo"]).exists() else None
        for cfg in CONFIGS:
            res = rechercher(q["question"], q["utilisateur"], photo=photo, config_recherche=cfg, k=10)
            interdits = [r for r in res if not set(groupes_document(r["document_id"])) & set(groupes_utilisateur(q["utilisateur"]))]
            fuites += len(interdits)
            rang = rang_premier_bon(res, att) if att else None
            if att:
                stats[cfg]["hit5"].append(int(rang is not None and rang <= 5))
                stats[cfg]["rr"].append(1 / rang if rang else 0.0)
                ok = rang is not None and rang <= 5
            else:   # cas « accès refusé » : réussi si aucun résultat interdit
                ok = not interdits
            lignes.append({"question_id": q["question_id"], "type_question": q["type_question"], "config": cfg,
                           "photo_utilisee": bool(photo), "rang_premier_bon": rang or "", "reussi_top5": int(ok),
                           "top5": " ; ".join(f"{r['document_id']} p.{r['page']} ({r['type_element']})" for r in res[:5])})
            if q["photo"] and not photo:
                lignes[-1]["top5"] += "  [photo absente : recherche texte uniquement]"
    Path(a.sortie).parent.mkdir(parents=True, exist_ok=True)
    with open(a.sortie, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0])); w.writeheader(); w.writerows(lignes)
    print(f"Résultats interdits renvoyés (doit être 0) : {fuites}")
    for c in CONFIGS:
        n = len(stats[c]["hit5"])
        print(f"{c:14s} Recall@5 = {sum(stats[c]['hit5'])/n:.2f}   MRR@10 = {sum(stats[c]['rr'])/n:.3f}   ({n} questions avec élément attendu)")


if __name__ == "__main__":
    main()
