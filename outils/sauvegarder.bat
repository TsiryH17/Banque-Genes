@echo off
REM Sauvegarde de la base PostgreSQL de la banque de genes.
REM Lit les identifiants dans le fichier .env : rien a saisir deux fois.
REM A planifier tous les jours (Planificateur de taches Windows).

setlocal enabledelayedexpansion
set RACINE=%~dp0..
set DOSSIER=%RACINE%\sauvegardes

if not exist "%RACINE%\.env" (
  echo Fichier .env introuvable dans %RACINE%
  exit /b 1
)

for /f "usebackq tokens=1,* delims==" %%a in (`findstr /b "DB_" "%RACINE%\.env"`) do set %%a=%%b
if "%DB_NAME%"=="" (
  echo DB_NAME absent du .env : la base est encore en SQLite, rien a sauvegarder ici.
  exit /b 1
)

if not exist "%DOSSIER%" mkdir "%DOSSIER%"
for /f %%j in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HHmm"') do set JOUR=%%j
set FICHIER=%DOSSIER%\%DB_NAME%_%JOUR%.sql

set PGPASSWORD=%DB_PASSWORD%
pg_dump -h %DB_HOST% -p %DB_PORT% -U %DB_USER% -d %DB_NAME% --clean --if-exists -f "%FICHIER%"
set CODE=%ERRORLEVEL%
set PGPASSWORD=

if not "%CODE%"=="0" (
  echo ECHEC de la sauvegarde ^(code %CODE%^) - %date% %time% >> "%DOSSIER%\journal.txt"
  exit /b %CODE%
)

echo OK %FICHIER% - %date% %time% >> "%DOSSIER%\journal.txt"
echo Sauvegarde ecrite : %FICHIER%

REM Efface les sauvegardes de plus de 30 jours.
forfiles /p "%DOSSIER%" /m *.sql /d -30 /c "cmd /c del @path" 2>nul

REM Les photos et fichiers importes ne sont pas dans la base.
robocopy "%RACINE%\media" "%DOSSIER%\media" /MIR /NJH /NJS /NFL /NDL >nul

endlocal
