"""Configurações da aplicação.

Todos os valores podem ser sobrescritos por variáveis de ambiente, o que
facilita o deploy sem alterar código.
"""
import os
import secrets
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = Path(os.environ.get("INSTANCE_DIR", BASE_DIR / "instance"))


def _load_secret_key() -> str:
    """Usa SECRET_KEY do ambiente ou gera uma chave persistente em instance/.

    Assim as sessões continuam válidas após reiniciar o servidor, sem que o
    desenvolvedor precise configurar nada para rodar localmente.
    """
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    key_file = INSTANCE_DIR / "secret_key"
    if key_file.exists():
        return key_file.read_text().strip()
    key = secrets.token_hex(32)
    key_file.write_text(key)
    try:
        key_file.chmod(0o600)
    except OSError:  # pragma: no cover - Windows
        pass
    return key


class Config:
    SECRET_KEY = None  # definido em create_app (evita gerar arquivo nos testes)

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{INSTANCE_DIR / 'catalogo.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Uploads
    UPLOAD_ROOT = BASE_DIR / "app" / "static" / "uploads"
    PRODUCT_UPLOAD_DIR = UPLOAD_ROOT / "produtos"
    LOGO_UPLOAD_DIR = UPLOAD_ROOT / "logo"
    ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", 40)) * 1024 * 1024
    IMAGE_MAX_SIZE = 1600      # lado maior da imagem principal (px)
    IMAGE_THUMB_SIZE = 560     # lado maior da miniatura (px)
    IMAGE_QUALITY = 82         # qualidade WebP

    # Sessão / segurança
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=int(os.environ.get("SESSION_HOURS", 12)))
    LOGIN_MAX_ATTEMPTS = 5
    LOGIN_LOCK_MINUTES = 10


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
