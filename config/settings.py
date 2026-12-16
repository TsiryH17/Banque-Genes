"""Configuration du projet « Semences FOFIFA »."""
import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _charger_env():
    """Lit le fichier .env à la racine, s'il existe.

    Les variables déjà présentes dans l'environnement gagnent : en production
    on les définit sur le serveur, et le .env du poste ne doit pas les écraser.
    """
    fichier = BASE_DIR / ".env"
    if not fichier.exists():
        return
    for ligne in fichier.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, _, valeur = ligne.partition("=")
        cle, valeur = cle.strip(), valeur.strip().strip('"').strip("'")
        os.environ.setdefault(cle, valeur)


_charger_env()


def env(cle, defaut=None):
    valeur = os.environ.get(cle, defaut)
    return valeur if valeur not in ("", None) else defaut


SECRET_KEY = env("SECRET_KEY", "dev-uniquement-a-remplacer-en-production")
DEBUG = env("DEBUG", "1") == "1"
ALLOWED_HOSTS = env("ALLOWED_HOSTS", "*").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "django_filters",
    "corsheaders",
    "apps.core",
    "apps.referentiels",
    "apps.conservation",
    "apps.imports",
    "apps.ventes",
    "apps.distribution",
    "apps.semences",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

# PostgreSQL en production ; SQLite par défaut pour démarrer sans installation.
if env("DB_NAME"):
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME"),
        "USER": env("DB_USER", "postgres"),
        "PASSWORD": env("DB_PASSWORD", ""),
        "HOST": env("DB_HOST", "localhost"),
        "PORT": env("DB_PORT", "5432"),
        # Garde la connexion ouverte 10 min : PostgreSQL coûte plus cher à
        # ouvrir que SQLite, et le back office enchaîne les petites requêtes.
        "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "600")),
    }}
else:
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }}

AUTH_USER_MODEL = "core.Utilisateur"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Indian/Antananarivo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Demandes d'accès : qui peut en déposer une, et à quel rythme.
# Vide = tous les courriels acceptés. Renseignez le domaine du FOFIFA dès
# qu'il existe : « fofifa.mg », ou plusieurs séparés par des virgules.
DOMAINES_COURRIEL_AUTORISES = [
    domaine.strip().lower().lstrip("@")
    for domaine in env("DOMAINES_COURRIEL_AUTORISES", "").split(",")
    if domaine.strip()
]

SIMPLE_JWT = {
    # Réglable pour les tests : un accès très court permet de vérifier que le
    # renouvellement fonctionne sans attendre cinq minutes.
    "ACCESS_TOKEN_LIFETIME": timedelta(
        seconds=int(env("DUREE_JETON_ACCES_S", "300"))),
    # Sans cela, « dernière connexion » reste vide pour tout le monde :
    # l'authentification par jeton ne touche pas au champ par défaut, et
    # l'écran Comptes afficherait « jamais » pour des gens qui se connectent
    # chaque matin.
    "UPDATE_LAST_LOGIN": True,
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.Pagination",
    "PAGE_SIZE": 50,
    # Le dépôt d'une demande d'accès est la seule écriture ouverte à tous :
    # sans limite, on noierait l'écran de l'administrateur en une minute.
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        # Un bureau entier partage souvent une seule adresse IP : trop bas,
        # la limite bloquerait une équipe qui s'inscrit le même matin.
        "demande_acces": env("LIMITE_DEMANDES_ACCES", "20/hour"),
        "declarer_paiement": env("LIMITE_DECLARATIONS_PAIEMENT", "12/hour"),
    },
}

CORS_ALLOWED_ORIGINS = env("CORS_ORIGINS", "http://localhost:5173").split(",")

# --- Messages aux clients ---------------------------------------------------
# En développement, les courriels s'affichent dans le terminal et les SMS dans
# le journal : rien n'est réellement envoyé, et rien n'est à configurer.
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env("EMAIL_USE_TLS", "1") == "1"
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "semences@fofifa.mg")

# Passerelle SMS : chemin d'une classe exposant `envoyer(numero, texte)`.
# Vide = la passerelle de développement, qui écrit dans le journal.
PASSERELLE_SMS = env("PASSERELLE_SMS", "")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"notifications": {"handlers": ["console"], "level": "INFO"}},
}

# --- Règles métier paramétrables -------------------------------------------
# Taux de germination en dessous duquel un lot est signalé et bloqué à la sortie.
SEUIL_GERMINATION_DEFAUT = int(env("SEUIL_GERMINATION", "75"))
# Quantité minimale (en nombre d'individus) sous laquelle un lot est signalé.
SEUIL_QUANTITE_CRITIQUE = int(env("SEUIL_QUANTITE_CRITIQUE", "5"))
# Nombre d'années entre deux tests de viabilité.
PERIODICITE_TEST_VIABILITE_ANS = int(env("PERIODICITE_TEST_VIABILITE_ANS", "3"))
# Entre la dernière récolte d'un plan de multiplication et la livraison :
# séchage, tri, test de germination, ensachage. Un plan qui récolte la veille
# de la livraison livre de la semence humide et non contrôlée.
DELAI_CONDITIONNEMENT_JOURS = int(env("DELAI_CONDITIONNEMENT_JOURS", "45"))
