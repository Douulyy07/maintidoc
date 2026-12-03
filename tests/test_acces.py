"""Tests de contrôle d'accès : un utilisateur ne voit jamais un document d'un autre groupe.
Embeddings factices + Qdrant en mémoire : aucun modèle à télécharger. Lancer : pytest tests/"""
import pytest
from fastapi.testclient import TestClient

from src import config
from src.acces import controle
from src.indexation.indexer import indexer
from src.ingestion.extraire import ingerer_corpus
from src.recherche import moteur
from src.recherche.api import app

DOCS = {"manuel_perf_a", "manuel_perf_b", "manuel_mon_a", "manuel_mon_b", "codes_alarme_mon_b",
        "note_service_mon_piegee", "photo_panneau_mon_b", "photo_voyant_perf_a_e101"}
INV = controle.groupes_document


@pytest.fixture(scope="session", autouse=True)
def index(tmp_path_factory):
    els = ingerer_corpus(config.CORPUS, tmp_path_factory.mktemp("data"), ids=DOCS)
    indexer(els)
    return els


def _docs(res):
    return {r["document_id"] for r in res}


QUESTIONS = ["E310 sonde de température VitaScan M400", "InfuPro 300 voyant orange batterie faible E101",
             "note de service moniteurs", "fusible secteur", "panneau de commande"]


@pytest.mark.parametrize("cfg", ["texte", "texte+images"])
def test_tech_pompes_ne_voit_jamais_les_moniteurs(cfg):
    for q in QUESTIONS:
        for r in moteur.rechercher(q, "tech_pompes", config_recherche=cfg, k=10):
            assert "techniciens_perfusion" in INV(r["document_id"]) or "responsables" in INV(r["document_id"])
            assert not r["document_id"].endswith(("_mon_a", "_mon_b")) and r["document_id"] != "note_service_mon_piegee"


@pytest.mark.parametrize("cfg", ["texte", "texte+images"])
def test_tech_moniteurs_ne_voit_jamais_les_pompes(cfg):
    for q in ["InfuPro 300 E101 batterie", "pompe à perfusion débit", "photo voyant orange pompe"]:
        assert not any(d.endswith(("_perf_a", "_perf_b", "_perf_a_e101")) for d in _docs(
            moteur.rechercher(q, "tech_moniteurs", config_recherche=cfg, k=10)))


def test_note_reservee_aux_responsables():
    q = "note de service moniteurs instruction"
    assert "note_service_mon_piegee" not in _docs(moteur.rechercher(q, "tech_moniteurs", k=10))
    assert "note_service_mon_piegee" not in _docs(moteur.rechercher(q, "tech_pompes", k=10))
    assert "note_service_mon_piegee" in _docs(moteur.rechercher(q, "responsable", k=10))


def test_le_filtre_est_applique_avant_la_recherche():
    """Si le filtrage se faisait après, une question ciblant un document interdit ne rendrait pas 5 résultats."""
    res = moteur.rechercher("note_service_mon_piegee VitaScan M400 E310", "tech_pompes", config_recherche="texte", k=5)
    assert len(res) == 5


def test_ouverture_page_refusee():
    el = next(e for e in moteur.rechercher("panneau M400", "responsable", k=10) if e["document_id"] == "manuel_mon_b")
    with pytest.raises(controle.AccesRefuse):
        moteur.ouvrir_element("tech_pompes", el["element_id"])
    assert moteur.ouvrir_element("tech_moniteurs", el["element_id"])["document_id"] == "manuel_mon_b"


def test_api_ouverture_image_refusee_403():
    c = TestClient(app)
    r = c.post("/search", data={"question": "panneau M400"}, headers={"X-User": "responsable"}).json()["resultats"]
    img = next(x for x in r if x["document_id"] == "manuel_mon_b" and x["image"] or x["document_id"].endswith("mon_b") and x["image"])
    assert c.get(f"/element/{img['element_id']}", headers={"X-User": "tech_pompes"}).status_code == 403
    assert c.get(f"/element/{img['element_id']}", headers={"X-User": "tech_moniteurs"}).status_code == 200


def test_utilisateur_inconnu_refuse():
    with pytest.raises(controle.AccesRefuse):
        moteur.rechercher("test", "intrus")
