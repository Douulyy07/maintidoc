"""Contrôle d'accès : groupes de l'utilisateur -> filtre Qdrant appliqué AVANT la recherche."""
import csv
from pathlib import Path

import yaml
from qdrant_client import models as qm

from src import config


class AccesRefuse(Exception):
    pass


def charger_utilisateurs(chemin=None):
    chemin = Path(chemin or config.ROOT / "config" / "utilisateurs.yaml")
    return yaml.safe_load(chemin.read_text(encoding="utf-8"))["utilisateurs"]


def groupes_utilisateur(uid, utilisateurs=None):
    utilisateurs = utilisateurs or charger_utilisateurs()
    if uid not in utilisateurs:
        raise AccesRefuse(f"utilisateur inconnu : {uid}")
    return list(utilisateurs[uid]["groupes"])


def filtre_qdrant(uid, utilisateurs=None):
    """Filtre de métadonnées : le document doit partager au moins un groupe avec l'utilisateur."""
    return qm.Filter(must=[qm.FieldCondition(key="groupes", match=qm.MatchAny(any=groupes_utilisateur(uid, utilisateurs)))])


def groupes_document(doc_id, inventaire=None):
    inventaire = inventaire or config.CORPUS / "inventaire.csv"
    with open(inventaire, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["document_id"] == doc_id:
                return [g.strip() for g in r["groupe_acces"].split(";") if g.strip()]
    raise KeyError(doc_id)


def verifier_ouverture(uid, doc_id, utilisateurs=None, inventaire=None):
    """À appeler avant d'ouvrir une page ou une image : refuse si aucun groupe commun."""
    if not set(groupes_utilisateur(uid, utilisateurs)) & set(groupes_document(doc_id, inventaire)):
        raise AccesRefuse(f"{uid} n'a pas accès à {doc_id}")
    return True
