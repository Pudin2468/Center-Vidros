"""Catálogo público (área do cliente)."""
from __future__ import annotations

from flask import Blueprint, abort, render_template, request, session, url_for

from ..models import Category, Product, Setting
from ..utils import normalize_text, whatsapp_link

bp = Blueprint("public", __name__)


def top_categories() -> list[Category]:
    return (
        Category.query.filter_by(parent_id=None)
        .order_by(Category.position, Category.name)
        .all()
    )


def _category_sort_key(p: Product):
    cat = p.category
    parent = cat.parent or cat
    child_pos = cat.position if cat.parent else -1
    return (parent.position, child_pos, not p.is_featured, normalize_text(p.title))


def build_quote_message(product: Product, settings: dict, product_url: str) -> str:
    """Mensagem padrão do WhatsApp (o JS monta a mesma, acrescentando as opções escolhidas)."""
    lines = [
        settings.get("whatsapp_greeting") or Setting.DEFAULTS["whatsapp_greeting"],
        "",
        f"*Produto:* {product.title}",
        f"*Categoria:* {product.category.full_name}",
        f"*Link:* {product_url}",
    ]
    return "\n".join(lines)


@bp.route("/")
def catalog():
    categories = top_categories()
    products = (
        Product.query.filter_by(is_active=True).join(Category).all()
    )
    products.sort(key=_category_sort_key)

    # Filtros vindos da URL (permitem compartilhar links e funcionam sem JS)
    cat_slug = request.args.get("categoria", "").strip()
    query = request.args.get("q", "").strip()
    selected = Category.query.filter_by(slug=cat_slug).first() if cat_slug else None
    family = set(selected.family_ids()) if selected else None
    terms = normalize_text(query).split()

    visible_count = 0
    cards = []
    for p in products:
        matches_cat = family is None or p.category_id in family
        text = p.search_text
        matches_q = all(t in text for t in terms)
        visible = matches_cat and matches_q
        visible_count += visible
        cards.append({"product": p, "visible": visible, "search": text})

    active_top = None
    if selected:
        active_top = selected.parent or selected

    counts = {}
    for p in products:
        counts[p.category_id] = counts.get(p.category_id, 0) + 1
        if p.category.parent_id:
            counts[p.category.parent_id] = counts.get(p.category.parent_id, 0) + 1

    return render_template(
        "public/catalog.html",
        categories=categories,
        cards=cards,
        selected=selected,
        active_top=active_top,
        query=query,
        visible_count=visible_count,
        counts=counts,
    )


@bp.route("/produto/<slug>")
def product_detail(slug: str):
    product = Product.query.filter_by(slug=slug).first_or_404()
    is_admin = bool(session.get("admin_id"))
    if not product.is_active and not is_admin:
        abort(404)

    settings = Setting.get_all()
    product_url = url_for("public.product_detail", slug=product.slug, _external=True)
    message = build_quote_message(product, settings, product_url)
    context = {
        "product": product,
        "product_url": product_url,
        "wa_href": whatsapp_link(settings.get("whatsapp"), message),
        "is_preview": not product.is_active,
    }

    if request.args.get("partial") == "1":
        return render_template("partials/_product_detail.html", modal=True, **context)

    family = product.category.parent or product.category
    related = [
        p for p in Product.query.filter(
            Product.is_active.is_(True),
            Product.category_id.in_(family.family_ids()),
            Product.id != product.id,
        ).limit(4)
    ]
    return render_template("public/product_page.html", related=related, **context)


@bp.route("/robots.txt")
def robots():
    return ("User-agent: *\nDisallow: /admin\n", 200, {"Content-Type": "text/plain"})
