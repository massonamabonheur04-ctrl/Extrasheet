# -*- coding: utf-8 -*-
"""Application : menu principal et déroulement de l'extraction (lancer / continuer)."""
import shutil
import time
from datetime import datetime

from . import config as cfg
from .errors import ArretProgramme, ErreurDocument
from .excel import archiver_ancien_resultat, exporter_excel, exporter_final, ouvrir_fichier
from .extraction import est_vide, parser_colonnes, traiter_document
from .groq_client import MoteurGroq, verifier_cle
from .storage import assurer_dossiers, charger_config, charger_etat, cle_doc, lister_documents, nouvel_etat, sauver_config, sauver_etat, statut_doc
from .ui import banniere, coul, menu, pause, saisir


def resume_valeurs(valeurs, largeur):
    morceaux = [f"{k}: {str(v).replace(chr(10), ' ')}" for k, v in valeurs.items() if not est_vide(v)]
    if not morceaux:
        return "(aucune valeur trouvée)"
    s = " | ".join(morceaux)
    return s if len(s) <= largeur else s[:max(10, largeur - 3)] + "..."


def choisir_modele(ids, modele_souhaite):
    exclus = ("whisper", "guard", "tts", "orpheus", "playai", "embed")
    candidats = [i for i in ids if not any(x in i.lower() for x in exclus)]
    candidats.sort(key=lambda i: (not any(k in i.lower() for k in ("vl", "vision", "qwen", "llama-4",
                                                                   "scout", "maverick", "muse")), i))
    candidats = candidats[:12]
    if not candidats:
        return modele_souhaite
    print(coul(f"\nLe modèle « {modele_souhaite} » n'est pas disponible avec votre clé.", "yellow"))
    print("Choisissez un modèle capable de lire les images (vision) :\n")
    options = candidats + ["Annuler"]
    i = menu("Modèles disponibles", options)
    return None if i == len(candidats) else candidats[i]


def obtenir_moteur(etat=None):
    reglages = charger_config()
    cle_sauvee = reglages.get("cle_api") or ""
    cle = ""
    if cle_sauvee:
        masque = cle_sauvee[:4] + "..." + cle_sauvee[-4:]
        choix = menu(f"Une clé API Groq est enregistrée ({masque}).",
                     ["Utiliser cette clé", "Saisir une autre clé", "Annuler"])
        if choix == 2:
            return None
        if choix == 0:
            cle = cle_sauvee
        print()

    ids = []
    while True:
        if not cle:
            print("Entrez votre clé API Groq (à créer sur https://console.groq.com/keys).")
            print(coul("Laissez vide pour annuler.", "dim"))
            cle = saisir("Clé API Groq : ").strip().strip("\"'")
            if not cle:
                return None
        print(coul("Vérification de la clé...", "dim"))
        statut, ids = verifier_cle(cle)
        if statut == "ok":
            break
        if statut == "invalide":
            print(coul("Clé refusée par Groq (invalide ou révoquée). Réessayez.\n", "red"))
            cle = ""
            continue
        if statut == "reseau":
            print(coul("Impossible de joindre Groq. Vérifiez votre connexion Internet.", "red"))
            pause()
            return None
        print(coul(f"Erreur lors de la vérification de la clé : {ids}", "red"))
        pause()
        return None
    print(coul("Clé valide.\n", "green"))

    if cle != cle_sauvee:
        if menu("Mémoriser cette clé sur cet ordinateur (fichier session/config.json) ?",
                ["Oui, ne plus la redemander", "Non"]) == 0:
            reglages["cle_api"] = cle
            sauver_config(reglages)
        print()

    modele = (etat or {}).get("modele") or reglages.get("modele") or cfg.MODELE_PAR_DEFAUT
    if ids and modele not in ids:
        modele = choisir_modele(ids, modele)
        if modele is None:
            return None
        reglages["modele"] = modele
        sauver_config(reglages)
        print()
    return MoteurGroq(cle, modele)


def demander_colonnes():
    while True:
        banniere()
        print(coul("Quels éléments voulez-vous extraire de chaque document ?", "bold"))
        print("Séparez-les par des virgules : chaque élément deviendra une colonne Excel.")
        print(coul("Exemple : Numéro de facture, Date, Nom du client, Montant total\n", "dim"))
        saisie = saisir("Éléments à extraire : ")
        colonnes = parser_colonnes(saisie)
        if not colonnes:
            print(coul("\nAucun élément saisi.", "red"))
            if menu("Que faire ?", ["Ressaisir", "Annuler"]) == 1:
                return None
            continue
        print("\nColonnes qui seront créées :")
        for i, c in enumerate(colonnes, 1):
            print(f"  {i:>2}. {c}")
        print()
        choix = menu("Confirmer ces colonnes ?", ["Oui, continuer", "Modifier", "Annuler"])
        if choix == 0:
            return colonnes
        if choix == 2:
            return None


def executer_extraction(moteur, etat):
    docs = lister_documents()
    total = len(docs)
    a_traiter = [p for p in docs if statut_doc(etat, p) != "ok"]
    deja = total - len(a_traiter)
    largeur = max(40, shutil.get_terminal_size((100, 20)).columns - 8)

    banniere()
    print(f"Modèle   : {moteur.modele}")
    print(f"Colonnes : {', '.join(etat['colonnes'])}")
    print(f"Documents: {total} au total, {deja} déjà traité(s), {len(a_traiter)} à traiter")
    print(coul("Ctrl+C à tout moment pour interrompre : la progression est sauvegardée.\n", "dim"))

    arret = None
    interrompu = False
    avert_excel = False
    try:
        for i, chemin in enumerate(a_traiter, 1):
            nom = cle_doc(chemin)
            print(f"[{deja + i}/{total}] {coul(nom, 'bold')}")
            debut = time.time()
            try:
                valeurs, notes, pages = traiter_document(moteur, chemin, etat["colonnes"])
                etat["documents"][nom] = {"statut": "ok", "valeurs": valeurs, "pages": pages,
                                          "notes": notes,
                                          "date": datetime.now().isoformat(timespec="seconds")}
                print(f"    {coul('OK', 'green')} ({time.time() - debut:.1f}s) "
                      f"{resume_valeurs(valeurs, largeur)}")
                if pages:
                    print(coul("    pages : " + ", ".join(str(x) for x in sorted(set(pages.values()))), "dim"))
                for n in notes:
                    print(coul(f"    ! {n}", "yellow"))
            except ErreurDocument as e:
                etat["documents"][nom] = {"statut": "erreur", "erreur": str(e),
                                          "date": datetime.now().isoformat(timespec="seconds")}
                print(f"    {coul('ERREUR', 'red')} {e}")
            except ArretProgramme:
                raise
            except Exception as e:                         # bug imprévu : on n'arrête pas tout
                etat["documents"][nom] = {"statut": "erreur", "erreur": f"Erreur inattendue : {e}",
                                          "date": datetime.now().isoformat(timespec="seconds")}
                print(f"    {coul('ERREUR', 'red')} inattendue : {e}")
            sauver_etat(etat)
            if not exporter_excel(etat) and not avert_excel:
                avert_excel = True
                print(coul("    ! Le fichier Excel est ouvert : il sera mis à jour à la fin "
                           "(fermez-le pour éviter tout blocage).", "yellow"))
    except ArretProgramme as e:
        arret = str(e)
        print(f"\n{coul('ARRÊT', 'red')} {e}")
    except KeyboardInterrupt:
        interrompu = True
        print("\n\n" + coul("Extraction interrompue par l'utilisateur.", "yellow"))
    terminer_extraction(etat, docs, arret, interrompu)


def terminer_extraction(etat, docs, arret, interrompu):
    noms = [cle_doc(p) for p in docs]
    ok = [n for n in noms if etat["documents"].get(n, {}).get("statut") == "ok"]
    erreurs = [n for n in noms if etat["documents"].get(n, {}).get("statut") == "erreur"]
    restants = len(noms) - len(ok) - len(erreurs)

    sauver_etat(etat)
    print()
    chemin_excel = exporter_final(etat)

    print(coul("=" * 62, "cyan"))
    if arret or interrompu:
        print(coul("Progression sauvegardée.", "yellow"))
        print("Relancez le programme puis choisissez « Continuer l'extraction » pour reprendre.")
    else:
        print(coul("Extraction terminée.", "green"))
    print(f"  Documents réussis   : {len(ok)}/{len(noms)}")
    if erreurs:
        print(f"  Documents en erreur : {len(erreurs)} (réessayés via « Continuer l'extraction »)")
        for n in erreurs[:10]:
            print(coul(f"    - {n} : {etat['documents'][n].get('erreur', '')}", "red"))
        if len(erreurs) > 10:
            print(f"    ... et {len(erreurs) - 10} autre(s) (voir la colonne Statut dans Excel)")
    if restants:
        print(f"  Documents restants  : {restants}")
    print(f"  Fichier Excel       : {chemin_excel}")
    print(coul("=" * 62, "cyan") + "\n")

    if menu("Et maintenant ?", ["Ouvrir le fichier Excel", "Retour au menu"]) == 0:
        ouvrir_fichier(chemin_excel)


def lancer_extraction():
    assurer_dossiers()
    banniere()
    docs = lister_documents()
    if not docs:
        print(coul("Aucun document (PDF ou image) trouvé dans le dossier :", "red"))
        print(f"  {cfg.DOSSIER_DOCS}\n")
        print("Placez-y vos fichiers puis revenez ici.")
        pause()
        return

    if charger_etat():
        print(coul("Une extraction existe déjà.", "yellow"))
        print("En démarrer une nouvelle remplacera la progression actuelle "
              "(l'ancien fichier Excel est conservé sous un autre nom).\n")
        if menu("Démarrer une nouvelle extraction ?",
                ["Non, retour au menu", "Oui, tout recommencer"]) == 0:
            return
        banniere()

    print(f"{len(docs)} document(s) détecté(s) dans le dossier.\n")
    moteur = obtenir_moteur(None)
    if moteur is None:
        return
    colonnes = demander_colonnes()
    if colonnes is None:
        return

    archiver_ancien_resultat()
    etat = nouvel_etat(colonnes, moteur.modele)
    sauver_etat(etat)
    executer_extraction(moteur, etat)


def continuer_extraction():
    assurer_dossiers()
    banniere()
    etat = charger_etat()
    if not etat:
        print(coul("Aucune extraction à reprendre.", "yellow"))
        print("Choisissez d'abord « Lancer l'extraction ».")
        pause()
        return
    docs = lister_documents()
    if not docs:
        print(coul(f"Le dossier des documents est vide : {cfg.DOSSIER_DOCS}", "red"))
        pause()
        return
    ok = sum(1 for p in docs if statut_doc(etat, p) == "ok")
    restants = len(docs) - ok
    print(f"Colonnes : {', '.join(etat['colonnes'])}")
    print(f"Progression : {ok}/{len(docs)} document(s) déjà traité(s), {restants} restant(s).\n")

    if restants == 0:
        print(coul("Tout est déjà extrait.", "green"))
        terminer_extraction(etat, docs, None, False)
        return

    moteur = obtenir_moteur(etat)
    if moteur is None:
        return
    etat["modele"] = moteur.modele
    executer_extraction(moteur, etat)


def afficher_statut():
    docs = lister_documents()
    print(f"Dossier des documents : {cfg.DOSSIER_DOCS}")
    print(f"Documents détectés    : {len(docs)}")
    if not docs:
        print(coul("  -> Déposez vos PDF et images dans ce dossier.", "yellow"))
    etat = charger_etat()
    if etat:
        ok = sum(1 for p in docs if statut_doc(etat, p) == "ok")
        print(f"Extraction en cours   : {ok}/{len(docs)} traité(s)")
        cols = ", ".join(etat["colonnes"])
        largeur = max(40, shutil.get_terminal_size((100, 20)).columns - 26)
        print(f"Colonnes              : {cols if len(cols) <= largeur else cols[:largeur - 3] + '...'}")
    print()


def main():
    cree = assurer_dossiers()
    while True:
        banniere()
        if cree:
            print(coul("Dossier créé automatiquement pour vos documents :", "green"))
            print(f"  {cfg.DOSSIER_DOCS}")
            print("Déposez-y vos PDF et images avant de lancer l'extraction.\n")
            cree = False
        afficher_statut()
        try:
            choix = menu("Menu principal",
                         ["Lancer l'extraction", "Continuer l'extraction", "Quitter"])
        except KeyboardInterrupt:
            break
        if choix == 2:
            break
        try:
            if choix == 0:
                lancer_extraction()
            else:
                continuer_extraction()
        except KeyboardInterrupt:
            print("\n\nOpération interrompue. Si une extraction était en cours, "
                  "sa progression est sauvegardée.")
            pause()
    print("\nÀ bientôt !")
