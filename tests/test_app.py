from urllib.parse import unquote

from PIL import Image

from app.models import Category, Product, ProductImage, Setting, db
from app.utils import normalize_text, split_list, whatsapp_digits

from .conftest import get_csrf, image_bytes


# ------------------------------------------------------------ utilitários

def test_utils():
    assert normalize_text("  Fumê   VERDE ") == "fume verde"
    assert split_list("Incolor, Fumê,, incolor ; Verde") == ["Incolor", "Fumê", "Verde"]
    assert whatsapp_digits("(11) 98765-4321") == "5511987654321"
    assert whatsapp_digits("+55 11 98765-4321") == "5511987654321"
    assert whatsapp_digits("+351 912 345 678") == "351912345678"


# ------------------------------------------------------------ catálogo público

def test_catalog_lists_only_active(client):
    html = client.get("/").get_data(as_text=True)
    assert "Box Frontal Fumê" in html
    assert "Armário Acrílico" in html
    assert "Box Secreto" not in html


def test_search_ignores_accents(client):
    html = client.get("/?q=fume").get_data(as_text=True)
    # o card que não corresponde é renderizado oculto (o JS filtra no cliente)
    assert '<span data-count>1</span>' in html


def test_parent_category_includes_subcategories(client):
    html = client.get("/?categoria=armarios-de-pia").get_data(as_text=True)
    assert '<span data-count>1</span>' in html
    assert "Acrílico" in html  # sub-aba


def test_product_page_and_whatsapp_link(client, app):
    with app.app_context():
        Setting.set("whatsapp", "(11) 98765-4321")
        db.session.commit()
    r = client.get("/produto/box-frontal-fume")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "https://wa.me/5511987654321?text=" in html
    assert "*Produto:* Box Frontal Fumê" in unquote(html)
    assert "Solicitar Orçamento via WhatsApp" in html


def test_partial_for_modal(client):
    html = client.get("/produto/box-frontal-fume?partial=1").get_data(as_text=True)
    assert html.lstrip().startswith("{#") is False
    assert "<html" not in html and "data-detail" in html


def test_hidden_product_404_for_public_but_visible_for_admin(client, admin):
    assert client.get("/produto/box-secreto").status_code == 200  # cliente logado
    admin.post("/admin/logout", data={"csrf_token": admin.csrf})
    assert client.get("/produto/box-secreto").status_code == 404


# ------------------------------------------------------------ autenticação e segurança

def test_admin_requires_login(client):
    r = client.get("/admin/")
    assert r.status_code == 302 and "/admin/login" in r.headers["Location"]


def test_wrong_password_and_lockout(client):
    token = get_csrf(client)
    for _ in range(5):
        r = client.post("/admin/login", data={"username": "admin", "password": "x", "csrf_token": token})
        assert r.status_code == 401
    r = client.post("/admin/login", data={"username": "admin", "password": "senha-forte-123", "csrf_token": token})
    assert r.status_code == 429


def test_csrf_required(client):
    get_csrf(client)
    r = client.post("/admin/login", data={"username": "admin", "password": "senha-forte-123"})
    assert r.status_code == 400


def test_open_redirect_blocked(client):
    token = get_csrf(client)
    r = client.post("/admin/login?next=https://evil.com", data={
        "username": "admin", "password": "senha-forte-123", "csrf_token": token})
    assert r.headers["Location"].endswith("/admin/")


# ------------------------------------------------------------ produtos

def test_create_product_with_images(admin, app):
    with app.app_context():
        cat_id = Category.query.filter_by(slug="box-para-banheiro").one().id
    r = admin.post("/admin/produtos/novo", content_type="multipart/form-data", data={
        "csrf_token": admin.csrf, "title": "Box Novo", "category_id": cat_id,
        "glass_colors": "Verde, verde, Incolor", "status": "ativo",
        "images": [(image_bytes(), "foto.jpg"), (image_bytes("PNG", (300, 200)), "detalhe.png")],
    })
    assert r.status_code == 302
    with app.app_context():
        p = Product.query.filter_by(title="Box Novo").one()
        assert p.glass_colors == "Verde, Incolor"
        assert len(p.images) == 2
        main = app.config["PRODUCT_UPLOAD_DIR"] / p.images[0].filename
        with Image.open(main) as im:
            assert im.format == "WEBP" and max(im.size) == app.config["IMAGE_MAX_SIZE"]


def test_fake_image_rejected(admin, app):
    with app.app_context():
        cat_id = Category.query.first().id
    import io
    r = admin.post("/admin/produtos/novo", content_type="multipart/form-data", data={
        "csrf_token": admin.csrf, "title": "Produto X", "category_id": cat_id, "status": "ativo",
        "images": [(io.BytesIO(b"<?php echo 1; ?>"), "virus.jpg"), (io.BytesIO(b"abc"), "script.svg")],
    }, follow_redirects=True)
    html = r.get_data(as_text=True)
    assert "arquivo de imagem inválido" in html
    assert "formato não permitido" in html
    with app.app_context():
        assert ProductImage.query.count() == 0


def test_validation_error_keeps_form(admin):
    r = admin.post("/admin/produtos/novo", data={"csrf_token": admin.csrf, "title": "", "category_id": "",
                                                 "description": "texto digitado"})
    assert r.status_code == 422
    assert "texto digitado" in r.get_data(as_text=True)


def test_edit_reorder_remove_and_toggle(admin, app):
    with app.app_context():
        p = Product.query.filter_by(slug="box-frontal-fume").one()
        pid = p.id
    admin.post(f"/admin/produtos/{pid}/editar", content_type="multipart/form-data", data={
        "csrf_token": admin.csrf, "title": "Box Frontal Fumê", "category_id": p.category_id,
        "status": "ativo", "images": [(image_bytes(), "a.jpg"), (image_bytes(), "b.jpg")]})
    with app.app_context():
        ids = [i.id for i in db.session.get(Product, pid).images]
    admin.post(f"/admin/produtos/{pid}/editar", data={
        "csrf_token": admin.csrf, "title": "Box Renomeado", "category_id": p.category_id, "status": "oculto",
        "image_order": f"{ids[1]},{ids[0]}", f"caption_{ids[1]}": "Instalado", f"remove_{ids[0]}": "1"})
    with app.app_context():
        prod = db.session.get(Product, pid)
        assert prod.title == "Box Renomeado" and prod.slug == "box-renomeado" and not prod.is_active
        assert [i.id for i in prod.images] == [ids[1]] and prod.images[0].caption == "Instalado"
    admin.post(f"/admin/produtos/{pid}/status", data={"csrf_token": admin.csrf})
    with app.app_context():
        assert db.session.get(Product, pid).is_active


def test_delete_product_removes_files(admin, app):
    with app.app_context():
        p = Product.query.filter_by(slug="box-frontal-fume").one()
        pid, cid = p.id, p.category_id
    admin.post(f"/admin/produtos/{pid}/editar", content_type="multipart/form-data", data={
        "csrf_token": admin.csrf, "title": "Box", "category_id": cid, "status": "ativo",
        "images": [(image_bytes(), "a.jpg")]})
    folder = app.config["PRODUCT_UPLOAD_DIR"]
    assert len(list(folder.glob("*.webp"))) == 2
    admin.post(f"/admin/produtos/{pid}/excluir", data={"csrf_token": admin.csrf})
    assert list(folder.glob("*.webp")) == []
    with app.app_context():
        assert db.session.get(Product, pid) is None


# ------------------------------------------------------------ categorias

def test_category_crud_and_order(admin, app):
    admin.post("/admin/categorias", data={"csrf_token": admin.csrf, "name": "Guarda-corpo"})
    admin.post("/admin/categorias", data={"csrf_token": admin.csrf, "name": "guarda-corpo"})  # duplicada
    with app.app_context():
        assert Category.query.filter(Category.name.ilike("guarda-corpo")).count() == 1
        new = Category.query.filter_by(name="Guarda-corpo").one()
        assert new.position == 2
        nid = new.id
    admin.post(f"/admin/categorias/{nid}/mover", data={"csrf_token": admin.csrf, "direction": "up"})
    admin.post(f"/admin/categorias/{nid}/editar", data={"csrf_token": admin.csrf, "name": "Guarda-corpos"})
    with app.app_context():
        tops = Category.query.filter_by(parent_id=None).order_by(Category.position).all()
        assert [c.name for c in tops] == ["Box para Banheiro", "Guarda-corpos", "Armários de Pia"]
    # categoria com produtos não pode ser excluída; vazia pode
    with app.app_context():
        box_id = Category.query.filter_by(slug="box-para-banheiro").one().id
    admin.post(f"/admin/categorias/{box_id}/excluir", data={"csrf_token": admin.csrf})
    admin.post(f"/admin/categorias/{nid}/excluir", data={"csrf_token": admin.csrf})
    with app.app_context():
        assert db.session.get(Category, box_id) is not None
        assert db.session.get(Category, nid) is None


def test_categories_page_renders(admin):
    html = admin.get("/admin/categorias").get_data(as_text=True)
    assert "Armários de Pia" in html and "Acrílico" in html


def test_category_reorder_endpoint(admin, app):
    with app.app_context():
        ids = [c.id for c in Category.query.filter_by(parent_id=None).order_by(Category.position)]
    r = admin.post("/admin/categorias/ordem", data={"csrf_token": admin.csrf, "order": f"{ids[1]},{ids[0]}"})
    assert r.json["ok"]
    with app.app_context():
        assert [c.id for c in Category.query.filter_by(parent_id=None).order_by(Category.position)] == [ids[1], ids[0]]


# ------------------------------------------------------------ configurações

def test_settings_and_logo(admin, app):
    r = admin.post("/admin/configuracoes", content_type="multipart/form-data", data={
        "csrf_token": admin.csrf, "company_name": "Vidraçaria Teste", "whatsapp": "(21) 99876-5432",
        "logo": (image_bytes("PNG", (1200, 400)), "logo.png")})
    assert r.status_code == 302
    with app.app_context():
        s = Setting.get_all()
        assert s["company_name"] == "Vidraçaria Teste" and s["logo"].endswith(".png")
    html = admin.get("/").get_data(as_text=True)
    assert "Vidraçaria Teste" in html and "wa.me/5521998765432" in html


def test_settings_rejects_bad_whatsapp(admin):
    r = admin.post("/admin/configuracoes", data={"csrf_token": admin.csrf, "company_name": "X", "whatsapp": "123"})
    assert r.status_code == 422


def test_change_password(admin, app):
    admin.post("/admin/configuracoes/senha", data={"csrf_token": admin.csrf, "current_password": "senha-forte-123",
                                                  "new_password": "nova-senha-456", "confirm_password": "nova-senha-456"})
    from app.models import AdminUser
    with app.app_context():
        assert AdminUser.query.one().check_password("nova-senha-456")


def test_dashboard_filters(admin):
    html = admin.get("/admin/?status=oculto").get_data(as_text=True)
    assert "Box Secreto" in html and "Box Frontal Fumê" not in html
    html = admin.get("/admin/?q=acrilico").get_data(as_text=True)
    assert "Armário Acrílico" in html and "Box Secreto" not in html
