import pytest
from PIL import Image, ImageDraw

try:
    import pymupdf
except ImportError:                      # anciennes versions de PyMuPDF
    import fitz as pymupdf

from extracteur import config as cfg
from extracteur.storage import assurer_dossiers


@pytest.fixture
def racine_vide(tmp_path):
    """Dossier de travail temporaire, SANS dossiers créés."""
    ancienne = cfg.BASE_DIR
    cfg.definir_racine(tmp_path)
    yield tmp_path
    cfg.definir_racine(ancienne)


@pytest.fixture
def racine(racine_vide):
    """Dossier de travail temporaire avec documents/, resultats/ et session/."""
    assurer_dossiers()
    return racine_vide


def creer_png(chemin, taille=(400, 300)):
    img = Image.new("RGB", taille, "white")
    ImageDraw.Draw(img).text((20, 20), "Facture", fill="black")
    img.save(chemin)
    return chemin


@pytest.fixture
def png(racine):
    return creer_png(cfg.DOSSIER_DOCS / "photo.png")


@pytest.fixture
def pdf_texte(racine):
    """PDF de 5 pages contenant du vrai texte."""
    doc = pymupdf.open()
    for i in range(1, 6):
        page = doc.new_page()
        page.insert_text((72, 72), f"Page numero {i} contenu du document. " * 6)
    chemin = cfg.DOSSIER_DOCS / "texte.pdf"
    doc.save(str(chemin))
    return chemin


@pytest.fixture
def pdf_scan(racine, png):
    """PDF de 4 pages composées uniquement d'une image (comme un scan)."""
    doc = pymupdf.open()
    for _ in range(4):
        page = doc.new_page()
        page.insert_image(page.rect, filename=str(png))
    chemin = cfg.DOSSIER_DOCS / "scan.pdf"
    doc.save(str(chemin))
    return chemin
