"""Lancement : prépare le terminal, installe les dépendances, puis démarre l'application."""
import sys
import traceback

from . import bootstrap


def lancer():
    bootstrap.preparer_terminal()
    bootstrap.installer_dependances()
    from .ui import coul, pause            # ui n'utilise que la bibliothèque standard
    try:
        from .app import main
        main()
    except Exception:
        print(coul("\nUne erreur inattendue s'est produite :\n", "red"))
        traceback.print_exc()
        pause("Appuyez sur Entrée pour fermer...")
        sys.exit(1)
