"""Popula o banco com as categorias e produtos de exemplo.

Uso:
    python seed.py            # popula (se o banco estiver vazio)
    python seed.py --reset    # apaga tudo e recria do zero

Variáveis opcionais: ADMIN_USER, ADMIN_PASSWORD, WHATSAPP.
"""
import sys

from app import create_app
from app.seed_data import run_seed

if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        run_seed(reset="--reset" in sys.argv)
    print("Pronto! Agora rode:  python run.py")
