"""Tests de bout en bout du déroulement (faux moteur, sans réseau ni clavier)."""
import openpyxl
import pytest

from extracteur import app
from extracteur import config as cfg
from extracteur.errors import ArretProgramme, ErreurDocument
from extracteur.storage import charger_etat, nouvel_etat, sauver_etat
from tests.conftest import creer_png
from tests.faux import FauxMoteur, reponse_json


@pytest.fixture(autouse=True)
def sans_clavier(monkeypatch):
    monkeypatch.setattr(app, "menu", lambda *a, **k: 1)       # « Retour au menu »
    monkeypatch.setattr(app, "banniere", lambda: None)


@pytest.fixture
def trois_images(racine):
    for nom in "abc":
        creer_png(cfg.DOSSIER_DOCS / f"{nom}.png")
    etat = nouvel_etat(["Nom"], "faux")
    sauver_etat(etat)
    return etat


def statuts():
    return {k: v["statut"] for k, v in charger_etat()["documents"].items()}


def test_extraction_complete(trois_images):
    app.executer_extraction(FauxMoteur(lambda m, n: reponse_json(Nom=f"v{n}")), trois_images)
    assert statuts() == {"a.png": "ok", "b.png": "ok", "c.png": "ok"}
    lignes = list(openpyxl.load_workbook(cfg.FICHIER_EXCEL).active.iter_rows(min_row=2, values_only=True))
    assert [(l[0], l[2]) for l in lignes] == [("a.png", "v1"), ("b.png", "v2"), ("c.png", "v3")]


def test_coupure_puis_reprise(trois_images, capsys):
    def coupe_au_2e(messages, n):
        if n == 2:
            raise KeyboardInterrupt                       # Ctrl+C pendant le 2e document
        return reponse_json(Nom=f"v{n}")

    app.executer_extraction(FauxMoteur(coupe_au_2e), trois_images)
    assert statuts() == {"a.png": "ok"}                   # b n'est pas marqué : sera refait
    assert "Progression sauvegardée" in capsys.readouterr().out

    reprise = FauxMoteur(lambda m, n: reponse_json(Nom=f"r{n}"))
    app.executer_extraction(reprise, charger_etat())      # « Continuer l'extraction »
    assert statuts() == {"a.png": "ok", "b.png": "ok", "c.png": "ok"}
    assert len(reprise.appels) == 2                       # a n'est pas retraité


def test_limite_du_jour_arrete_et_garde_la_progression(trois_images, capsys):
    def limite(messages, n):
        if n == 2:
            raise ArretProgramme("Limite de TOKENS PAR JOUR atteinte.")
        return reponse_json(Nom="ok")

    app.executer_extraction(FauxMoteur(limite), trois_images)
    sortie = capsys.readouterr().out
    assert "TOKENS PAR JOUR" in sortie and "Continuer l'extraction" in sortie
    assert statuts() == {"a.png": "ok"}
    assert cfg.FICHIER_EXCEL.exists()                     # l'Excel partiel est quand même écrit


def test_un_document_en_erreur_n_arrete_pas_les_autres(trois_images):
    def b_echoue(messages, n):
        if n == 2:
            raise ErreurDocument("document illisible")
        return reponse_json(Nom=f"v{n}")

    app.executer_extraction(FauxMoteur(b_echoue), trois_images)
    assert statuts() == {"a.png": "ok", "b.png": "erreur", "c.png": "ok"}

    reprise = FauxMoteur(lambda m, n: reponse_json(Nom="corrige"))
    app.executer_extraction(reprise, charger_etat())      # les erreurs sont réessayées
    assert statuts() == {"a.png": "ok", "b.png": "ok", "c.png": "ok"}
    assert len(reprise.appels) == 1


def test_les_nouveaux_documents_sont_pris_en_compte_a_la_reprise(trois_images):
    app.executer_extraction(FauxMoteur(lambda m, n: reponse_json(Nom="x")), trois_images)
    creer_png(cfg.DOSSIER_DOCS / "d.png")
    reprise = FauxMoteur(lambda m, n: reponse_json(Nom="nouveau"))
    app.executer_extraction(reprise, charger_etat())
    assert len(reprise.appels) == 1 and statuts()["d.png"] == "ok"


def test_lancement_cree_le_dossier_documents(racine_vide, monkeypatch, capsys):
    monkeypatch.setattr(app, "menu", lambda *a, **k: 2)       # « Quitter »
    app.main()
    assert cfg.DOSSIER_DOCS.is_dir()
    sortie = capsys.readouterr().out
    assert "Dossier créé automatiquement" in sortie and str(cfg.DOSSIER_DOCS) in sortie


def test_pas_de_message_si_le_dossier_existe_deja(racine, monkeypatch, capsys):
    monkeypatch.setattr(app, "menu", lambda *a, **k: 2)
    app.main()
    assert "Dossier créé automatiquement" not in capsys.readouterr().out


def test_resume_valeurs():
    assert app.resume_valeurs({"A": "x\ny", "B": None}, 80) == "A: x y"
    assert app.resume_valeurs({"A": None}, 80) == "(aucune valeur trouvée)"
    assert len(app.resume_valeurs({"A": "z" * 300}, 50)) <= 50
