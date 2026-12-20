@echo off
setlocal
cd /d "%~dp0"
title Creation de Extracteur.exe

echo ============================================================
echo   Creation de l'executable : Extracteur.exe
echo ============================================================
echo.

rem --- Recherche de Python ---------------------------------------------------
set "PY=python"
where python >nul 2>nul
if errorlevel 1 goto essai_py
goto python_ok
:essai_py
where py >nul 2>nul
if errorlevel 1 goto pas_python
set "PY=py -3"
:python_ok

if not exist "main.py" goto pas_script

echo [1/4] Installation des dependances...
%PY% -m pip install --upgrade pip
if errorlevel 1 goto erreur
%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto erreur

echo.
echo [2/4] Nettoyage des anciens builds...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist Extracteur.spec del /q Extracteur.spec

echo.
echo [3/4] Compilation (cela peut prendre quelques minutes)...
%PY% -m PyInstaller --noconfirm --clean --onefile --console --name Extracteur --collect-all groq --collect-all pymupdf --collect-submodules extracteur main.py
if errorlevel 1 goto erreur

echo.
echo [4/4] Termine
echo.
echo ============================================================
echo   TERMINE !
echo   Executable : dist\Extracteur.exe
echo   Au premier lancement, le programme cree lui-meme les dossiers
echo   documents, resultats et session a cote de l'executable.
echo ============================================================
echo.
pause
exit /b 0

:pas_python
echo ERREUR : Python est introuvable. Installez-le depuis https://www.python.org
echo (cochez "Add Python to PATH" pendant l'installation), puis relancez.
pause
exit /b 1

:pas_script
echo ERREUR : main.py est introuvable dans ce dossier.
pause
exit /b 1

:erreur
echo.
echo ERREUR pendant la creation de l'executable. Lisez les messages ci-dessus.
pause
exit /b 1
