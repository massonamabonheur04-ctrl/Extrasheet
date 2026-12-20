import groq
import pytest

from extracteur import groq_client
from extracteur.config import MAX_ESSAIS_RESEAU
from extracteur.errors import ArretProgramme, ReponseInvalide, RequeteTropGrosse
from extracteur.groq_client import analyser_limite, duree_depuis_texte, requete_trop_grosse
from tests.faux import erreur_api, erreur_connexion, moteur_avec, reponse_ok

MSG_TPM = ("Rate limit reached for model `m` on tokens per minute (TPM): Limit 6000, "
           "Used 5900, Requested 500. Please try again in 1.2s.")
MSG_TPD = ("Rate limit reached on tokens per day (TPD): Limit 100000, Used 99000, "
           "Requested 5000. Please try again in 3h2m10s.")
MESSAGES = [{"role": "user", "content": "x"}]


@pytest.fixture
def attentes(monkeypatch):
    """Remplace le compte à rebours par un enregistrement des durées demandées."""
    liste = []
    monkeypatch.setattr(groq_client, "attendre", lambda s, *a, **k: liste.append(s))
    return liste


@pytest.mark.parametrize("texte, attendu", [
    ("Please try again in 1m26.4s. Visit", 86.4),
    ("try again in 250ms", 0.25),
    ("try again in 2h3m1.5s", 7381.5),
    ("try again in 7.66s", 7.66),
])
def test_duree_depuis_texte(texte, attendu):
    assert duree_depuis_texte(texte) == pytest.approx(attendu)


def test_duree_absente():
    assert duree_depuis_texte("aucune indication") is None


def test_requete_trop_grosse():
    assert requete_trop_grosse("Limit 6000, Requested 9000")
    assert not requete_trop_grosse("Limit 30000, Used 28000, Requested 4000")


def test_analyser_limite_minute_avec_entete():
    e = erreur_api(groq.RateLimitError, 429, MSG_TPM, {"retry-after": "3"})
    info = analyser_limite(e)
    assert info["type"] == "TPM" and info["attente"] == 3.0


def test_analyser_limite_jour():
    e = erreur_api(groq.RateLimitError, 429, MSG_TPD)
    info = analyser_limite(e)
    assert info["type"] == "TPD" and info["attente"] > 3 * 3600


def test_analyser_limite_inconnue_attente_par_defaut():
    info = analyser_limite(erreur_api(groq.RateLimitError, 429, "trop de requêtes"))
    assert info["type"] == "?" and info["attente"] == 20.0


def test_limite_par_minute_puis_succes(attentes, capsys):
    etapes = []

    def create(**kw):
        etapes.append(1)
        if len(etapes) == 1:
            raise erreur_api(groq.RateLimitError, 429, MSG_TPM)
        return reponse_ok()

    assert moteur_avec(create).completer(MESSAGES, 100) == '{"a": 1}'
    assert attentes == [pytest.approx(2.2)]               # 1.2 s + 1 s de marge
    assert "TOKENS PAR MINUTE" in capsys.readouterr().out


def test_limite_par_jour_arrete_et_sauvegarde(attentes):
    def create(**kw):
        raise erreur_api(groq.RateLimitError, 429, MSG_TPD)

    with pytest.raises(ArretProgramme) as e:
        moteur_avec(create).completer(MESSAGES, 100)
    assert "TOKENS PAR JOUR" in str(e.value) and "Continuer l'extraction" in str(e.value)
    assert attentes == []


def test_requete_trop_volumineuse():
    def create(**kw):
        raise erreur_api(groq.APIStatusError, 413, "Request too large")

    with pytest.raises(RequeteTropGrosse):
        moteur_avec(create).completer(MESSAGES, 100)


def test_429_avec_demande_superieure_a_la_limite():
    def create(**kw):
        raise erreur_api(groq.RateLimitError, 429, "tokens per minute (TPM): Limit 6000, Requested 9000")

    with pytest.raises(RequeteTropGrosse):
        moteur_avec(create).completer(MESSAGES, 100)


def test_reseau_coupe_arret_apres_les_tentatives(attentes):
    appels = []

    def create(**kw):
        appels.append(1)
        raise erreur_connexion()

    with pytest.raises(ArretProgramme) as e:
        moteur_avec(create).completer(MESSAGES, 100)
    assert len(appels) == MAX_ESSAIS_RESEAU + 1
    assert "progression est sauvegardée" in str(e.value)


def test_serveur_indisponible_puis_succes(attentes):
    etapes = []

    def create(**kw):
        etapes.append(1)
        if len(etapes) < 3:
            raise erreur_api(groq.InternalServerError, 503, "indisponible")
        return reponse_ok("ok")

    assert moteur_avec(create).completer(MESSAGES, 100) == "ok"
    assert len(attentes) == 2


def test_cle_refusee():
    def create(**kw):
        raise erreur_api(groq.AuthenticationError, 401, "Invalid API Key")

    with pytest.raises(ArretProgramme, match="Clé API refusée"):
        moteur_avec(create).completer(MESSAGES, 100)


def test_modele_retire():
    def create(**kw):
        raise erreur_api(groq.BadRequestError, 400, "The model `m` has been decommissioned")

    with pytest.raises(ArretProgramme, match="n'est plus disponible"):
        moteur_avec(create).completer(MESSAGES, 100)


def test_parametre_refuse_est_retire_automatiquement():
    etapes = []

    def create(**kw):
        etapes.append(dict(kw))
        if "reasoning_effort" in kw:
            raise erreur_api(groq.BadRequestError, 400, "unknown parameter: reasoning_effort")
        return reponse_ok()

    moteur = moteur_avec(create)
    assert moteur.completer(MESSAGES, 100) == '{"a": 1}'
    assert moteur.params_optionnels == {} and len(etapes) == 2


def test_json_invalide_leve_reponse_invalide():
    def create(**kw):
        raise erreur_api(groq.BadRequestError, 400, "json_validate_failed: Failed to generate JSON")

    with pytest.raises(ReponseInvalide):
        moteur_avec(create).completer(MESSAGES, 100)
