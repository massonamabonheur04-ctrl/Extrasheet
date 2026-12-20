# -*- coding: utf-8 -*-
"""Préparation du terminal et installation automatique des dépendances (bibliothèque standard uniquement)."""
import importlib
import importlib.util
import os
import subprocess
import sys
import time

from .ui import coul


DEPENDANCES = [
    (("groq",), "groq"),
    (("openpyxl",), "openpyxl"),
    (("pymupdf", "fitz"), "pymupdf"),
    (("PIL",), "pillow"),
]


def preparer_terminal():
    if os.name == "nt":
        os.system("")                       # active les codes ANSI sous Windows 10+
        try:
            os.system("chcp 65001 >nul")
        except Exception:
            pass
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _module_present(noms):
    for nom in noms:
        try:
            if importlib.util.find_spec(nom) is not None:
                return True
        except (ImportError, ValueError):
            pass
    return False


def installer_dependances():
    """Au premier lancement : installe ce qui manque (ignoré dans le .exe)."""
    if getattr(sys, "frozen", False):
        return
    manquants = [pip for modules, pip in DEPENDANCES if not _module_present(modules)]
    if not manquants:
        return
    print(coul("Première utilisation : installation des dépendances nécessaires...", "cyan"))
    print("  " + ", ".join(manquants) + "\n")
    commande = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *manquants]
    try:
        subprocess.check_call(commande)
    except (subprocess.CalledProcessError, OSError):
        print(coul("\nL'installation automatique a échoué.", "red"))
        print("Installez-les à la main avec :")
        print("  " + " ".join(commande[:-len(manquants)]) + " " + " ".join(manquants))
        try:
            input("\nAppuyez sur Entrée pour quitter...")
        except EOFError:
            pass
        sys.exit(1)
    importlib.invalidate_caches()
    print(coul("\nDépendances installées.\n", "green"))
    time.sleep(1)
