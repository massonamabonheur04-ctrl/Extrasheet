# -*- coding: utf-8 -*-
"""Réglages du programme et emplacement des dossiers de travail."""
import os
import sys
from pathlib import Path

NOM_APP = "Extracteur de documents"

# Modèle Groq capable de lire les images. S'il disparaît du catalogue Groq,
# le programme propose automatiquement d'en choisir un autre.
MODELE_PAR_DEFAUT = "qwen/qwen3.8-27b"

IMAGES_PAR_REQUETE = 3        # nombre max d'images envoyées en une requête
MAX_PAGES_PDF = 30            # nombre max de pages analysées par PDF
TAILLE_TEXTE = 12000          # caractères de texte par requête (PDF textuel)
COTE_IMAGE_MAX = 1600         # taille max (pixels) du grand côté des images
SEUIL_ATTENTE_MAX = 15 * 60   # au-delà de 15 min d'attente imposée, on s'arrête
MAX_ESSAIS_LIMITE = 15        # tentatives max face aux limites de débit
MAX_ESSAIS_RESEAU = 5         # tentatives max face aux problèmes réseau/serveur

EXT_IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
EXT_PDF = {".pdf"}

COL_FICHIER = "Fichier"
COL_PAGES = "Page(s)"
COL_STATUT = "Statut"

VARIABLE_RACINE = "EXTRACTEUR_HOME"

# Renseignés par definir_racine() :
BASE_DIR = DOSSIER_DOCS = DOSSIER_RESULTATS = DOSSIER_SESSION = None
FICHIER_ETAT = FICHIER_CONFIG = FICHIER_EXCEL = None


def racine_par_defaut():
    """Dossier de travail : variable EXTRACTEUR_HOME, sinon à côté du .exe / du projet."""
    env = os.environ.get(VARIABLE_RACINE)
    if env:
        return Path(env).expanduser().resolve()
    if getattr(sys, "frozen", False):                       # lancé depuis le .exe
        return Path(sys.executable).resolve().parent
    projet = Path(__file__).resolve().parent.parent
    if (projet / "main.py").exists():
        return projet
    return Path.cwd()


def definir_racine(racine):
    """Fixe le dossier de travail et en déduit tous les chemins (documents, résultats...)."""
    global BASE_DIR, DOSSIER_DOCS, DOSSIER_RESULTATS, DOSSIER_SESSION
    global FICHIER_ETAT, FICHIER_CONFIG, FICHIER_EXCEL
    BASE_DIR = Path(racine)
    DOSSIER_DOCS = BASE_DIR / "documents"
    DOSSIER_RESULTATS = BASE_DIR / "resultats"
    DOSSIER_SESSION = BASE_DIR / "session"
    FICHIER_ETAT = DOSSIER_SESSION / "etat.json"
    FICHIER_CONFIG = DOSSIER_SESSION / "config.json"
    FICHIER_EXCEL = DOSSIER_RESULTATS / "extraction.xlsx"


definir_racine(racine_par_defaut())
