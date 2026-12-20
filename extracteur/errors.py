# -*- coding: utf-8 -*-
"""Exceptions internes du programme."""


class ErreurDocument(Exception):
    """Ce document-là échoue : on le note et on passe au suivant."""


class ArretProgramme(Exception):
    """Il faut arrêter toute l'extraction (progression déjà sauvegardée)."""


class RequeteTropGrosse(Exception):
    """La requête dépasse la limite de tokens du forfait : réduire la taille."""


class ReponseInvalide(Exception):
    """Le modèle n'a pas renvoyé un JSON exploitable."""
