"""Benchmark de l'encodeur texte-image : questions françaises -> figures attendues (index visuel).
Candidats : (A) clip-ViT-B-32 + requêtes multilingues, (B) open_clip xlm-roberta-base ViT-B-32 (laion5b),
(C) open_clip ViT-B-32 laion2b (celui du TP, anglophone : témoin). Qualité = figures attendues dans le top 5.
Usage : python scripts/benchmark_encodeurs.py"""
import csv, json, sys, time
try:
    import resource
except ImportError:  # Windows
    resource = None
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config

# (nom, licence, fonction de chargement -> (encode_images(paths), encode_textes(list)))
def charger_stclip():
    from PIL import Image
    from sentence_transformers import SentenceTransformer
    mi, mt = SentenceTransformer("sentence-transformers/clip-ViT-B-32"), SentenceTransformer("sentence-transformers/clip-ViT-B-32-multilingual-v1")
    return (lambda ps: mi.encode([Image.open(p).convert("RGB") for p in ps], normalize_embeddings=True),
            lambda ts: mt.encode(ts, normalize_embeddings=True))


def charger_openclip(modele, pretrained):
    def _():
        import open_clip, torch
        from PIL import Image
        m, _, prep = open_clip.create_model_and_transforms(modele, pretrained=pretrained)
        tok = open_clip.get_tokenizer(modele); m.eval()
        def ei(ps):
            with torch.no_grad():
                v = m.encode_image(torch.stack([prep(Image.open(p).convert("RGB")) for p in ps]))
            return torch.nn.functional.normalize(v, dim=-1).numpy()
        def et(ts):
            with torch.no_grad():
                v = m.encode_text(tok(ts))
            return torch.nn.functional.normalize(v, dim=-1).numpy()
        return ei, et
    return _


CANDIDATS = [("clip-ViT-B-32 + multilingual-v1", "MIT / Apache 2.0 (à vérifier sur les fiches modèles)", charger_stclip),
             ("xlm-roberta-base-ViT-B-32 (laion5b)", "MIT (open_clip)", charger_openclip("xlm-roberta-base-ViT-B-32", "laion5b_s13b_b90k")),
             ("ViT-B-32 laion2b (TP, anglais)", "MIT (open_clip)", charger_openclip("ViT-B-32", "laion2b_s34b_b79k"))]


def main():
    els = json.loads((config.DATA / "elements.json").read_text(encoding="utf-8"))
    imgs = [e for e in els if e["type_element"] in ("figure", "page", "photo")]
    qs = [q for q in csv.DictReader(open("eval/figures_benchmark.csv", encoding="utf-8"))]
    print("Composant,Option,Qualité,Temps,Mémoire,Licence")
    for nom, lic, loader in CANDIDATS:
        t0 = time.time()
        try:
            ei, et = loader()
        except Exception as e:  # modèle indisponible / open_clip absent : on le signale et on continue
            print(f"Encodeur texte-image,{nom},non mesuré ({type(e).__name__}),,,{lic}", flush=True)
            continue
        V = np.vstack([ei([e["image"] for e in imgs[i:i + 32]]) for i in range(0, len(imgs), 32)])
        Q = et([q["question"] for q in qs])
        ok = 0
        for q, v in zip(qs, Q):
            top = np.argsort(-(V @ v))[:5]
            att = {(q["document_id"], int(q["page"]))}
            ok += any((imgs[i]["document_id"], imgs[i]["page"]) in att for i in top)
        print(f"Encodeur texte-image,{nom},{ok} figures attendues retrouvées sur {len(qs)},{time.time()-t0:.0f} s,"
              + (f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f} Mo (pic)" if resource else "non mesurée")+f",{lic}", flush=True)
    print("# Lancer chaque candidat dans un processus séparé pour une mémoire propre.")


if __name__ == "__main__":
    main()