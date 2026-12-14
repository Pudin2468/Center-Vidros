"""Modelos do banco de dados (SQLite via SQLAlchemy)."""
from __future__ import annotations

from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

from .utils import normalize_text, slugify, split_list

db = SQLAlchemy()


def _now():
    return datetime.now(timezone.utc)


class AdminUser(db.Model):
    __tablename__ = "admin_users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=_now)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Category(db.Model):
    """Categoria do catálogo. Pode ter subcategorias (ex.: Armários de Pia → Vidro)."""

    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(140), unique=True, nullable=False, index=True)
    position = db.Column(db.Integer, nullable=False, default=0)
    parent_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=True)

    parent = db.relationship("Category", remote_side=[id], back_populates="children")
    children = db.relationship(
        "Category", back_populates="parent", order_by="Category.position"
    )
    products = db.relationship("Product", back_populates="category")

    @property
    def full_name(self) -> str:
        return f"{self.parent.name} › {self.name}" if self.parent else self.name

    def family_ids(self) -> list[int]:
        """IDs desta categoria e de todas as subcategorias."""
        return [self.id] + [c.id for c in self.children]

    @staticmethod
    def unique_slug(name: str, exclude_id: int | None = None) -> str:
        base = slugify(name) or "categoria"
        slug, n = base, 2
        with db.session.no_autoflush:  # o objeto ainda pode estar incompleto
            while True:
                q = Category.query.filter_by(slug=slug)
                if exclude_id:
                    q = q.filter(Category.id != exclude_id)
                if not q.first():
                    return slug
                slug, n = f"{base}-{n}", n + 1


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    slug = db.Column(db.String(180), unique=True, nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    description = db.Column(db.Text, default="")
    glass_thickness = db.Column(db.String(60), default="")   # ex.: "8 mm"
    hardware = db.Column(db.String(255), default="")         # kit / ferragens / perfil
    glass_colors = db.Column(db.String(255), default="")     # lista separada por vírgula
    finishes = db.Column(db.String(255), default="")         # acabamentos do alumínio
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_featured = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), default=_now)
    updated_at = db.Column(db.DateTime(timezone=True), default=_now, onupdate=_now)

    category = db.relationship("Category", back_populates="products")
    images = db.relationship(
        "ProductImage",
        back_populates="product",
        order_by="ProductImage.position",
        cascade="all, delete-orphan",
    )

    @property
    def glass_color_list(self) -> list[str]:
        return split_list(self.glass_colors)

    @property
    def finish_list(self) -> list[str]:
        return split_list(self.finishes)

    @property
    def cover(self) -> "ProductImage | None":
        return self.images[0] if self.images else None

    @property
    def spec_tags(self) -> list[str]:
        """Etiquetas curtas exibidas no card do catálogo."""
        tags = []
        if self.glass_thickness:
            tags.append(self.glass_thickness)
        tags += self.glass_color_list[:2]
        tags += self.finish_list[:1]
        return tags

    @property
    def search_text(self) -> str:
        """Texto normalizado (sem acentos, minúsculo) usado pela busca."""
        parts = [
            self.title,
            self.category.full_name if self.category else "",
            self.glass_thickness,
            self.hardware,
            self.glass_colors,
            self.finishes,
            self.description,
        ]
        return normalize_text(" ".join(p or "" for p in parts))

    @staticmethod
    def unique_slug(title: str, exclude_id: int | None = None) -> str:
        base = slugify(title) or "produto"
        slug, n = base, 2
        with db.session.no_autoflush:  # o objeto ainda pode estar incompleto
            while True:
                q = Product.query.filter_by(slug=slug)
                if exclude_id:
                    q = q.filter(Product.id != exclude_id)
                if not q.first():
                    return slug
                slug, n = f"{base}-{n}", n + 1


class ProductImage(db.Model):
    __tablename__ = "product_images"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    filename = db.Column(db.String(255), nullable=False)   # imagem otimizada
    thumb = db.Column(db.String(255), nullable=False)      # miniatura
    caption = db.Column(db.String(160), default="")
    position = db.Column(db.Integer, nullable=False, default=0)

    product = db.relationship("Product", back_populates="images")


class Setting(db.Model):
    """Configurações gerais em formato chave/valor."""

    __tablename__ = "settings"

    key = db.Column(db.String(60), primary_key=True)
    value = db.Column(db.Text, default="")

    DEFAULTS = {
        "company_name": "Center Vidros",
        "tagline": "Vidros temperados, alumínio e acrílico sob medida",
        "whatsapp": "",
        "address": "",
        "instagram": "",
        "logo": "",
        "whatsapp_greeting": "Olá! Gostaria de solicitar um orçamento.",
    }

    @classmethod
    def get_all(cls) -> dict[str, str]:
        data = dict(cls.DEFAULTS)
        for row in cls.query.all():
            data[row.key] = row.value or ""
        return data

    @classmethod
    def set(cls, key: str, value: str) -> None:
        row = db.session.get(cls, key)
        if row is None:
            row = cls(key=key)
            db.session.add(row)
        row.value = value
