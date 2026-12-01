@echo off
REM Alertes hebdomadaires aux curateurs.
REM A planifier le lundi matin (Planificateur de taches Windows).
REM Chemin du projet deduit de l'emplacement de ce fichier.

set RACINE=%~dp0..
cd /d "%RACINE%"

if exist "%RACINE%\.venv\Scripts\python.exe" (
  set PYTHON=%RACINE%\.venv\Scripts\python.exe
) else (
  set PYTHON=python
)

"%PYTHON%" manage.py envoyer_alertes
