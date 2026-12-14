# Catálogo Digital — Vidraçaria

Catálogo web para vidraçarias: vitrine de produtos em **vidro temperado, alumínio e acrílico**, com
orçamento direto pelo **WhatsApp** e **painel administrativo** para cadastrar produtos, fotos,
categorias e dados da empresa. Feito para funcionar muito bem no **celular** (para mostrar ao cliente
na obra) e no desktop.

- **Backend:** Python 3.10+ · Flask · SQLite (via Flask-SQLAlchemy)
- **Frontend:** HTML5, CSS puro responsivo (mobile-first) e JavaScript vanilla — sem CDN, funciona offline na rede local
- **Imagens:** upload em `app/static/uploads/produtos`, validadas e otimizadas automaticamente (WebP, redimensionadas, sem metadados de GPS)

---

## Passo a passo para rodar localmente

### 1. Pré-requisitos
- [Python 3.10 ou superior](https://www.python.org/downloads/) (no Windows, marque **“Add Python to PATH”** na instalação)

### 2. Baixar o projeto
```bash
git clone https://github.com/pudin2468/center-vidros.git
```
```bash
cd center-vidros
```

### 3. Criar o ambiente virtual e instalar as dependências

**Linux / macOS**
```bash
python3 -m venv .venv
```
```bash
source .venv/bin/activate
```
```bash
pip install -r requirements.txt
```

**Windows (PowerShell)**
```bash
py -m venv .venv
```
```bash
.venv\Scripts\Activate.ps1
```
```bash
pip install -r requirements.txt
```
> Se o PowerShell bloquear a ativação, rode uma vez: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 4. Popular o banco com as categorias e produtos de exemplo
```bash
python seed.py
```
O terminal mostra o **usuário e a senha do painel** (a senha é gerada aleatoriamente — anote!).
Para escolher a senha você mesmo, defina `ADMIN_PASSWORD` antes:

```bash
ADMIN_PASSWORD="minha-senha-forte" python seed.py
```
(Windows PowerShell: `$env:ADMIN_PASSWORD="minha-senha-forte"; python seed.py`)

Para apagar tudo e recriar do zero: `python seed.py --reset`

### 5. Iniciar o servidor
```bash
python run.py
```
- Catálogo: <http://127.0.0.1:5000>
- Painel administrativo: <http://127.0.0.1:5000/admin>

### 6. Abrir no celular (mesma rede Wi-Fi)
```bash
HOST=0.0.0.0 python run.py
```
(Windows PowerShell: `$env:HOST="0.0.0.0"; python run.py`)

Descubra o IP do computador (`ipconfig` no Windows, `ip addr` / `ifconfig` no Linux/macOS) e acesse
no celular `http://SEU-IP:5000` — por exemplo `http://192.168.0.15:5000`. Se não abrir, libere a
porta 5000 no firewall.

### Esqueceu a senha do admin?
```bash
flask --app run set-password admin
```

---

## Funcionalidades

### Catálogo público (cliente)
- Abas de categorias com rolagem horizontal e **sub-abas** (ex.: Armários de Pia → Vidro / Acrílico)
- **Busca instantânea** por nome, tipo de vidro (incolor, fumê, verde…) ou acabamento (preto fosco, branco…), ignorando acentos
- Grade responsiva de cards: foto, título, categoria, etiquetas de especificação, selo de destaque
- **Detalhes do produto** em modal (com link próprio e compartilhável): galeria com deslize no celular, setas/teclado e miniaturas; descrição técnica; espessura e ferragens
- Escolha de **cor do vidro**, **acabamento do alumínio** e **medidas aproximadas**, que vão automaticamente para a mensagem de orçamento
- Botão **“Solicitar Orçamento via WhatsApp”** com mensagem pronta:
  ```
  Olá! Gostaria de solicitar um orçamento.

  *Produto:* Box Frontal de Correr Preto Fosco
  *Categoria:* Box para Banheiro
  *Cor do vidro:* Fumê
  *Acabamento:* Preto fosco
  *Medidas:* 1,20 x 1,90
  *Link:* http://.../produto/box-frontal-de-correr-preto-fosco
  ```
- Funciona mesmo sem JavaScript (filtros por link, página própria do produto)

### Painel administrativo (`/admin`)
- Login com senha criptografada (hash), sessão protegida, proteção CSRF e bloqueio após 5 tentativas erradas (10 min)
- **Produtos:** listar, buscar e filtrar; criar, editar, excluir; alternar **Ativo/Oculto** com um toque; destacar
- **Fotos:** envio de várias de uma vez, pré-visualização, legenda (ex.: “Detalhe da roldana”), reordenar (a primeira é a capa) e remover
- **Categorias:** criar, renomear, transformar em subcategoria, reordenar (setas ou arrastar no desktop) e excluir (somente se vazia)
- **Configurações:** nome da empresa, slogan, logo, WhatsApp, endereço, Instagram, saudação da mensagem e troca de senha
- Pré-visualização de produtos ocultos (somente para quem está logado)

---

## Estrutura do projeto
```
center-vidros/
├── run.py                    # inicia o servidor
├── seed.py                   # popula categorias e produtos de exemplo
├── requirements.txt
├── app/
│   ├── __init__.py           # create_app(): configuração, blueprints, CLI
│   ├── config.py             # configurações (variáveis de ambiente)
│   ├── models.py             # Category, Product, ProductImage, Setting, AdminUser
│   ├── security.py           # CSRF, login, bloqueio de tentativas
│   ├── utils.py              # slug, normalização de texto, link do WhatsApp
│   ├── seed_data.py          # dados iniciais
│   ├── routes/
│   │   ├── public.py         # catálogo e página do produto
│   │   └── admin.py          # painel administrativo
│   ├── services/
│   │   ├── images.py         # validação e otimização de imagens (Pillow)
│   │   └── sample_images.py  # ilustrações dos produtos de exemplo
│   ├── templates/            # Jinja2 (public/, admin/, partials/)
│   └── static/
│       ├── css/ (style.css, admin.css)
│       ├── js/  (catalog.js, admin.js)
│       └── uploads/produtos/ # fotos enviadas
├── instance/                 # banco SQLite e chave secreta (criados automaticamente)
└── tests/                    # testes automatizados (pytest)
```

## Variáveis de ambiente (opcionais)
| Variável | Padrão | Descrição |
|---|---|---|
| `SECRET_KEY` | gerada em `instance/secret_key` | chave das sessões |
| `DATABASE_URL` | `sqlite:///instance/catalogo.db` | banco de dados |
| `HOST` / `PORT` | `127.0.0.1` / `5000` | endereço do servidor (`run.py`) |
| `FLASK_DEBUG` | `1` | use `0` fora do desenvolvimento |
| `SESSION_COOKIE_SECURE` | `0` | use `1` quando o site estiver em HTTPS |
| `SESSION_HOURS` | `12` | duração do login |
| `MAX_UPLOAD_MB` | `40` | tamanho máximo por envio |
| `ADMIN_USER` / `ADMIN_PASSWORD` / `WHATSAPP` | — | usados pelo `seed.py` |

## Testes
```bash
pip install -r requirements-dev.txt
```
```bash
python -m pytest -q
```

## Colocando em produção
O servidor do `run.py` é para desenvolvimento. Em produção use um servidor WSGI:

**Linux:**
```bash
pip install gunicorn
```
```bash
SECRET_KEY="troque-por-uma-chave-longa" gunicorn -w 2 -b 0.0.0.0:8000 "app:create_app()"
```
**Windows:**
```bash
pip install waitress
```
```bash
waitress-serve --listen=0.0.0.0:8000 --call app:create_app
```
Coloque um proxy com HTTPS na frente (Nginx, Caddy ou o painel da hospedagem) e defina
`SESSION_COOKIE_SECURE=1`.

## Backup
Tudo o que o administrador cadastra fica em dois lugares — copie ambos:
- `instance/` (banco de dados `catalogo.db`)
- `app/static/uploads/` (fotos e logo)

> As imagens dos produtos de exemplo são **ilustrações geradas automaticamente** para visualizar o
> catálogo. Substitua-as pelas fotos reais das suas obras no painel.
