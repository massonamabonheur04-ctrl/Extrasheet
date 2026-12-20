# -*- coding: utf-8 -*-
"""Interface en ligne de commande : couleurs, saisie, menu à flèches, compte à rebours."""
import contextlib
import math
import os
import select
import sys
import time

from . import config as cfg


COULEURS = {
    "reset": "\033[0m", "bold": "\033[1m", "dim": "\033[2m",
    "cyan": "\033[36m", "green": "\033[32m", "red": "\033[31m", "yellow": "\033[33m",
}


def coul(texte, nom):
    return f"{COULEURS[nom]}{texte}{COULEURS['reset']}"


def effacer():
    os.system("cls" if os.name == "nt" else "clear")


def banniere():
    effacer()
    print(coul("=" * 62, "cyan"))
    print(coul(f"  {cfg.NOM_APP}", "bold") + coul("   documents -> Excel (Groq)", "dim"))
    print(coul("=" * 62, "cyan"))
    print()


def saisir(invite):
    try:
        return input(invite)
    except EOFError:
        raise KeyboardInterrupt


def pause(message="Appuyez sur Entrée pour continuer..."):
    try:
        input("\n" + coul(message, "dim"))
    except EOFError:
        pass


def formater_duree(secondes):
    secondes = int(max(0, secondes))
    h, reste = divmod(secondes, 3600)
    m, s = divmod(reste, 60)
    if h:
        return f"{h} h {m:02d} min"
    if m:
        return f"{m} min {s:02d} s"
    return f"{s} s"


def attendre(secondes, message_court="Reprise automatique dans"):
    """Compte à rebours ; Ctrl+C l'interrompt (propagé à l'appelant)."""
    secondes = max(1, int(math.ceil(secondes)))
    fin = time.time() + secondes
    try:
        while True:
            reste = int(math.ceil(fin - time.time()))
            if reste <= 0:
                break
            sys.stdout.write(
                f"\r  {coul('...', 'yellow')} {message_court} {formater_duree(reste)}"
                f"   (Ctrl+C pour interrompre)\033[K"
            )
            sys.stdout.flush()
            time.sleep(min(1.0, max(0.05, fin - time.time())))
    finally:
        sys.stdout.write("\r\033[K")
        sys.stdout.flush()


@contextlib.contextmanager
def mode_touches():
    """Sous Linux/macOS : lecture touche par touche, sans écho, pendant tout le menu."""
    if os.name == "nt":
        yield
        return
    import termios
    import tty
    fd = sys.stdin.fileno()
    ancien = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        yield
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, ancien)


def lire_touche():
    """Retourne 'haut', 'bas', 'entree', 'echap', 'ctrlc', 'autre' ou le caractère."""
    if os.name == "nt":
        import msvcrt
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            ch2 = msvcrt.getwch()
            return {"H": "haut", "P": "bas"}.get(ch2, "autre")
        if ch == "\r":
            return "entree"
        if ch == "\x03":
            return "ctrlc"
        if ch == "\x1b":
            return "echap"
        return ch
    fd = sys.stdin.fileno()
    ch = os.read(fd, 1)
    if ch == b"\x1b":
        if select.select([fd], [], [], 0.05)[0]:
            suite = os.read(fd, 2)
            return {b"[A": "haut", b"[B": "bas", b"OA": "haut", b"OB": "bas"}.get(suite, "autre")
        return "echap"
    if ch in (b"\r", b"\n"):
        return "entree"
    if ch == b"\x03":
        return "ctrlc"
    return ch.decode("utf-8", errors="ignore")


def menu(titre, options, indice=0):
    """Menu à flèches haut/bas + Entrée. Retourne l'indice choisi."""
    print(coul(titre, "bold"))
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        for i, opt in enumerate(options, 1):
            print(f"  {i}. {opt}")
        while True:
            rep = saisir("Votre choix (numéro) : ").strip()
            if rep.isdigit() and 1 <= int(rep) <= len(options):
                return int(rep) - 1
    sys.stdout.write("\033[?25l")           # cache le curseur
    try:
        with mode_touches():
            while True:
                for i, opt in enumerate(options):
                    if i == indice:
                        print(f"  {COULEURS['cyan']}{COULEURS['bold']}> {opt}{COULEURS['reset']}\033[K")
                    else:
                        print(f"    {opt}\033[K")
                print(coul("  Flèches haut/bas pour naviguer, Entrée pour valider", "dim") + "\033[K")
                sys.stdout.flush()
                touche = lire_touche()
                if touche == "haut":
                    indice = (indice - 1) % len(options)
                elif touche == "bas":
                    indice = (indice + 1) % len(options)
                elif touche == "entree":
                    return indice
                elif touche == "ctrlc":
                    raise KeyboardInterrupt
                sys.stdout.write(f"\033[{len(options) + 1}A")   # remonte pour redessiner
    finally:
        sys.stdout.write("\033[?25h")       # réaffiche le curseur
        sys.stdout.flush()
