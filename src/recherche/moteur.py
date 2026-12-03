"""Recherche multimodale : texte, image (requête texte), photo, fusion RRF. Filtre d'accès AVANT la recherche."""
from src import config
from src.acces.controle import filtre_qdrant, verifier_ouverture
from src.indexation.embedders import get_embedder
from src.indexation.indexer import client, pid


def _chercher(col, vec, uid, k, utilisateurs=None, c=None):
    c = c or client()
    r = c.query_points(col, query=vec.tolist(), query_filter=filtre_qdrant(uid, utilisateurs), limit=k, with_payload=True)
    return [dict(p.payload, score=float(p.score)) for p in r.points]


def recherche_texte(question, uid, k=10, **kw):
    return _chercher(config.COL_TEXTE, get_embedder().encode_texte([question])[0], uid, k, **kw)


def recherche_visuelle(question, uid, k=10, **kw):
    """Question en français -> figures/photos (encodeur texte-image)."""
    return _chercher(config.COL_IMAGES, get_embedder().encode_requete_visuelle([question])[0], uid, k, **kw)


def recherche_photo(chemin_photo, uid, k=10, **kw):
    """Photo fournie -> figures et photos similaires."""
    return _chercher(config.COL_IMAGES, get_embedder().encode_images([chemin_photo])[0], uid, k, **kw)


def rrf(listes, k_rrf=60):
    """Reciprocal Rank Fusion : score = somme sur les listes de 1/(k_rrf + rang)."""
    fusion, ref = {}, {}
    for liste in listes:
        for rang, e in enumerate(liste, start=1):
            fusion[e["element_id"]] = fusion.get(e["element_id"], 0) + 1 / (k_rrf + rang)
            ref.setdefault(e["element_id"], e)
    return [dict(ref[i], score_rrf=s) for i, s in sorted(fusion.items(), key=lambda x: -x[1])]


def rechercher(question, uid, photo=None, config_recherche="texte+images", k=config.TOP_K, k_candidats=20, **kw):
    """config_recherche : 'texte' (index texte seul) ou 'texte+images' (texte + visuel + photo, fusionnés)."""
    listes = [recherche_texte(question, uid, k_candidats, **kw)]
    if config_recherche == "texte+images":
        listes.append(recherche_visuelle(question, uid, k_candidats, **kw))
        if photo:
            listes.append(recherche_photo(photo, uid, k_candidats, **kw))
    res = rrf(listes) if len(listes) > 1 else [dict(e, score_rrf=e["score"]) for e in listes[0]]
    return [_presenter(e) for e in res[:k]]


def _presenter(e):
    return {"element_id": e["element_id"], "document_id": e["document_id"], "page": e["page"],
            "type_element": e["type_element"], "version": e.get("version"),
            "extrait": (e.get("texte") or "")[:300], "image": e.get("image"), "score": round(e["score_rrf"], 4)}


def ouvrir_element(uid, element_id, utilisateurs=None, c=None):
    """Ouverture d'une page/image : contrôle d'accès à nouveau appliqué."""
    c = c or client()
    pts = c.retrieve(config.COL_IMAGES, [pid(element_id)], with_payload=True) or \
          c.retrieve(config.COL_TEXTE, [pid(element_id)], with_payload=True)
    if not pts:
        raise KeyError(element_id)
    p = pts[0].payload
    verifier_ouverture(uid, p["document_id"], utilisateurs)
    return p
