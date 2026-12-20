import base64
import io

import pytest
from PIL import Image

from extracteur import config as cfg
from extracteur.documents import decouper_pages, decouper_texte, generer_morceaux, preparer_image
from extracteur.errors import ErreurDocument


def test_decouper_texte_ne_perd_rien():
    texte = "\n".join(f"ligne {i} " + "x" * 30 for i in range(200))
    morceaux = decouper_texte(texte, 500)
    assert "".join(morceaux) == texte and len(morceaux) > 5


def test_decouper_pages_regroupe_les_petites_pages():
    resultat = decouper_pages(["un", "deux", "trois"], 1000)
    assert len(resultat) == 1 and resultat[0][1] == [1, 2, 3]
    assert "--- Page 2 ---" in resultat[0][0]


def test_decouper_pages_separe_les_gros_documents():
    resultat = decouper_pages(["a" * 400, "b" * 400, "c" * 400], 500)
    assert [pages for _, pages in resultat] == [[1], [2], [3]]


def test_decouper_pages_page_tres_longue_repetee_avec_son_numero():
    resultat = decouper_pages(["mot " * 500], 600)
    assert len(resultat) > 1
    assert all(pages == [1] for _, pages in resultat)
    assert "--- Page 1 (suite) ---" in resultat[1][0]


def test_decouper_pages_ignore_les_pages_vides():
    assert [p for _, p in decouper_pages(["", "texte", ""], 1000)] == [[2]]


def test_preparer_image_donne_un_jpeg_base64(png):
    img = Image.open(io.BytesIO(base64.b64decode(preparer_image(png.read_bytes()))))
    assert img.format == "JPEG"


def test_preparer_image_reduit_les_grandes_images():
    grande = io.BytesIO()
    Image.new("RGB", (4000, 3000), "white").save(grande, "PNG")
    img = Image.open(io.BytesIO(base64.b64decode(preparer_image(grande.getvalue(), 1600))))
    assert max(img.size) <= 1600


def test_preparer_image_transparente():
    rgba = io.BytesIO()
    Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(rgba, "PNG")
    assert preparer_image(rgba.getvalue())


def test_preparer_image_illisible():
    with pytest.raises(ErreurDocument):
        preparer_image(b"ceci n'est pas une image")


def test_morceaux_image(png):
    (morceau,) = list(generer_morceaux(png, 1.0, []))
    assert morceau["type"] == "images" and morceau["pdf"] is False and morceau["pages"] == []


def test_morceaux_pdf_texte(pdf_texte):
    morceaux = list(generer_morceaux(pdf_texte, 1.0, []))
    assert all(m["type"] == "texte" and m["pdf"] for m in morceaux)
    assert sorted({p for m in morceaux for p in m["pages"]}) == [1, 2, 3, 4, 5]
    assert "--- Page 4 ---" in "".join(m["texte"] for m in morceaux)


def test_morceaux_pdf_scanne(pdf_scan):
    morceaux = list(generer_morceaux(pdf_scan, 1.0, []))
    assert [m["pages"] for m in morceaux] == [[1, 2, 3], [4]]    # 3 images max par requête
    assert all(m["type"] == "images" for m in morceaux)


def test_morceaux_pdf_scanne_echelle_reduite(pdf_scan):
    morceaux = list(generer_morceaux(pdf_scan, 0.5, []))
    assert [m["pages"] for m in morceaux] == [[1], [2], [3], [4]]


def test_limite_de_pages(pdf_texte, monkeypatch):
    monkeypatch.setattr(cfg, "MAX_PAGES_PDF", 2)
    notes = []
    morceaux = list(generer_morceaux(pdf_texte, 1.0, notes))
    assert {p for m in morceaux for p in m["pages"]} == {1, 2}
    assert notes == ["Seules les 2 premières pages sur 5 ont été analysées"]


def test_pdf_corrompu(racine):
    chemin = cfg.DOSSIER_DOCS / "casse.pdf"
    chemin.write_bytes(b"pas un pdf")
    with pytest.raises(ErreurDocument):
        list(generer_morceaux(chemin, 1.0, []))
