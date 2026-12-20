import json
import shutil
from pathlib import Path

from extracteur import config as cfg
from extracteur.storage import (assurer_dossiers, charger_config, charger_etat, cle_doc,
                                lister_documents, nouvel_etat, sauver_config, sauver_etat,
                                statut_doc)
from tests.conftest import creer_png


def test_dossiers_crees_automatiquement(racine_vide):
    assert not cfg.DOSSIER_DOCS.exists()
    assert assurer_dossiers() is True                 # « documents » vient d'être créé
    for dossier in (cfg.DOSSIER_DOCS, cfg.DOSSIER_RESULTATS, cfg.DOSSIER_SESSION):
        assert dossier.is_dir()
    assert assurer_dossiers() is False                # déjà là : rien à signaler


def test_dossier_recree_s_il_est_supprime(racine):
    shutil.rmtree(cfg.DOSSIER_DOCS)
    assert assurer_dossiers() is True
    assert cfg.DOSSIER_DOCS.is_dir()


def test_repli_vers_le_dossier_personnel(racine_vide, monkeypatch):
    bloque = racine_vide / "fichier_bloquant"
    bloque.write_text("")                              # impossible de créer un dossier dedans
    cfg.definir_racine(bloque / "sous-dossier")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: racine_vide / "home"))
    assurer_dossiers()
    assert cfg.BASE_DIR == racine_vide / "home" / "Extracteur_documents"
    assert cfg.DOSSIER_DOCS.is_dir()


def test_racine_par_defaut_via_variable_d_environnement(tmp_path, monkeypatch):
    monkeypatch.setenv(cfg.VARIABLE_RACINE, str(tmp_path))
    assert cfg.racine_par_defaut() == tmp_path.resolve()


def test_lister_documents_filtre_et_trie(racine):
    for nom in ("b.PNG", "a.pdf", "c.txt", "~temp.pdf", ".cache.png", "z.docx"):
        (cfg.DOSSIER_DOCS / nom).write_bytes(b"x")
    (cfg.DOSSIER_DOCS / "sous").mkdir()
    creer_png(cfg.DOSSIER_DOCS / "sous" / "d.jpg")
    assert [cle_doc(p) for p in lister_documents()] == ["a.pdf", "b.PNG", "sous/d.jpg"]


def test_lister_documents_sans_dossier(racine_vide):
    assert lister_documents() == []


def test_etat_aller_retour(racine):
    etat = nouvel_etat(["Nom", "Date"], "modele-x")
    etat["documents"]["a.pdf"] = {"statut": "ok", "valeurs": {"Nom": "A"}}
    sauver_etat(etat)
    relu = charger_etat()
    assert relu["colonnes"] == ["Nom", "Date"] and relu["modele"] == "modele-x"
    assert relu["documents"]["a.pdf"]["valeurs"] == {"Nom": "A"}
    assert not list(cfg.DOSSIER_SESSION.glob("*.tmp"))           # écriture atomique


def test_etat_corrompu_est_ecarte(racine):
    cfg.FICHIER_ETAT.write_text("{pas du json", encoding="utf-8")
    assert charger_etat() is None
    assert (cfg.DOSSIER_SESSION / "etat.json.corrompu").exists()


def test_etat_incomplet_refuse(racine):
    cfg.FICHIER_ETAT.write_text(json.dumps({"colonnes": []}), encoding="utf-8")
    assert charger_etat() is None


def test_statut_doc(racine, png):
    etat = nouvel_etat(["A"], "m")
    assert statut_doc(etat, png) is None
    etat["documents"]["photo.png"] = {"statut": "erreur"}
    assert statut_doc(etat, png) == "erreur"


def test_config_aller_retour(racine):
    assert charger_config() == {}
    sauver_config({"cle_api": "gsk_test", "modele": "m"})
    assert charger_config() == {"cle_api": "gsk_test", "modele": "m"}
