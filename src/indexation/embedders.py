"""Encodeurs texte et texte-image. EMBEDDER=fake pour les tests (aucun téléchargement)."""
import hashlib
import os
import re

import numpy as np

from src import config

DIM_TEXTE_REEL, DIM_IMAGE_REEL = 1024, 512


def _norm(m):
    m = np.asarray(m, dtype=np.float32)
    n = np.linalg.norm(m, axis=1, keepdims=True)
    return m / np.maximum(n, 1e-9)


class Fake:
    """Sac de mots haché : déterministe, suffisant pour tester filtrage et plomberie."""
    dim_texte, dim_image = 256, 64
    nom = "fake"

    def _h(self, txt, dim):
        v = np.zeros(dim, dtype=np.float32)
        for tok in re.findall(r"\w+", txt.lower()):
            v[int(hashlib.md5(tok.encode()).hexdigest(), 16) % dim] += 1
        return v

    def encode_texte(self, textes):
        return _norm([self._h(t, self.dim_texte) for t in textes])

    def encode_requete_visuelle(self, textes):
        return _norm([self._h(t, self.dim_image) for t in textes])

    def encode_images(self, chemins):
        out = []
        for c in chemins:
            nom = os.path.basename(str(c)).lower()
            out.append(self._h(re.sub(r"[_.]", " ", nom), self.dim_image))
        return _norm(out)


class Reel:
    """BGE-M3 (texte) + encodeur CLIP : images avec clip-ViT-B-32, requêtes texte avec la
    version multilingue (même espace vectoriel de 512 dimensions)."""
    dim_texte, dim_image = DIM_TEXTE_REEL, DIM_IMAGE_REEL

    def __init__(self):
        self.nom = f"{config.MODELE_TEXTE} + {config.MODELE_IMAGE}"
        self._t = self._i = self._iq = None

    def _load(self):
        if self._t is None:
            from sentence_transformers import SentenceTransformer
            self._t = SentenceTransformer(config.MODELE_TEXTE)
            self._i = SentenceTransformer(config.MODELE_IMAGE)
            self._iq = SentenceTransformer(config.MODELE_IMAGE_TEXTE)

    def encode_texte(self, textes):
        self._load()
        return self._t.encode(list(textes), normalize_embeddings=True, batch_size=16, show_progress_bar=False)

    def encode_requete_visuelle(self, textes):
        self._load()
        return self._iq.encode(list(textes), normalize_embeddings=True, show_progress_bar=False)

    def encode_images(self, chemins):
        from PIL import Image
        self._load()
        imgs = [Image.open(c).convert("RGB") for c in chemins]
        return self._i.encode(imgs, normalize_embeddings=True, batch_size=16, show_progress_bar=False)


_cache = {}


def get_embedder():
    nom = os.getenv("EMBEDDER", "reel")
    if nom not in _cache:
        _cache[nom] = Fake() if nom == "fake" else Reel()
    return _cache[nom]
