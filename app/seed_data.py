"""Dados iniciais: 10 categorias, produtos de exemplo e usuário administrador."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from flask import current_app

from .models import AdminUser, Category, Product, ProductImage, Setting, db
from .services import sample_images as art
from .services.images import save_pil_product_image

CATEGORIES = [
    ("Box para Banheiro", []),
    ("Janelas 2 Folhas", []),
    ("Janelas 4 Folhas", []),
    ("Portas 2 Folhas", []),
    ("Portas 4 Folhas", []),
    ("Portas de Correr (Alvenaria)", []),
    ("Portas Pivotantes", []),
    ("Portas Light Holder", []),
    ("Portas e Janelas de Esquadria", []),
    ("Armários de Pia", ["Vidro", "Acrílico"]),
]

# (categoria, título, espessura, ferragem, cores de vidro, acabamentos, descrição, destaque, imagens)
PRODUCTS = [
    ("Box para Banheiro", "Box Frontal de Correr Preto Fosco", "8 mm",
     "Kit roldanas aparentes em alumínio, trilho superior tubular",
     "Incolor, Fumê, Verde", "Preto fosco, Branco, Natural fosco",
     "Box frontal com uma folha fixa e uma de correr em vidro temperado de 8 mm. "
     "Roldanas aparentes com rolamento blindado, puxador tubular e vedação inferior "
     "contra respingos. Ideal para banheiros de 1,00 m a 1,60 m de largura.",
     True, lambda: [art.bathroom_box("incolor", "preto"), art.hardware_detail("preto", "incolor")]),
    ("Box para Banheiro", "Box de Canto em L Fumê", "8 mm",
     "Kit de canto com roldanas, cantoneira de união em alumínio",
     "Fumê, Incolor", "Natural fosco, Preto fosco",
     "Box de canto (abertura em L) para banheiros com chuveiro no canto. Duas folhas "
     "fixas e duas de correr, aproveitando melhor o espaço.",
     False, lambda: [art.bathroom_box("fume", "natural", "canto"), art.hardware_detail("natural", "fume")]),
    ("Box para Banheiro", "Box Jateado Branco", "8 mm",
     "Kit tradicional em alumínio branco",
     "Jateado, Incolor", "Branco",
     "Box com vidro jateado que garante privacidade e luminosidade. Acabamento branco "
     "que combina com revestimentos claros.",
     False, lambda: [art.bathroom_box("jateado", "branco")]),
    ("Janelas 2 Folhas", "Janela de Correr 2 Folhas Incolor", "6 mm",
     "Kit janela com trinco, roldanas e escovas de vedação",
     "Incolor, Fumê, Verde", "Branco, Preto fosco, Natural fosco",
     "Janela de correr com duas folhas em vidro temperado, sendo uma móvel e uma fixa. "
     "Instalação direto na alvenaria, sem contramarco.",
     False, lambda: [art.leaf_system(2, "janela", "incolor", "branco"), art.hardware_detail("branco", "incolor")]),
    ("Janelas 2 Folhas", "Janela 2 Folhas Verde Natural", "6 mm",
     "Kit janela com fecho concha", "Verde, Incolor", "Natural fosco",
     "Modelo clássico com vidro verde, que reduz a entrada de calor e dá um toque de cor à fachada.",
     False, lambda: [art.leaf_system(2, "janela", "verde", "natural", handle="concha")]),
    ("Janelas 4 Folhas", "Janela 4 Folhas Preto Fosco", "8 mm",
     "Kit 4 folhas com 2 móveis centrais e 2 fixas laterais",
     "Incolor, Fumê", "Preto fosco, Branco",
     "Janela de 4 folhas para grandes vãos de sala e cozinha. As folhas centrais correm "
     "para as laterais, abrindo até 50% do vão.",
     True, lambda: [art.leaf_system(4, "janela", "incolor", "preto", fixed={0, 3}), art.hardware_detail("preto", "incolor")]),
    ("Portas 2 Folhas", "Porta de Correr 2 Folhas Fumê", "10 mm",
     "Kit porta com trilho superior e inferior, fechadura bico de papagaio",
     "Fumê, Incolor, Verde", "Preto fosco, Natural fosco",
     "Porta de correr com uma folha fixa e uma móvel, muito usada em áreas de serviço e varandas.",
     False, lambda: [art.leaf_system(2, "porta", "fume", "preto"), art.hardware_detail("preto", "fume")]),
    ("Portas 4 Folhas", "Porta 4 Folhas para Varanda", "10 mm",
     "Kit 4 folhas com roldanas duplas e fechadura central",
     "Incolor, Fumê", "Branco, Preto fosco, Natural fosco",
     "Porta de 4 folhas para varandas e salas integradas. Ampla passagem e muita luz natural.",
     True, lambda: [art.leaf_system(4, "porta", "incolor", "branco", fixed={0, 3})]),
    ("Portas de Correr (Alvenaria)", "Porta de Correr Embutida na Alvenaria", "10 mm",
     "Kit roldanas embutidas, trilho oculto na parede", "Incolor, Jateado, Fumê", "Natural fosco, Preto fosco",
     "Folha de vidro que corre por dentro da parede (alvenaria ou drywall), liberando "
     "totalmente o vão. Ótima para ambientes compactos.",
     False, lambda: [art.leaf_system(1, "porta", "jateado", "natural"), art.hardware_detail("natural", "jateado")]),
    ("Portas Pivotantes", "Porta Pivotante Preto Fosco com Puxador Longo", "10 mm",
     "Pivô superior e inferior, mola de piso opcional, puxador tubular 1,20 m",
     "Incolor, Fumê", "Preto fosco, Dourado",
     "Porta pivotante de entrada com puxador longo. Abertura suave para os dois lados e "
     "visual imponente para fachadas e halls.",
     True, lambda: [art.pivot_door("incolor", "preto"), art.hardware_detail("preto", "incolor", "pivo")]),
    ("Portas Light Holder", "Light Holder 4 Folhas Deslizantes", "8 mm",
     "Sistema deslizante de múltiplas folhas com trilho aparente e roldanas independentes",
     "Incolor, Fumê", "Preto fosco, Branco",
     "Sistema Light Holder em que cada folha corre em sua própria roldana, permitindo "
     "empilhar todas as folhas em uma lateral e abrir praticamente todo o vão.",
     False, lambda: [art.light_holder(4, "incolor", "preto"), art.hardware_detail("preto", "incolor")]),
    ("Portas e Janelas de Esquadria", "Esquadria de Alumínio Linha Suprema", "6 mm",
     "Perfis linha Suprema com contramarco e vedação em EPDM",
     "Incolor, Fumê, Verde, Bronze", "Branco, Preto fosco, Bronze",
     "Esquadrias de alumínio sob medida para portas e janelas, com perfis reforçados "
     "e excelente vedação contra água e vento.",
     False, lambda: [art.leaf_system(2, "janela", "bronze", "bronze")]),
    ("Vidro", "Armário de Pia em Vidro Fumê", "4 mm",
     "Trilho em alumínio com portas de correr e puxador concha", "Fumê, Incolor, Espelho",
     "Natural fosco, Preto fosco",
     "Portas de correr em vidro para armário de pia, fáceis de limpar e resistentes à umidade.",
     False, lambda: [art.sink_cabinet("vidro", "fume", "natural")]),
    ("Acrílico", "Armário de Pia em Acrílico Branco", "3 mm",
     "Trilho em alumínio, portas de acrílico de correr", "Acrílico leitoso",
     "Branco, Natural fosco",
     "Portas de acrílico leves e econômicas para armário de pia, com acabamento leitoso "
     "que esconde o conteúdo do armário.",
     False, lambda: [art.sink_cabinet("acrilico", profile="branco"), art.acrylic_detail()]),
]

CAPTIONS = ["Produto instalado", "Detalhe das ferragens e perfis"]


def _clear_uploads() -> None:
    for key in ("PRODUCT_UPLOAD_DIR", "LOGO_UPLOAD_DIR"):
        folder = Path(current_app.config[key])
        for f in folder.glob("*"):
            if f.is_file() and f.name != ".gitkeep":
                f.unlink()


def _ensure_admin() -> None:
    if AdminUser.query.first():
        print("• Usuário administrador já existe (mantido).")
        return
    username = os.environ.get("ADMIN_USER", "admin")
    password = os.environ.get("ADMIN_PASSWORD") or secrets.token_urlsafe(9)
    user = AdminUser(username=username)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    print("\n" + "=" * 52)
    print("  ACESSO AO PAINEL ADMINISTRATIVO  (/admin)")
    print(f"  Usuário: {username}")
    print(f"  Senha:   {password}")
    print("  Anote a senha! Você pode alterá-la em Configurações.")
    print("=" * 52 + "\n")


def run_seed(reset: bool = False) -> None:
    if reset:
        db.drop_all()
        _clear_uploads()
        print("• Banco de dados e uploads apagados.")
    db.create_all()

    if Category.query.first():
        print("• O catálogo já possui dados. Use --reset para recriar do zero.")
        _ensure_admin()
        return

    by_name: dict[str, Category] = {}
    for pos, (name, subs) in enumerate(CATEGORIES):
        cat = Category(name=name, slug=Category.unique_slug(name), position=pos)
        db.session.add(cat)
        db.session.flush()
        by_name[name] = cat
        for sub_pos, sub in enumerate(subs):
            child = Category(name=sub, slug=Category.unique_slug(f"{name} {sub}"),
                             position=sub_pos, parent_id=cat.id)
            db.session.add(child)
            db.session.flush()
            by_name[sub] = child
    subs = sum(len(s) for _, s in CATEGORIES)
    print(f"• {len(CATEGORIES)} categorias e {subs} subcategorias criadas.")

    for cat_name, title, thick, hw, colors, finishes, desc, featured, images in PRODUCTS:
        product = Product(
            title=title,
            slug=Product.unique_slug(title),
            category=by_name[cat_name],
            glass_thickness=thick,
            hardware=hw,
            glass_colors=colors,
            finishes=finishes,
            description=desc,
            is_featured=featured,
            is_active=True,
        )
        for pos, img in enumerate(images()):
            main, thumb = save_pil_product_image(img)
            product.images.append(ProductImage(
                filename=main, thumb=thumb, position=pos,
                caption=CAPTIONS[pos] if pos < len(CAPTIONS) else "",
            ))
        db.session.add(product)
        db.session.commit()
    print(f"• {len(PRODUCTS)} produtos de exemplo criados (com imagens ilustrativas).")

    for key, value in Setting.DEFAULTS.items():
        if db.session.get(Setting, key) is None:
            Setting.set(key, value)
    Setting.set("whatsapp", os.environ.get("WHATSAPP", "(11) 99999-9999"))
    db.session.commit()
    print("• Configurações padrão salvas (altere o WhatsApp em /admin/configuracoes).")

    _ensure_admin()
