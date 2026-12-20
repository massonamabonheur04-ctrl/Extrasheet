import pytest

from extracteur.errors import ReponseInvalide
from extracteur.extraction import (analyser_reponse, est_vide, nettoyer_valeur, normaliser,
                                   parser_colonnes)


def test_parser_colonnes_separateurs():
    assert parser_colonnes("Nom, Date ; Montant\nTotal") == ["Nom", "Date", "Montant", "Total"]


def test_parser_colonnes_ignore_doublons_et_vides():
    assert parser_colonnes("Nom, nom,  , NOM,Date") == ["Nom", "Date"]


def test_parser_colonnes_noms_reserves():
    assert parser_colonnes("Fichier, Statut, Page(s)") == [
        "Fichier (extrait)", "Statut (extrait)", "Page(s) (extrait)"]


def test_parser_colonnes_limite_a_40():
    assert len(parser_colonnes(",".join(f"c{i}" for i in range(100)))) == 40


def test_normaliser():
    assert normaliser("  Numéro   de FACTURE ") == "numero de facture"


def test_est_vide():
    assert est_vide(None) and est_vide("") and est_vide(" null ") and est_vide("N/A")
    assert not est_vide("0") and not est_vide(0)


def test_nettoyer_valeur():
    assert nettoyer_valeur("  abc ") == "abc"
    assert nettoyer_valeur(12.5) == 12.5
    assert nettoyer_valeur(["a", None, "b"]) == "a ; b"
    assert nettoyer_valeur("null") is None
    assert nettoyer_valeur(True) == "Oui"


def test_analyser_reponse_simple():
    assert analyser_reponse('{"Nom": "Dupont", "Total": 12}', ["Nom", "Total"]) == (
        {"Nom": "Dupont", "Total": 12}, {})


def test_analyser_reponse_balises_think_et_code():
    brut = '<think>je réfléchis</think>```json\n{"Nom": "Dupont"}\n```'
    assert analyser_reponse(brut, ["Nom"])[0] == {"Nom": "Dupont"}


def test_analyser_reponse_texte_autour_du_json():
    assert analyser_reponse('Voici : {"Nom": "A"} merci', ["Nom"])[0] == {"Nom": "A"}


def test_analyser_reponse_cles_approximatives():
    valeurs, _ = analyser_reponse('{"numero de facture": "F-1"}', ["Numéro de facture"])
    assert valeurs == {"Numéro de facture": "F-1"}


def test_analyser_reponse_champ_absent():
    assert analyser_reponse('{"Nom": "A"}', ["Nom", "Date"])[0] == {"Nom": "A", "Date": None}


@pytest.mark.parametrize("brut", ["", "pas du json", "[1, 2]", "<think>coupé"])
def test_analyser_reponse_invalide(brut):
    with pytest.raises(ReponseInvalide):
        analyser_reponse(brut, ["Nom"])


def test_pages_valides_uniquement():
    brut = '{"A": "x", "B": "y", "_pages": {"A": 2, "B": "page 9"}}'
    valeurs, pages = analyser_reponse(brut, ["A", "B"], [1, 2])
    assert valeurs == {"A": "x", "B": "y"}
    assert pages == {"A": 2}                      # la page 9 n'existe pas : ignorée


def test_page_unique_deduite():
    _, pages = analyser_reponse('{"A": "x"}', ["A"], [3])
    assert pages == {"A": 3}


def test_pas_de_page_pour_une_valeur_vide():
    _, pages = analyser_reponse('{"A": null, "_pages": {"A": 1}}', ["A"], [1, 2])
    assert pages == {}


def test_pas_de_pages_pour_une_image():
    _, pages = analyser_reponse('{"A": "x", "_pages": {"A": 1}}', ["A"], None)
    assert pages == {}
