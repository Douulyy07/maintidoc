"""Page de test : streamlit run src/recherche/app_streamlit.py"""
import sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import streamlit as st

from src.acces.controle import AccesRefuse, charger_utilisateurs
from src.recherche import moteur

st.title("MaintiDoc — recherche multimodale (L2)")
users = charger_utilisateurs()
uid = st.sidebar.selectbox("Utilisateur", list(users), format_func=lambda u: f"{u} — {users[u]['nom']}")
st.sidebar.caption("Groupes : " + ", ".join(users[uid]["groupes"]))
cfg = st.sidebar.radio("Configuration", ["texte+images", "texte"])
q = st.text_input("Question")
photo = st.file_uploader("Photo (facultative)", type=["jpg", "jpeg", "png"])
if st.button("Rechercher") and q:
    chemin = None
    if photo:
        chemin = Path(tempfile.gettempdir()) / photo.name
        chemin.write_bytes(photo.read())
    for i, r in enumerate(moteur.rechercher(q, uid, photo=str(chemin) if chemin else None, config_recherche=cfg), 1):
        st.markdown(f"**{i}. {r['document_id']} · p.{r['page']} · {r['type_element']}** — score {r['score']}")
        if r["image"]:
            st.image(r["image"], width=320)
        else:
            st.write(r["extrait"])
st.divider()
st.subheader("Test d'ouverture")
eid = st.text_input("Identifiant d'élément (ex. manuel_mon_b_p17_fig01)")
if eid:
    try:
        p = moteur.ouvrir_element(uid, eid)
        st.success(f"Accès autorisé : {p['document_id']} p.{p['page']}")
        if p.get("image"):
            st.image(p["image"])
    except AccesRefuse as e:
        st.error(f"Accès refusé : {e}")
