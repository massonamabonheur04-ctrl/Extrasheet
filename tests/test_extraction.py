import pytest

from extracteur import config as cfg
from extracteur.errors import ErreurDocument, RequeteTropGrosse
from extracteur.extraction import construire_messages, traiter_document
from tests.faux import FauxMoteur, nb_images, reponse_json, texte_utilisateur

COLONNES = ["Client", "Total"]


def test_image_simple(png):
    moteur = FauxMoteur(lambda m, n: reponse_json(Client="Dupont", Total="12"))
    valeurs, notes, pages = traiter_document(moteur, png, COLONNES)
    assert valeurs == {"Client": "Dupont", "Total": "12"} and notes == [] and pages == {}
    assert len(moteur.appels) == 1 and nb_images(moteur.appels[0]) == 1


def test_pdf_texte_avec_pages(pdf_texte):
    moteur = FauxMoteur(lambda m, n: '{"Client": "Dupont", "Total": "500", '
                                     '"_pages": {"Client": 2, "Total": "page 4"}}')
    valeurs, _, pages = traiter_document(moteur, pdf_texte, COLONNES)
    assert valeurs == {"Client": "Dupont", "Total": "500"}
    assert pages == {"Client": 2, "Total": 4}


def test_le_prompt_pdf_demande_les_pages(pdf_texte):
    moteur = FauxMoteur(lambda m, n: reponse_json(Client="x", Total="y"))
    traiter_document(moteur, pdf_texte, COLONNES)
    texte = texte_utilisateur(moteur.appels[0])
    assert "_pages" in texte and "--- Page 3 ---" in texte and "1, 2, 3, 4, 5" in texte


def test_le_prompt_image_ne_demande_pas_de_pages():
    messages = construire_messages(
        {"type": "images", "images": ["AAAA"], "pdf": False, "pages": []}, COLONNES)
    assert "_pages" not in texte_utilisateur(messages)


def test_le_prompt_pdf_scanne_indique_les_pages():
    messages = construire_messages(
        {"type": "images", "images": ["A", "B"], "pdf": True, "pages": [4, 5]}, COLONNES)
    assert "pages 4, 5" in texte_utilisateur(messages)


def test_arret_des_que_tout_est_trouve(pdf_scan):
    moteur = FauxMoteur(lambda m, n: reponse_json(Client="A", Total="B"))
    traiter_document(moteur, pdf_scan, COLONNES)
    assert len(moteur.appels) == 1                    # le 2e morceau (page 4) est inutile


def test_fusion_de_plusieurs_morceaux(pdf_scan, monkeypatch):
    monkeypatch.setattr(cfg, "IMAGES_PAR_REQUETE", 1)
    reponses = {1: reponse_json(Client=None, Total=None),
                2: reponse_json(Client="Dupont", Total=None),
                3: reponse_json(Client="Autre", Total="99"),
                4: reponse_json(Client="Autre", Total="100")}
    moteur = FauxMoteur(lambda m, n: reponses[n])
    valeurs, _, pages = traiter_document(moteur, pdf_scan, COLONNES)
    assert valeurs == {"Client": "Dupont", "Total": "99"}        # première valeur non vide gardée
    assert pages == {"Client": 2, "Total": 3}                    # page = celle du morceau d'origine


def test_aucune_valeur_trouvee(png):
    moteur = FauxMoteur(lambda m, n: reponse_json(Client=None, Total=None))
    valeurs, notes, _ = traiter_document(moteur, png, COLONNES)
    assert all(v is None for v in valeurs.values()) and "Aucune valeur trouvée" in notes


def test_requete_trop_grosse_reduit_la_taille(pdf_scan):
    def reponse(messages, n):
        if nb_images(messages) > 1:
            raise RequeteTropGrosse()
        return reponse_json(Client="A", Total="B")

    moteur = FauxMoteur(reponse)
    valeurs, _, _ = traiter_document(moteur, pdf_scan, COLONNES)
    assert valeurs == {"Client": "A", "Total": "B"}
    assert [nb_images(m) for m in moteur.appels] == [3, 1]       # 3 pages, puis 1 page seule


def test_toujours_trop_grosse(png):
    def reponse(messages, n):
        raise RequeteTropGrosse()

    with pytest.raises(ErreurDocument, match="trop volumineux"):
        traiter_document(FauxMoteur(reponse), png, COLONNES)


def test_json_illisible_trois_fois(png):
    moteur = FauxMoteur(lambda m, n: "désolé, je ne peux pas")
    with pytest.raises(ErreurDocument, match="JSON exploitable"):
        traiter_document(moteur, png, COLONNES)
    assert len(moteur.appels) == 3


def test_json_illisible_puis_correct(png):
    moteur = FauxMoteur(lambda m, n: "oups" if n == 1 else reponse_json(Client="A", Total="B"))
    valeurs, _, _ = traiter_document(moteur, png, COLONNES)
    assert valeurs["Client"] == "A" and len(moteur.appels) == 2
