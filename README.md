# MaintiDoc — Livrable 2 : RAG multimodal (ingestion, recherche, contrôle d'accès)

Module **IA générative multimodale**, EMSI 2026 — Prof. Mariam Cherrabi. Équipe **AHMITO-JOURAAI**.
Tag de la version rendue : `v0.2-L2`. La génération de réponse (VLM) est prévue en semaine 3.

## Installation

```bash
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements.txt
sudo apt install tesseract-ocr tesseract-ocr-fra        # Windows : installateur UB-Mannheim + langue « fra »
cp .env.example .env
docker compose up -d qdrant                             # Qdrant sur http://localhost:6333
```

Sans GPU, tous les modèles tournent sur CPU (BGE-M3 : ~2,3 Go de RAM). Les tests n'ont besoin d'aucun modèle.

## Commandes

| Étape | Commande |
|---|---|
| Ingestion + indexation complètes | `python scripts/ingest.py --corpus corpus/` |
| Extraction seule (sans modèles) | `python scripts/ingest.py --corpus corpus/ --no-index` |
| API | `uvicorn src.recherche.api:app --port 8000` puis `POST /search` (champs `question`, `photo`, en-tête `X-User`) |
| Page de test | `streamlit run src/recherche/app_streamlit.py` |
| Tests de contrôle d'accès | `pytest tests/` |
| Évaluation (texte vs texte+images, Recall@5, MRR@10) | `python scripts/evaluer_recherche.py` |
| Benchmark OCR | `python scripts/benchmark_ocr.py` |
| Benchmark encodeurs texte-image | `python scripts/benchmark_encodeurs.py` |

Exemple : `curl -X POST localhost:8000/search -H "X-User: tech_pompes" -F "question=Que signifie E101 ?" -F "photo=@photos_test/q01.jpg"`

## Modèles utilisés

| Rôle | Modèle | Version / source |
|---|---|---|
| Extraction PDF | PyMuPDF | 2.2 |
| OCR | Tesseract (langue `fra`) | voir benchmark OCR |
| Embeddings texte | `BAAI/bge-m3` (1024 d) | Hugging Face |
| Images (index) | `sentence-transformers/clip-ViT-B-32` (512 d) | Hugging Face |
| Requêtes texte vers images | `sentence-transformers/clip-ViT-B-32-multilingual-v1` | même espace 512 d |
| Base vectorielle | Qdrant | image Docker, version à figer dans `docker-compose.yml` |

Temps d'indexation du corpus (CPU, sans GPU, modèles en cache) : extraction 135 s, indexation 220 s pour 1 097 éléments. Le premier lancement a duré 4 402 s car il télécharge les modèles (~4 Go).

## Découpage (justification)

- **Texte** : un titre ouvre un passage ; les blocs suivants s'y ajoutent jusqu'à **900 caractères** (≈ 150 mots). Les manuels sont structurés en courtes sections : un passage correspond à une procédure ou à un paragraphe complet. Pas de chevauchement, car le titre est conservé dans chaque passage et les coupures tombent sur des fins de bloc.
- **Tableaux** (`find_tables`) : un élément par tableau, lignes jointes par « | », pour que les codes d'alarme restent avec leur cause et leur page.
- **Figures** : tracés vectoriels et images du corps de page, recadrés et enregistrés en PNG (`data/figures/`), avec lien vers la page d'origine. En-têtes, pieds, cadres de tableaux et encadrés sont ignorés.
- **Pages entières** (rendu 90 dpi) : filet de sécurité pour schémas denses et scans.
- **OCR** : une page sans texte natif (< 30 caractères) est rendue à 200 dpi puis passée à Tesseract ; les lignes d'en-tête et de pied sont retirées.
- **Photos du corpus** : un élément par image.

## Métadonnées d'un élément (reprises de `inventaire.csv`)

`document_id`, `version`, `page`, `element_id` (`<doc>_p<page>_<type><n>`), `type_element` (texte, tableau, ocr, figure, page, photo), `equipement_id`, `famille`, `groupes` (accès), `texte` ou `image`.

## Contrôle d'accès

`config/utilisateurs.yaml` définit trois utilisateurs fictifs (`tech_pompes`, `tech_moniteurs`, `responsable`). Un document est visible si un groupe de l'utilisateur figure dans `groupe_acces` de l'inventaire. Le filtre est un **filtre Qdrant sur la charge utile**, appliqué dans la requête (avant le classement) ; l'ouverture d'une page ou d'une image (`GET /element/{id}`) revérifie l'accès (403 sinon). `pytest tests/` : 9 tests (dont un qui prouve que le filtre précède la recherche).

## Recherche

1. Recherche textuelle (BGE-M3) sur les passages, tableaux et textes OCR autorisés.
2. Recherche visuelle : la question (français) est encodée par l'encodeur CLIP multilingue et comparée aux figures, pages et photos.
3. Si une photo est fournie : similarité image-image sur le même index.
4. Fusion **RRF** (k = 60) ; restitution du top 5 : document, page, type, extrait ou miniature, score.

Deux configurations comparées : `texte` (étape 1 seule) et `texte+images` (1 + 2 + 3 fusionnées).

## Structure

```
config/ src/{ingestion,indexation,recherche,acces}/ scripts/ tests/ eval/ docs/veille/ corpus/
```
Les photos de requête de l'évaluation (`photos_test/q01.jpg`…) sont distinctes des photos du corpus.
