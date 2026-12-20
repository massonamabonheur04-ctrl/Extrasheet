# -*- coding: utf-8 -*-
"""Client Groq : appels à l'API, gestion des erreurs et des limites de débit (minute / jour)."""
import re

import groq
from groq import Groq

from . import config as cfg
from .errors import ArretProgramme, ErreurDocument, ReponseInvalide, RequeteTropGrosse
from .ui import attendre, coul, formater_duree


LIBELLES_LIMITES = {
    "RPM": "Limite de REQUÊTES PAR MINUTE atteinte",
    "TPM": "Limite de TOKENS PAR MINUTE atteinte",
    "RPD": "Limite de REQUÊTES PAR JOUR atteinte",
    "TPD": "Limite de TOKENS PAR JOUR atteinte",
    "?": "Limite d'utilisation de l'API Groq atteinte",
}


def texte_erreur(e):
    parties = [str(e)]
    corps = getattr(e, "body", None)
    if isinstance(corps, dict):
        err = corps.get("error", corps)
        if isinstance(err, dict):
            parties.append(str(err.get("message", "")))
            parties.append(str(err.get("code", "")))
    return " ".join(p for p in parties if p)


def message_api(e):
    corps = getattr(e, "body", None)
    if isinstance(corps, dict):
        err = corps.get("error", corps)
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])
    return str(getattr(e, "message", None) or e)


def duree_depuis_texte(texte):
    """Lit « try again in 1m26.4s » / « 7.66s » / « 250ms » / « 2h3m ». -> secondes."""
    m = re.search(r"try again in\s+((?:\d+(?:\.\d+)?(?:ms|h|m|s)\s*)+)", texte, re.I)
    if not m:
        return None
    total = 0.0
    for valeur, unite in re.findall(r"(\d+(?:\.\d+)?)(ms|h|m|s)", m.group(1)):
        total += float(valeur) * {"ms": 0.001, "h": 3600, "m": 60, "s": 1}[unite]
    return total


def analyser_limite(e):
    texte = texte_erreur(e)
    t = texte.lower()
    if "tokens per day" in t or "(tpd)" in t:
        genre = "TPD"
    elif "requests per day" in t or "(rpd)" in t:
        genre = "RPD"
    elif "tokens per minute" in t or "(tpm)" in t:
        genre = "TPM"
    elif "requests per minute" in t or "(rpm)" in t:
        genre = "RPM"
    else:
        genre = "?"
    attentes = []
    depuis_texte = duree_depuis_texte(texte)
    if depuis_texte is not None:
        attentes.append(depuis_texte)
    try:
        entetes = e.response.headers
        if entetes.get("retry-after"):
            attentes.append(float(entetes.get("retry-after")))
    except Exception:
        pass
    attente = max(attentes) if attentes else 20.0
    return {"type": genre, "attente": attente, "message": message_api(e)}


def requete_trop_grosse(texte):
    m = re.search(r"Limit\s+(\d+).*?Requested\s+(\d+)", texte, re.S)
    return bool(m) and int(m.group(2)) > int(m.group(1))


class MoteurGroq:
    def __init__(self, cle, modele):
        # max_retries=0 : c'est NOUS qui gérons les erreurs et les attentes.
        self.client = Groq(api_key=cle, timeout=120.0, max_retries=0)
        self.modele = modele
        self.json_supporte = True
        # Paramètres facultatifs (retirés automatiquement si le modèle les refuse).
        self.params_optionnels = {"reasoning_effort": "none"}

    def completer(self, messages, max_tokens, temperature=0.0, json_mode=True):
        essais_reseau = 0
        essais_limite = 0
        while True:
            params = dict(model=self.modele, messages=messages,
                          temperature=temperature, max_tokens=max_tokens)
            if json_mode and self.json_supporte:
                params["response_format"] = {"type": "json_object"}
            params.update(self.params_optionnels)
            try:
                rep = self.client.chat.completions.create(**params)
                return rep.choices[0].message.content or ""

            except groq.AuthenticationError:
                raise ArretProgramme(
                    "Clé API refusée par Groq (invalide ou révoquée). "
                    "Relancez et saisissez une clé valide.")

            except groq.PermissionDeniedError as e:
                raise ArretProgramme(f"Accès refusé par Groq (403) : {message_api(e)}")

            except groq.NotFoundError as e:
                raise ArretProgramme(
                    f"Modèle « {self.modele} » introuvable : {message_api(e)}. "
                    "Relancez pour en choisir un autre.")

            except groq.RateLimitError as e:
                texte = texte_erreur(e)
                if requete_trop_grosse(texte):
                    raise RequeteTropGrosse()
                info = analyser_limite(e)
                libelle = LIBELLES_LIMITES[info["type"]]
                essais_limite += 1
                if info["attente"] > cfg.SEUIL_ATTENTE_MAX or essais_limite > cfg.MAX_ESSAIS_LIMITE:
                    raise ArretProgramme(
                        f"{libelle}.\n"
                        f"  Nouvelle tentative possible dans environ {formater_duree(info['attente'])}.\n"
                        "  Votre progression est sauvegardée : revenez plus tard et choisissez "
                        "« Continuer l'extraction ».")
                print(f"\n  {coul('! ' + libelle, 'yellow')}")
                print(coul(f"    {info['message'][:200]}", "dim"))
                attendre(info["attente"] + 1)
                continue

            except groq.BadRequestError as e:
                texte = texte_erreur(e)
                t = texte.lower()
                if "json_validate_failed" in t:
                    raise ReponseInvalide("JSON invalide renvoyé par le modèle")
                if ("decommission" in t or "model_not_found" in t) and "model" in t:
                    raise ArretProgramme(
                        f"Le modèle « {self.modele} » n'est plus disponible : {message_api(e)}. "
                        "Relancez pour en choisir un autre.")
                if "terms" in t and "accept" in t:
                    raise ArretProgramme(
                        f"Ce modèle demande d'accepter ses conditions dans la console Groq : "
                        f"{message_api(e)}")
                if "context" in t and ("length" in t or "exceed" in t):
                    raise RequeteTropGrosse()
                retire = False
                for cle in list(self.params_optionnels):
                    if cle in t:
                        del self.params_optionnels[cle]
                        retire = True
                if retire:
                    continue
                if self.json_supporte and "response_format" in t:
                    self.json_supporte = False
                    continue
                raise ErreurDocument(f"Requête refusée par Groq : {message_api(e)}")

            except (groq.APIConnectionError, groq.InternalServerError) as e:
                essais_reseau += 1
                if essais_reseau > cfg.MAX_ESSAIS_RESEAU:
                    raise ArretProgramme(
                        "Connexion à Groq impossible (réseau coupé ou service indisponible).\n"
                        "  Votre progression est sauvegardée : vérifiez votre connexion puis "
                        "choisissez « Continuer l'extraction ».")
                pause_s = min(60, 5 * 2 ** (essais_reseau - 1))
                cause = "Problème de connexion" if isinstance(e, groq.APIConnectionError) \
                    else "Serveur Groq momentanément indisponible"
                print(f"\n  {coul('! ' + cause, 'yellow')} "
                      f"(tentative {essais_reseau}/{cfg.MAX_ESSAIS_RESEAU})")
                attendre(pause_s, "Nouvelle tentative dans")
                continue

            except groq.APIStatusError as e:
                code = getattr(e, "status_code", None)
                if code == 413:
                    raise RequeteTropGrosse()
                if code in (498, 499):            # capacité Groq dépassée : on patiente
                    essais_reseau += 1
                    if essais_reseau > cfg.MAX_ESSAIS_RESEAU:
                        raise ArretProgramme("Groq est surchargé. Réessayez un peu plus tard "
                                             "avec « Continuer l'extraction ».")
                    attendre(15, "Nouvelle tentative dans")
                    continue
                raise ErreurDocument(f"Erreur Groq {code} : {message_api(e)}")

    def lister_modeles(self):
        return [m.id for m in self.client.models.list().data]


def verifier_cle(cle):
    """Retourne (statut, données) avec statut in ok / invalide / reseau / erreur."""
    try:
        client = Groq(api_key=cle, timeout=30.0, max_retries=1)
        return "ok", [m.id for m in client.models.list().data]
    except groq.AuthenticationError:
        return "invalide", None
    except groq.APIConnectionError:
        return "reseau", None
    except groq.RateLimitError:
        return "ok", []                           # la clé est valide
    except groq.APIStatusError as e:
        return "erreur", message_api(e)
    except Exception as e:
        return "erreur", str(e)
