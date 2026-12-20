# -*- coding: utf-8 -*-
"""Lecture des documents : images et PDF découpés en morceaux envoyables au modèle."""
import base64
import io

from PIL import Image, ImageOps

try:
    import pymupdf
except ImportError:                       # anciennes versions de PyMuPDF
    import fitz as pymupdf

from . import config as cfg
from .errors import ErreurDocument


def preparer_image(donnees, cote_max=cfg.COTE_IMAGE_MAX):
    """Image -> JPEG réduit, encodé en base64 (reste sous la limite de 4 Mo)."""
    try:
        img = Image.open(io.BytesIO(donnees))
        img.load()
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA")
            fond = Image.new("RGB", img.size, (255, 255, 255))
            fond.paste(img, mask=img.split()[-1])
            img = fond
        elif img.mode != "RGB":
            img = img.convert("RGB")
        qualite = 85
        while True:
            copie = img.copy()
            copie.thumbnail((cote_max, cote_max))
            tampon = io.BytesIO()
            copie.save(tampon, "JPEG", quality=qualite, optimize=True)
            if tampon.tell() <= 2_800_000 or cote_max <= 400:
                break
            cote_max = int(cote_max * 0.75)
        return base64.b64encode(tampon.getvalue()).decode("ascii")
    except ErreurDocument:
        raise
    except Exception as e:
        raise ErreurDocument(f"Image illisible ou corrompue ({e})")


def decouper_texte(texte, taille):
    morceaux, pos, n = [], 0, len(texte)
    while pos < n:
        fin = min(n, pos + taille)
        if fin < n:
            coupe = texte.rfind("\n", pos + taille // 2, fin)
            if coupe != -1:
                fin = coupe + 1
        morceaux.append(texte[pos:fin])
        pos = fin
    return morceaux


def decouper_pages(textes, taille):
    """textes[i] = texte de la page i+1. Retourne [(texte_du_morceau, [pages])]."""
    morceaux, courant, pages, longueur = [], [], [], 0

    def vider():
        nonlocal courant, pages, longueur
        if courant:
            morceaux.append(("\n\n".join(courant), pages))
        courant, pages, longueur = [], [], 0

    for num, texte in enumerate(textes, 1):
        if not texte:
            continue
        for j, bloc in enumerate(decouper_texte(texte, taille)):
            entete = f"--- Page {num} ---" if j == 0 else f"--- Page {num} (suite) ---"
            piece = f"{entete}\n{bloc}"
            if courant and longueur + len(piece) > taille:
                vider()
            courant.append(piece)
            if num not in pages:
                pages.append(num)
            longueur += len(piece)
    vider()
    return morceaux


def generer_morceaux(chemin, echelle, notes):
    """
    Produit les « morceaux » à envoyer au modèle :
      {"type": "texte",  "texte": "..."}      (PDF avec texte sélectionnable)
      {"type": "images", "images": [b64...]}  (image seule ou PDF scanné)
    `echelle` < 1 réduit la taille (utilisé si la limite de tokens est trop basse).
    """
    ext = chemin.suffix.lower()
    cote = max(500, int(cfg.COTE_IMAGE_MAX * echelle))

    if ext in cfg.EXT_IMAGES:
        try:
            donnees = chemin.read_bytes()
        except OSError as e:
            raise ErreurDocument(f"Lecture impossible : {e}")
        yield {"type": "images", "images": [preparer_image(donnees, cote)],
               "pdf": False, "pages": []}
        return

    try:
        doc = pymupdf.open(str(chemin))
    except Exception as e:
        raise ErreurDocument(f"PDF illisible ({e})")
    try:
        if getattr(doc, "needs_pass", False):
            raise ErreurDocument("PDF protégé par mot de passe")
        nb = doc.page_count
        if nb == 0:
            raise ErreurDocument("PDF vide")
        limite = min(nb, cfg.MAX_PAGES_PDF)
        if nb > limite:
            notes.append(f"Seules les {limite} premières pages sur {nb} ont été analysées")

        textes = []
        for i in range(limite):
            try:
                textes.append(doc[i].get_text("text").strip())
            except Exception:
                textes.append("")
        total = sum(len(t) for t in textes)

        if total >= 100 and total / limite >= 40:            # PDF avec vrai texte
            for texte, pages in decouper_pages(textes, max(1500, int(cfg.TAILLE_TEXTE * echelle))):
                yield {"type": "texte", "texte": texte, "pdf": True, "pages": pages}
        else:                                                # PDF scanné -> images
            par = max(1, int(cfg.IMAGES_PAR_REQUETE * echelle))
            zoom = max(1.0, 2.0 * echelle)
            for debut in range(0, limite, par):
                images = []
                for i in range(debut, min(limite, debut + par)):
                    try:
                        pix = doc[i].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
                        images.append(preparer_image(pix.tobytes("png"), cote))
                    except ErreurDocument:
                        raise
                    except Exception as e:
                        raise ErreurDocument(f"Rendu de la page {i + 1} impossible ({e})")
                yield {"type": "images", "images": images, "pdf": True,
                       "pages": list(range(debut + 1, min(limite, debut + par) + 1))}
    finally:
        doc.close()
