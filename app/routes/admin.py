"""Painel administrativo (área restrita)."""
from __future__ import annotations

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)
from sqlalchemy import func

from ..models import AdminUser, Category, Product, ProductImage, Setting, db
from ..security import (flash_errors, login_required, login_user, logout_user,
                        safe_next, throttle)
from ..services.images import (ImageError, delete_files, save_logo,
                               save_product_image)
from ..utils import join_list, normalize_text, whatsapp_digits

bp = Blueprint("admin", __name__, url_prefix="/admin")

MAX_IMAGES_PER_PRODUCT = 12


def _client_key() -> str:
    return request.headers.get("X-Forwarded-For", request.remote_addr or "?").split(",")[0].strip()


def _ordered_categories() -> list[Category]:
    """Categorias em ordem de exibição: cada principal seguida de suas subcategorias."""
    result = []
    for top in Category.query.filter_by(parent_id=None).order_by(Category.position, Category.name):
        result.append(top)
        result.extend(top.children)
    return result


# ------------------------------------------------------------------ Autenticação

@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_id"):
        return redirect(url_for("admin.dashboard"))

    key = _client_key()
    if request.method == "POST":
        if throttle.is_locked(key):
            minutes = current_app.config["LOGIN_LOCK_MINUTES"]
            flash(f"Muitas tentativas incorretas. Aguarde {minutes} minutos e tente novamente.", "error")
            return render_template("admin/login.html"), 429

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = AdminUser.query.filter_by(username=username).first()
        if user and user.check_password(password):
            throttle.reset(key)
            login_user(user)
            return redirect(safe_next(request.args.get("next")))

        throttle.fail(key)
        flash("Usuário ou senha incorretos.", "error")
        return render_template("admin/login.html", username=username), 401

    return render_template("admin/login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    logout_user()
    flash("Você saiu do painel.", "success")
    return redirect(url_for("admin.login"))


# ------------------------------------------------------------------ Produtos

@bp.route("/")
@login_required
def dashboard():
    q = request.args.get("q", "").strip()
    cat_id = request.args.get("categoria", type=int)
    status = request.args.get("status", "")

    products = Product.query.join(Category).order_by(Product.updated_at.desc()).all()
    if cat_id:
        cat = db.session.get(Category, cat_id)
        ids = set(cat.family_ids()) if cat else set()
        products = [p for p in products if p.category_id in ids]
    if status in ("ativo", "oculto"):
        products = [p for p in products if p.is_active == (status == "ativo")]
    if q:
        terms = normalize_text(q).split()
        products = [p for p in products if all(t in p.search_text for t in terms)]

    stats = {
        "total": Product.query.count(),
        "active": Product.query.filter_by(is_active=True).count(),
        "hidden": Product.query.filter_by(is_active=False).count(),
        "categories": Category.query.count(),
    }
    return render_template(
        "admin/dashboard.html",
        products=products,
        categories=_ordered_categories(),
        stats=stats,
        q=q,
        cat_id=cat_id,
        status=status,
    )


def _fill_product(product: Product, form) -> list[str]:
    """Copia os campos do formulário para o produto. Retorna erros de validação."""
    errors = []
    title = form.get("title", "").strip()
    if not title:
        errors.append("Informe o título do modelo.")
    elif len(title) > 160:
        errors.append("O título deve ter no máximo 160 caracteres.")

    category = db.session.get(Category, form.get("category_id", type=int) or 0)
    if category is None:
        errors.append("Selecione uma categoria válida.")

    product.title = title
    product.category = category
    product.description = form.get("description", "").strip()
    product.glass_thickness = form.get("glass_thickness", "").strip()[:60]
    product.hardware = form.get("hardware", "").strip()[:255]
    product.glass_colors = join_list(form.get("glass_colors"))[:255]
    product.finishes = join_list(form.get("finishes"))[:255]
    product.is_active = form.get("status", "ativo") == "ativo"
    product.is_featured = form.get("is_featured") == "1"
    return errors


def _apply_existing_images(product: Product, form) -> None:
    """Legendas, ordem e remoção das fotos já cadastradas."""
    order = [int(x) for x in form.get("image_order", "").split(",") if x.strip().isdigit()]
    by_id = {img.id: img for img in product.images}

    for img in list(product.images):
        if form.get(f"remove_{img.id}") == "1":
            delete_files("PRODUCT_UPLOAD_DIR", img.filename, img.thumb)
            product.images.remove(img)
            by_id.pop(img.id, None)
            continue
        img.caption = form.get(f"caption_{img.id}", img.caption or "").strip()[:160]

    ordered = [by_id[i] for i in order if i in by_id]
    ordered += [img for img in product.images if img not in ordered]
    for pos, img in enumerate(ordered):
        img.position = pos


def _add_uploaded_images(product: Product, files) -> list[str]:
    errors = []
    next_pos = max((img.position for img in product.images), default=-1) + 1
    for file in files:
        if not file or not file.filename:
            continue
        if len(product.images) >= MAX_IMAGES_PER_PRODUCT:
            errors.append(f"Limite de {MAX_IMAGES_PER_PRODUCT} fotos por produto atingido.")
            break
        try:
            main, thumb = save_product_image(file)
        except ImageError as exc:
            errors.append(str(exc))
            continue
        product.images.append(ProductImage(filename=main, thumb=thumb, position=next_pos))
        next_pos += 1
    return errors


def _product_form(product: Product, is_new: bool):
    if request.method == "POST":
        errors = _fill_product(product, request.form)
        if errors:
            flash_errors(errors)
            db.session.rollback()  # descarta alterações; o formulário reexibe o que foi digitado
            return render_template(
                "admin/product_form.html",
                product=product,
                is_new=is_new,
                categories=_ordered_categories(),
                form=request.form,
            ), 422

        product.slug = Product.unique_slug(product.title, exclude_id=product.id)
        if is_new:
            db.session.add(product)
        else:
            _apply_existing_images(product, request.form)
        image_errors = _add_uploaded_images(product, request.files.getlist("images"))
        db.session.commit()

        flash_errors(image_errors)
        flash("Produto criado com sucesso." if is_new else "Alterações salvas.", "success")
        if request.form.get("next") == "continue":
            return redirect(url_for("admin.product_edit", product_id=product.id))
        return redirect(url_for("admin.dashboard"))

    return render_template(
        "admin/product_form.html",
        product=product,
        is_new=is_new,
        categories=_ordered_categories(),
        form=None,
    )


@bp.route("/produtos/novo", methods=["GET", "POST"])
@login_required
def product_new():
    if not Category.query.first():
        flash("Cadastre uma categoria antes de adicionar produtos.", "error")
        return redirect(url_for("admin.categories"))
    product = Product(is_active=True)
    preset = request.args.get("categoria", type=int)
    if preset:
        product.category_id = preset
    return _product_form(product, is_new=True)


@bp.route("/produtos/<int:product_id>/editar", methods=["GET", "POST"])
@login_required
def product_edit(product_id: int):
    product = db.get_or_404(Product, product_id)
    return _product_form(product, is_new=False)


@bp.route("/produtos/<int:product_id>/status", methods=["POST"])
@login_required
def product_toggle(product_id: int):
    product = db.get_or_404(Product, product_id)
    product.is_active = not product.is_active
    db.session.commit()
    state = "ativo (visível no catálogo)" if product.is_active else "oculto"
    flash(f"“{product.title}” agora está {state}.", "success")
    return redirect(request.referrer or url_for("admin.dashboard"))


@bp.route("/produtos/<int:product_id>/excluir", methods=["POST"])
@login_required
def product_delete(product_id: int):
    product = db.get_or_404(Product, product_id)
    for img in product.images:
        delete_files("PRODUCT_UPLOAD_DIR", img.filename, img.thumb)
    db.session.delete(product)
    db.session.commit()
    flash(f"Produto “{product.title}” excluído.", "success")
    return redirect(url_for("admin.dashboard"))


# ------------------------------------------------------------------ Categorias

def _siblings(cat: Category) -> list[Category]:
    return (
        Category.query.filter_by(parent_id=cat.parent_id)
        .order_by(Category.position, Category.name)
        .all()
    )


def _renumber(items: list[Category]) -> None:
    for pos, item in enumerate(items):
        item.position = pos


def _validate_category_name(name: str, parent_id, exclude_id=None) -> str | None:
    if not name:
        return "Informe o nome da categoria."
    if len(name) > 120:
        return "O nome deve ter no máximo 120 caracteres."
    q = Category.query.filter(
        Category.parent_id.is_(parent_id) if parent_id is None else Category.parent_id == parent_id,
        func.lower(Category.name) == name.lower(),
    )
    if exclude_id:
        q = q.filter(Category.id != exclude_id)
    if q.first():
        return f"Já existe uma categoria chamada “{name}” neste nível."
    return None


def _valid_parent(parent_id, current: Category | None = None):
    """Subcategorias têm só um nível. Retorna (parent_id, erro)."""
    if not parent_id:
        return None, None
    parent = db.session.get(Category, parent_id)
    if parent is None or parent.parent_id is not None:
        return None, "Categoria principal inválida."
    if current is not None:
        if parent.id == current.id:
            return None, "Uma categoria não pode ser subcategoria dela mesma."
        if current.children:
            return None, "Esta categoria possui subcategorias e não pode virar subcategoria."
    return parent.id, None


@bp.route("/categorias", methods=["GET", "POST"])
@login_required
def categories():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        parent_id, error = _valid_parent(request.form.get("parent_id", type=int))
        error = error or _validate_category_name(name, parent_id)
        if error:
            flash(error, "error")
        else:
            last = (
                db.session.query(func.max(Category.position))
                .filter(Category.parent_id.is_(parent_id) if parent_id is None
                        else Category.parent_id == parent_id)
                .scalar()
            )
            db.session.add(Category(
                name=name,
                slug=Category.unique_slug(name),
                parent_id=parent_id,
                position=(last + 1) if last is not None else 0,
            ))
            db.session.commit()
            flash(f"Categoria “{name}” criada.", "success")
        return redirect(url_for("admin.categories"))

    tops = Category.query.filter_by(parent_id=None).order_by(Category.position, Category.name).all()
    counts = dict(
        db.session.query(Product.category_id, func.count(Product.id)).group_by(Product.category_id).all()
    )
    return render_template("admin/categories.html", tops=tops, counts=counts)


@bp.route("/categorias/<int:cat_id>/editar", methods=["POST"])
@login_required
def category_edit(cat_id: int):
    cat = db.get_or_404(Category, cat_id)
    name = request.form.get("name", "").strip()
    new_parent, error = _valid_parent(request.form.get("parent_id", type=int), current=cat)
    error = error or _validate_category_name(name, new_parent, exclude_id=cat.id)
    if error:
        flash(error, "error")
        return redirect(url_for("admin.categories"))

    if new_parent != cat.parent_id:
        old_siblings = [c for c in _siblings(cat) if c.id != cat.id]
        cat.parent_id = new_parent
        db.session.flush()
        _renumber(old_siblings)
        _renumber([c for c in _siblings(cat) if c.id != cat.id] + [cat])
    if name != cat.name:
        cat.name = name
        cat.slug = Category.unique_slug(name, exclude_id=cat.id)
    db.session.commit()
    flash(f"Categoria “{name}” atualizada.", "success")
    return redirect(url_for("admin.categories"))


@bp.route("/categorias/<int:cat_id>/mover", methods=["POST"])
@login_required
def category_move(cat_id: int):
    cat = db.get_or_404(Category, cat_id)
    siblings = _siblings(cat)
    idx = siblings.index(cat)
    target = idx - 1 if request.form.get("direction") == "up" else idx + 1
    if 0 <= target < len(siblings):
        siblings[idx], siblings[target] = siblings[target], siblings[idx]
        _renumber(siblings)
        db.session.commit()
    return redirect(url_for("admin.categories") + f"#cat-{cat.id}")


@bp.route("/categorias/ordem", methods=["POST"])
@login_required
def category_reorder():
    """Recebe a nova ordem (arrastar e soltar): ids separados por vírgula."""
    ids = [int(x) for x in request.form.get("order", "").split(",") if x.strip().isdigit()]
    cats = [db.session.get(Category, i) for i in ids]
    cats = [c for c in cats if c is not None]
    if cats and len({c.parent_id for c in cats}) == 1:
        siblings = _siblings(cats[0])
        rest = [c for c in siblings if c not in cats]
        _renumber(cats + rest)
        db.session.commit()
        return {"ok": True}
    return {"ok": False}, 400


@bp.route("/categorias/<int:cat_id>/excluir", methods=["POST"])
@login_required
def category_delete(cat_id: int):
    cat = db.get_or_404(Category, cat_id)
    if cat.children:
        flash("Exclua ou mova as subcategorias antes de excluir esta categoria.", "error")
    elif cat.products:
        flash(f"“{cat.name}” possui {len(cat.products)} produto(s). Mova-os para outra categoria antes de excluir.", "error")
    else:
        siblings = [c for c in _siblings(cat) if c.id != cat.id]
        db.session.delete(cat)
        _renumber(siblings)
        db.session.commit()
        flash(f"Categoria “{cat.name}” excluída.", "success")
    return redirect(url_for("admin.categories"))


# ------------------------------------------------------------------ Configurações

@bp.route("/configuracoes", methods=["GET", "POST"])
@login_required
def settings_page():
    if request.method == "POST":
        form = request.form
        errors = []
        company = form.get("company_name", "").strip()
        if not company:
            errors.append("Informe o nome da empresa.")
        whatsapp = form.get("whatsapp", "").strip()
        digits = whatsapp_digits(whatsapp)
        if whatsapp and not (12 <= len(digits) <= 15):
            errors.append("WhatsApp inválido. Use DDD + número, ex.: (11) 98765-4321.")

        logo_file = request.files.get("logo")
        new_logo = None
        if not errors and logo_file and logo_file.filename:
            try:
                new_logo = save_logo(logo_file)
            except ImageError as exc:
                errors.append(str(exc))

        if errors:
            flash_errors(errors)
            return render_template("admin/settings.html", form=form), 422

        Setting.set("company_name", company[:120])
        Setting.set("tagline", form.get("tagline", "").strip()[:200])
        Setting.set("whatsapp", whatsapp[:30])
        Setting.set("address", form.get("address", "").strip()[:255])
        Setting.set("instagram", form.get("instagram", "").strip().lstrip("@")[:60])
        Setting.set("whatsapp_greeting", form.get("whatsapp_greeting", "").strip()[:300])

        current_logo = Setting.get_all().get("logo")
        if new_logo or form.get("remove_logo") == "1":
            delete_files("LOGO_UPLOAD_DIR", current_logo)
            Setting.set("logo", new_logo or "")
        db.session.commit()
        flash("Configurações salvas.", "success")
        return redirect(url_for("admin.settings_page"))

    return render_template("admin/settings.html", form=None)


@bp.route("/configuracoes/senha", methods=["POST"])
@login_required
def change_password():
    user = db.session.get(AdminUser, session["admin_id"])
    current = request.form.get("current_password", "")
    new = request.form.get("new_password", "")
    confirm = request.form.get("confirm_password", "")
    if not user or not user.check_password(current):
        flash("Senha atual incorreta.", "error")
    elif len(new) < 8:
        flash("A nova senha deve ter pelo menos 8 caracteres.", "error")
    elif new != confirm:
        flash("A confirmação não confere com a nova senha.", "error")
    else:
        user.set_password(new)
        db.session.commit()
        flash("Senha alterada com sucesso.", "success")
    return redirect(url_for("admin.settings_page") + "#senha")
