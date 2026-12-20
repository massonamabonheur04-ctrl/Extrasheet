import os

import openpyxl

from extracteur import config as cfg
from extracteur.excel import archiver_ancien_resultat, exporter_excel, texte_pages
from extracteur.storage import nouvel_etat

COLONNES = ["Client", "Total"]


def etat_exemple():
    etat = nouvel_etat(COLONNES, "m")
    etat["documents"] = {
        "sous dossier/facture é.pdf": {"statut": "ok", "valeurs": {"Client": "Dupont", "Total": "500"},
                                       "pages": {"Client": 2, "Total": 4}, "notes": []},
        "photo.png": {"statut": "ok", "valeurs": {"Client": "=1+1", "Total": 12}, "pages": {},
                      "notes": ["Aucune valeur trouvée"]},
        "casse.pdf": {"statut": "erreur", "erreur": "PDF illisible"},
    }
    return etat


def lire(chemin=None):
    return openpyxl.load_workbook(chemin or cfg.FICHIER_EXCEL).active


def test_en_tetes_et_lignes(racine):
    assert exporter_excel(etat_exemple())
    ws = lire()
    assert [c.value for c in ws[1]] == ["Fichier", "Page(s)", "Client", "Total", "Statut"]
    lignes = {r[0].value: r for r in ws.iter_rows(min_row=2)}
    assert list(lignes) == ["casse.pdf", "photo.png", "sous dossier/facture é.pdf"]   # trié
    pdf = lignes["sous dossier/facture é.pdf"]
    assert [c.value for c in pdf] == ["sous dossier/facture é.pdf", "2, 4", "Dupont", "500", "OK"]
    assert lignes["photo.png"][1].value == "Image"
    assert lignes["casse.pdf"][4].value == "ERREUR : PDF illisible"


def test_lien_vers_le_document_et_page_en_infobulle(racine):
    exporter_excel(etat_exemple())
    ws = lire()
    ligne = next(r for r in ws.iter_rows(min_row=2) if r[0].value.endswith("facture é.pdf"))
    assert ligne[0].hyperlink.target == "../documents/sous%20dossier/facture%20%C3%A9.pdf"
    assert ligne[2].comment.text == "Trouvé page 2"
    assert ligne[3].comment.text == "Trouvé page 4"


def test_une_formule_n_est_pas_executee(racine):
    exporter_excel(etat_exemple())
    ws = lire()
    cellule = next(r for r in ws.iter_rows(min_row=2) if r[0].value == "photo.png")[2]
    assert cellule.value == "=1+1" and cellule.data_type == "s"


def test_fichier_excel_ouvert_ne_bloque_pas(racine, monkeypatch):
    def refuse(*a, **k):
        raise PermissionError("fichier utilisé par Excel")

    monkeypatch.setattr(os, "replace", refuse)
    assert exporter_excel(etat_exemple()) is False
    assert not list(cfg.DOSSIER_RESULTATS.glob("*.tmp.xlsx"))     # pas de déchet laissé


def test_export_vers_un_autre_nom(racine):
    autre = cfg.DOSSIER_RESULTATS / "autre.xlsx"
    assert exporter_excel(etat_exemple(), autre) and autre.exists()


def test_texte_pages():
    assert texte_pages("a.png", {}) == "Image"
    assert texte_pages("a.pdf", {}) == ""
    assert texte_pages("a.pdf", {"pages": {"X": 3, "Y": 1, "Z": 3}}) == "1, 3"


def test_archiver_ancien_resultat(racine):
    exporter_excel(etat_exemple())
    archiver_ancien_resultat()
    assert not cfg.FICHIER_EXCEL.exists()
    assert len(list(cfg.DOSSIER_RESULTATS.glob("extraction_ancienne_*.xlsx"))) == 1
