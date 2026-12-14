"""Inicia o servidor de desenvolvimento.

    python run.py                 # http://127.0.0.1:5000
    HOST=0.0.0.0 python run.py    # acessível pelo celular na mesma rede Wi-Fi
"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(host=host, port=port, debug=debug)
