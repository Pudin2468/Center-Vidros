"""Catálogo Digital para Vidraçaria — fábrica da aplicação Flask."""
from __future__ import annotations

import click
from flask import Flask, render_template, request, url_for

from .config import Config, _load_secret_key
from .models import AdminUser, Setting, db
from .security import csrf_protect, generate_csrf_token
from .utils import whatsapp_link


def create_app(config_class: type = Config, **overrides) -> Flask:
    app = Flask(__name__, instance_path=str(_instance_dir()))
    app.config.from_object(config_class)
    app.config.update(overrides)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = _load_secret_key()

    for key in ("PRODUCT_UPLOAD_DIR", "LOGO_UPLOAD_DIR"):
        _mkdir(app.config[key])

    db.init_app(app)
    with app.app_context():
        db.create_all()

    from .routes.admin import bp as admin_bp
    from .routes.public import bp as public_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)

    app.before_request(csrf_protect)
    _register_template_helpers(app)
    _register_error_handlers(app)
    _register_security_headers(app)
    _register_cli(app)
    return app


def _instance_dir():
    from .config import INSTANCE_DIR

    _mkdir(INSTANCE_DIR)
    return INSTANCE_DIR


def _mkdir(path) -> None:
    from pathlib import Path

    Path(path).mkdir(parents=True, exist_ok=True)


def _register_template_helpers(app: Flask) -> None:
    @app.context_processor
    def inject_globals():
        settings = Setting.get_all()
        logo_url = (
            url_for("static", filename=f"uploads/logo/{settings['logo']}")
            if settings.get("logo")
            else None
        )
        return {
            "settings": settings,
            "logo_url": logo_url,
            "csrf_token": generate_csrf_token,
            "whatsapp_link": whatsapp_link,
        }

    @app.template_filter("product_img")
    def product_img(filename: str) -> str:
        return url_for("static", filename=f"uploads/produtos/{filename}")


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(404)
    def not_found(_e):
        return render_template("public/error.html", code=404,
                               message="Página não encontrada."), 404

    @app.errorhandler(413)
    def too_large(_e):
        mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return render_template("public/error.html", code=413,
                               message=f"Envio muito grande. Limite total: {mb} MB."), 413

    @app.errorhandler(400)
    def bad_request(e):
        return render_template("public/error.html", code=400,
                               message=getattr(e, "description", "Requisição inválida.")), 400


def _register_security_headers(app: Flask) -> None:
    @app.after_request
    def headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.path.startswith("/admin"):
            resp.headers["Cache-Control"] = "no-store"
        return resp


def _register_cli(app: Flask) -> None:
    @app.cli.command("seed")
    @click.option("--reset", is_flag=True, help="Apaga o banco e os uploads antes de popular.")
    def seed_command(reset: bool):
        """Popula o banco com categorias e produtos de exemplo."""
        from .seed_data import run_seed

        run_seed(reset=reset)

    @app.cli.command("set-password")
    @click.argument("username", default="admin")
    @click.password_option()
    def set_password(username: str, password: str):
        """Cria o usuário admin ou altera sua senha."""
        user = AdminUser.query.filter_by(username=username).first()
        if user is None:
            user = AdminUser(username=username)
            db.session.add(user)
        user.set_password(password)
        db.session.commit()
        click.echo(f"Senha do usuário '{username}' definida.")
