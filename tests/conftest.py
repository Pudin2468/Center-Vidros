import io

import pytest
from PIL import Image

from app import create_app
from app.config import TestConfig
from app.models import AdminUser, Category, Product, db
from app.security import throttle


@pytest.fixture()
def app(tmp_path):
    app = create_app(
        TestConfig,
        PRODUCT_UPLOAD_DIR=tmp_path / "produtos",
        LOGO_UPLOAD_DIR=tmp_path / "logo",
    )
    with app.app_context():
        box = Category(name="Box para Banheiro", slug="box-para-banheiro", position=0)
        pia = Category(name="Armários de Pia", slug="armarios-de-pia", position=1)
        db.session.add_all([box, pia])
        db.session.flush()
        acr = Category(name="Acrílico", slug="armarios-de-pia-acrilico", position=0, parent_id=pia.id)
        db.session.add(acr)
        db.session.flush()
        db.session.add_all([
            Product(title="Box Frontal Fumê", slug="box-frontal-fume", category=box,
                    glass_colors="Fumê, Incolor", finishes="Preto fosco", glass_thickness="8 mm"),
            Product(title="Armário Acrílico", slug="armario-acrilico", category=acr,
                    glass_colors="Acrílico leitoso", finishes="Branco"),
            Product(title="Box Secreto", slug="box-secreto", category=box, is_active=False),
        ])
        user = AdminUser(username="admin")
        user.set_password("senha-forte-123")
        db.session.add(user)
        db.session.commit()
    throttle._fails.clear()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def get_csrf(client):
    client.get("/admin/login")
    with client.session_transaction() as s:
        return s["_csrf"]


@pytest.fixture()
def admin(client):
    token = get_csrf(client)
    r = client.post("/admin/login", data={"username": "admin", "password": "senha-forte-123", "csrf_token": token})
    assert r.status_code == 302
    with client.session_transaction() as s:
        client.csrf = s["_csrf"]
    return client


def image_bytes(fmt="JPEG", size=(2400, 1800)):
    buf = io.BytesIO()
    Image.new("RGB", size, (120, 160, 180)).save(buf, fmt)
    buf.seek(0)
    return buf
