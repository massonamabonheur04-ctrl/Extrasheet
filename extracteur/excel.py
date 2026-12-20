# -*- coding: utf-8 -*-
"""Export du résultat vers un fichier Excel (.xlsx)."""
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import openpyxl
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import config as cfg
from .ui import coul, menu


def texte_statut(entree):
    if entree.get("statut") == "ok":
        notes = entree.get("notes") or []
        return "OK" + (" - " + " ; ".join(notes) if notes else "")
    return "ERREUR : " + str(entree.get("erreur", "inconnue"))


def texte_pages(nom, entree):
    if Path(nom).suffix.lower() in cfg.EXT_IMAGES:
        return "Image"
    pages = sorted({int(p) for p in (entree.get("pages") or {}).values()})
    return ", ".join(str(p) for p in pages)


def exporter_excel(etat, chemin=None):
    """Écrit le fichier Excel. Retourne False si le fichier est ouvert dans Excel."""
    chemin = chemin or cfg.FICHIER_EXCEL
    colonnes = etat["colonnes"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Extraction"
    entetes = [cfg.COL_FICHIER, cfg.COL_PAGES] + colonnes + [cfg.COL_STATUT]
    ws.append(entetes)

    fond_entete = PatternFill("solid", fgColor="1F4E78")
    for cellule in ws[1]:
        cellule.font = Font(bold=True, color="FFFFFF")
        cellule.fill = fond_entete
        cellule.alignment = Alignment(vertical="center", wrap_text=True)

    fond_erreur = PatternFill("solid", fgColor="FDE9E7")
    police_lien = Font(color="0563C1", underline="single")
    for nom, entree in sorted(etat["documents"].items(), key=lambda kv: kv[0].lower()):
        valeurs = entree.get("valeurs") or {}
        pages = entree.get("pages") or {}
        ligne = [nom, texte_pages(nom, entree)] + [valeurs.get(c) for c in colonnes] \
            + [texte_statut(entree)]
        ws.append(ligne)
        num = ws.max_row
        for cellule in ws[num]:
            cellule.alignment = Alignment(vertical="top", wrap_text=True)
            if isinstance(cellule.value, str) and cellule.value.startswith("="):
                cellule.data_type = "s"               # évite l'interprétation en formule
            if entree.get("statut") != "ok":
                cellule.fill = fond_erreur
        # Lien cliquable vers le document source (chemin relatif au fichier Excel)
        try:
            lien = os.path.relpath(cfg.DOSSIER_DOCS / nom, chemin.parent).replace("\\", "/")
            cel = ws.cell(row=num, column=1)
            cel.hyperlink = quote(lien, safe="/")
            cel.font = police_lien
        except (ValueError, OSError):
            pass
        # Page où chaque valeur a été trouvée (infobulle sur la cellule)
        for idx, c in enumerate(colonnes):
            if c in pages and valeurs.get(c) is not None:
                ws.cell(row=num, column=3 + idx).comment = Comment(f"Trouvé page {pages[c]}", "Extracteur")

    for i, titre in enumerate(entetes, 1):
        largeur = len(str(titre))
        for (cellule,) in ws.iter_rows(min_row=2, min_col=i, max_col=i):
            if cellule.value is not None:
                largeur = max(largeur, min(len(str(cellule.value)), 60))
        ws.column_dimensions[get_column_letter(i)].width = max(12, min(60, largeur + 2))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(chemin.stem + ".tmp.xlsx")
    wb.save(tmp)
    try:
        os.replace(tmp, chemin)
        return True
    except PermissionError:
        try:
            tmp.unlink()
        except OSError:
            pass
        return False


def exporter_final(etat):
    """Export final ; si Excel verrouille le fichier, on propose de réessayer."""
    while not exporter_excel(etat):
        print(coul("\nLe fichier Excel est ouvert dans un autre programme "
                   "et ne peut pas être mis à jour.", "yellow"))
        choix = menu("Que faire ?", ["Réessayer (après avoir fermé le fichier Excel)",
                                     "Enregistrer sous un autre nom"])
        if choix == 1:
            alt = cfg.FICHIER_EXCEL.with_name(f"extraction_{datetime.now():%Y%m%d_%H%M%S}.xlsx")
            exporter_excel(etat, alt)
            return alt
    return cfg.FICHIER_EXCEL


def archiver_ancien_resultat():
    if cfg.FICHIER_EXCEL.exists():
        nouveau = cfg.FICHIER_EXCEL.with_name(f"extraction_ancienne_{datetime.now():%Y%m%d_%H%M%S}.xlsx")
        try:
            cfg.FICHIER_EXCEL.rename(nouveau)
        except OSError:
            pass


def ouvrir_fichier(chemin):
    try:
        if os.name == "nt":
            os.startfile(str(chemin))                    # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(chemin)])
        else:
            subprocess.Popen(["xdg-open", str(chemin)])
    except Exception as e:
        print(coul(f"Impossible d'ouvrir le fichier : {e}", "red"))
