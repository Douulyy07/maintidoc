"""API FastAPI : POST /search (question + photo facultative), GET /element/{id}.
L'identité est simulée par l'en-tête X-User (utilisateurs fictifs de config/utilisateurs.yaml)."""
import tempfile

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse

from src.acces.controle import AccesRefuse
from src.recherche import moteur

app = FastAPI(title="MaintiDoc — recherche (L2)")


@app.post("/search")
async def search(question: str = Form(...), config_recherche: str = Form("texte+images"),
                 photo: UploadFile | None = File(None), x_user: str = Header(...)):
    chemin = None
    if photo is not None:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as f:
            f.write(await photo.read())
            chemin = f.name
    try:
        return {"resultats": moteur.rechercher(question, x_user, photo=chemin, config_recherche=config_recherche)}
    except AccesRefuse as e:
        raise HTTPException(403, str(e))


@app.get("/element/{element_id}")
def element(element_id: str, x_user: str = Header(...)):
    try:
        p = moteur.ouvrir_element(x_user, element_id)
    except AccesRefuse as e:
        raise HTTPException(403, str(e))
    except KeyError:
        raise HTTPException(404, "élément inconnu")
    if p.get("image"):
        return FileResponse(p["image"])
    return {"document_id": p["document_id"], "page": p["page"], "texte": p.get("texte")}
