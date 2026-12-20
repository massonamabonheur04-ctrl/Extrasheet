"""Doublures de test : faux moteur Groq et fausses erreurs de l'API (aucun appel réseau)."""
import json
from types import SimpleNamespace

import groq
import httpx

from extracteur.groq_client import MoteurGroq

_REQUETE = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")


class FauxMoteur(MoteurGroq):
    """Remplace MoteurGroq : `reponse(messages, numero_appel)` renvoie le texte du modèle."""

    def __init__(self, reponse):
        self.modele = "faux-modele"
        self.reponse = reponse
        self.appels = []

    def completer(self, messages, max_tokens, temperature=0.0, json_mode=True):
        self.appels.append(messages)
        return self.reponse(messages, len(self.appels))


def reponse_json(**valeurs):
    return json.dumps(valeurs, ensure_ascii=False)


def texte_utilisateur(messages):
    contenu = messages[1]["content"]
    return contenu if isinstance(contenu, str) else contenu[0]["text"]


def nb_images(messages):
    contenu = messages[1]["content"]
    if isinstance(contenu, str):
        return 0
    return len([x for x in contenu if x["type"] == "image_url"])


def moteur_avec(create):
    """Vrai MoteurGroq dont le client est remplacé par `create(**params)`."""
    moteur = MoteurGroq.__new__(MoteurGroq)
    moteur.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    moteur.modele = "m"
    moteur.json_supporte = True
    moteur.params_optionnels = {"reasoning_effort": "none"}
    return moteur


def reponse_ok(texte='{"a": 1}'):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=texte))])


def erreur_api(classe, statut, message, entetes=None):
    reponse = httpx.Response(statut, request=_REQUETE, headers=entetes or {},
                             json={"error": {"message": message}})
    return classe(message, response=reponse, body={"error": {"message": message}})


def erreur_connexion():
    return groq.APIConnectionError(request=_REQUETE)
