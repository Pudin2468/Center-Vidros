"""Upload, validação e otimização de imagens com Pillow."""
from __future__ import annotations

import uuid
from pathlib import Path

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.datastructures import FileStorage

Image.MAX_IMAGE_PIXELS = 60_000_000  # protege contra "bombas" de descompressão
_ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}


class ImageError(ValueError):
    """Erro de validação exibido ao administrador."""


def _extension(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _open_validated(file: FileStorage) -> Image.Image:
    name = file.filename or ""
    if _extension(name) not in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]:
        allowed = ", ".join(sorted(current_app.config["ALLOWED_IMAGE_EXTENSIONS"]))
        raise ImageError(f"“{name}”: formato não permitido (use {allowed}).")
    try:
        file.stream.seek(0)
        probe = Image.open(file.stream)
        probe.verify()  # confere se o conteúdo é realmente uma imagem
        file.stream.seek(0)
        img = Image.open(file.stream)
        if img.format not in _ALLOWED_FORMATS:
            raise ImageError(f"“{name}”: o conteúdo não é JPG, PNG ou WebP.")
        img.load()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise ImageError(f"“{name}”: arquivo de imagem inválido ou corrompido.") from None
    img = ImageOps.exif_transpose(img)  # corrige fotos de celular "deitadas"
    return img


def _to_rgb(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        return bg
    return img.convert("RGB")


def _save_webp(img: Image.Image, folder: Path, max_side: int) -> str:
    copy = img.copy()
    copy.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    name = f"{uuid.uuid4().hex}.webp"
    # salvar sem exif/icc remove metadados (localização do GPS, etc.)
    copy.save(folder / name, "WEBP", quality=current_app.config["IMAGE_QUALITY"], method=4)
    return name


def save_product_image(file: FileStorage) -> tuple[str, str]:
    """Valida, otimiza e salva a foto. Retorna (arquivo_principal, miniatura)."""
    img = _to_rgb(_open_validated(file))
    folder = Path(current_app.config["PRODUCT_UPLOAD_DIR"])
    main = _save_webp(img, folder, current_app.config["IMAGE_MAX_SIZE"])
    thumb = _save_webp(img, folder, current_app.config["IMAGE_THUMB_SIZE"])
    return main, thumb


def save_pil_product_image(img: Image.Image) -> tuple[str, str]:
    """Usado pelo seed para gravar ilustrações geradas em memória."""
    folder = Path(current_app.config["PRODUCT_UPLOAD_DIR"])
    img = _to_rgb(img)
    return (
        _save_webp(img, folder, current_app.config["IMAGE_MAX_SIZE"]),
        _save_webp(img, folder, current_app.config["IMAGE_THUMB_SIZE"]),
    )


def save_logo(file: FileStorage) -> str:
    """Logo é salvo em PNG (mantém transparência), no máximo 600 px."""
    img = _open_validated(file)
    img = img.convert("RGBA")
    img.thumbnail((600, 600), Image.Resampling.LANCZOS)
    name = f"logo-{uuid.uuid4().hex[:10]}.png"
    img.save(Path(current_app.config["LOGO_UPLOAD_DIR"]) / name, "PNG", optimize=True)
    return name


def delete_files(folder_key: str, *names: str) -> None:
    folder = Path(current_app.config[folder_key])
    for name in names:
        if not name:
            continue
        path = (folder / name).resolve()
        if path.parent == folder.resolve() and path.exists():
            path.unlink()
