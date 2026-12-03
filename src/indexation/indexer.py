"""Indexation dans Qdrant : un index texte (BGE-M3) et un index visuel (CLIP)."""
import uuid

from qdrant_client import QdrantClient, models as qm

from src import config
from src.indexation.embedders import get_embedder

TYPES_TEXTE = {"texte", "tableau", "ocr"}
TYPES_IMAGE = {"figure", "page", "photo"}


def get_client(url=None):
    url = url or config.QDRANT_URL
    return QdrantClient(location=":memory:") if url == ":memory:" else QdrantClient(url=url)


_mem = {}


def client():
    """Un seul client en mémoire par processus (sinon les collections seraient perdues)."""
    if config.QDRANT_URL == ":memory:":
        return _mem.setdefault("c", QdrantClient(location=":memory:"))
    return get_client()


def pid(element_id):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, element_id))


def _creer(c, nom, dim):
    if c.collection_exists(nom):
        c.delete_collection(nom)
    c.create_collection(nom, vectors_config=qm.VectorParams(size=dim, distance=qm.Distance.COSINE))
    for champ in ("groupes", "document_id", "type_element", "equipement_id"):
        c.create_payload_index(nom, champ, qm.PayloadSchemaType.KEYWORD)


def indexer(elements, c=None, emb=None, lot=64, index=("texte", "images")):
    """index : ré-indexer seulement 'texte' ou 'images' (l'autre collection est laissée intacte)."""
    c, emb = c or client(), emb or get_embedder()
    if "texte" in index:
        _creer(c, config.COL_TEXTE, emb.dim_texte)
    if "images" in index:
        _creer(c, config.COL_IMAGES, emb.dim_image)
    txt = [e for e in elements if e["type_element"] in TYPES_TEXTE]
    img = [e for e in elements if e["type_element"] in TYPES_IMAGE]
    jobs = []
    if "texte" in index:
        jobs.append((config.COL_TEXTE, txt, lambda b: emb.encode_texte([e["texte"] for e in b])))
    if "images" in index:
        jobs.append((config.COL_IMAGES, img, lambda b: emb.encode_images([e["image"] for e in b])))
    for col, els, enc in jobs:
        for i in range(0, len(els), lot):
            b = els[i:i + lot]
            vecs = enc(b)
            c.upsert(col, points=[qm.PointStruct(id=pid(e["element_id"]), vector=v.tolist(), payload=e)
                                  for e, v in zip(b, vecs)])
    return len(txt), len(img)
