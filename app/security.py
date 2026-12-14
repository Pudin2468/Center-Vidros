"""Proteção CSRF, autenticação do painel e limite de tentativas de login."""
from __future__ import annotations

import hmac
import secrets
import time
from functools import wraps
from threading import Lock

from flask import abort, current_app, flash, redirect, request, session, url_for

# ---------------------------------------------------------------- CSRF

def generate_csrf_token() -> str:
    token = session.get("_csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf"] = token
    return token


def csrf_protect():
    """Exige token CSRF válido em toda requisição que altera dados."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
    expected = session.get("_csrf", "")
    if not expected or not hmac.compare_digest(sent, expected):
        abort(400, description="Sessão expirada ou formulário inválido. Recarregue a página e tente novamente.")
    return None


# ---------------------------------------------------------------- Login

def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("admin.login", next=request.path))
        return view(*args, **kwargs)

    return wrapper


def login_user(user) -> None:
    csrf = session.get("_csrf")
    session.clear()  # evita fixação de sessão
    session.permanent = True
    session["admin_id"] = user.id
    session["admin_name"] = user.username
    session["_csrf"] = csrf or secrets.token_urlsafe(32)


def logout_user() -> None:
    session.clear()


class LoginThrottle:
    """Bloqueia um IP após N tentativas erradas por alguns minutos (em memória)."""

    def __init__(self):
        self._fails: dict[str, list[float]] = {}
        self._lock = Lock()

    def _window(self) -> float:
        return current_app.config["LOGIN_LOCK_MINUTES"] * 60

    def _recent(self, key: str) -> list[float]:
        now = time.time()
        fails = [t for t in self._fails.get(key, []) if now - t < self._window()]
        self._fails[key] = fails
        return fails

    def is_locked(self, key: str) -> bool:
        with self._lock:
            return len(self._recent(key)) >= current_app.config["LOGIN_MAX_ATTEMPTS"]

    def fail(self, key: str) -> None:
        with self._lock:
            self._recent(key).append(time.time())

    def reset(self, key: str) -> None:
        with self._lock:
            self._fails.pop(key, None)


throttle = LoginThrottle()


def safe_next(target: str | None) -> str:
    """Só permite redirecionar para caminhos internos do painel."""
    if target and target.startswith("/admin") and not target.startswith("//"):
        return target
    return url_for("admin.dashboard")


def flash_errors(errors: list[str]) -> None:
    for e in errors:
        flash(e, "error")
