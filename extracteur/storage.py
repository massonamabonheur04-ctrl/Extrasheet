# -*- coding: utf-8 -*-
"""Stockage local : dossiers de travail, réglages, état de progression (reprise), liste des documents."""
import json
import os
from datetime import datetime
from pathlib import Path

from . import config as cfg


def ecrire_json_atomique(chemin, data):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(chemin.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, chemin)


def lire_json(chemin):
    try:
        with open(chemin, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        try:                                  # fichier corrompu : on le met de côté
            os.replace(chemin, chemin.with_name(chemin.name + ".corrompu"))
        except OSError:
            pass
        return None


def charger_config():
    reglages = lire_json(cfg.FICHIER_CONFIG)
    return reglages if isinstance(reglages, dict) else {}


def sauver_config(reglages):
    ecrire_json_atomique(cfg.FICHIER_CONFIG, reglages)
    try:
        os.chmod(cfg.FICHIER_CONFIG, 0o600)       # (sans effet sous Windows)
    except OSError:
        pass


def charger_etat():
    etat = lire_json(cfg.FICHIER_ETAT)
    if isinstance(etat, dict) and isinstance(etat.get("colonnes"), list) \
            and isinstance(etat.get("documents"), dict):
        return etat
    return None


def sauver_etat(etat):
    etat["maj"] = datetime.now().isoformat(timespec="seconds")
    ecrire_json_atomique(cfg.FICHIER_ETAT, etat)


def nouvel_etat(colonnes, modele):
    return {
        "version": 1,
        "cree": datetime.now().isoformat(timespec="seconds"),
        "maj": datetime.now().isoformat(timespec="seconds"),
        "modele": modele,
        "colonnes": colonnes,
        "documents": {},
    }


def assurer_dossiers():
    """
    Crée automatiquement documents/, resultats/ et session/ s'ils n'existent pas.
    Retourne True si le dossier « documents » vient d'être créé.
    Si le dossier du programme n'est pas modifiable (ex. Program Files), les dossiers
    sont créés dans « Extracteur_documents » du dossier personnel de l'utilisateur.
    """
    cree = not cfg.DOSSIER_DOCS.exists()
    try:
        for dossier in (cfg.DOSSIER_DOCS, cfg.DOSSIER_RESULTATS, cfg.DOSSIER_SESSION):
            dossier.mkdir(parents=True, exist_ok=True)
    except OSError:
        cfg.definir_racine(Path.home() / "Extracteur_documents")
        cree = not cfg.DOSSIER_DOCS.exists()
        for dossier in (cfg.DOSSIER_DOCS, cfg.DOSSIER_RESULTATS, cfg.DOSSIER_SESSION):
            dossier.mkdir(parents=True, exist_ok=True)
    return cree


def lister_documents():
    docs = []
    if not cfg.DOSSIER_DOCS.exists():
        return docs
    for p in cfg.DOSSIER_DOCS.rglob("*"):
        if p.is_file() and p.suffix.lower() in (cfg.EXT_IMAGES | cfg.EXT_PDF) \
                and not p.name.startswith(("~", ".")):
            docs.append(p)
    docs.sort(key=lambda p: str(p).lower())
    return docs


def cle_doc(chemin):
    return chemin.relative_to(cfg.DOSSIER_DOCS).as_posix()


def statut_doc(etat, chemin):
    return etat["documents"].get(cle_doc(chemin), {}).get("statut")
