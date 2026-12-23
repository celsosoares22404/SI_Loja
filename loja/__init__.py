import os
import secrets
from contextlib import contextmanager

from dotenv import load_dotenv
from flask import Flask
from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


def endereco_base_dados(no_vercel):
    """PostgreSQL se houver DATABASE_URL; caso contrário, um ficheiro SQLite."""
    url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if url:
        for prefixo in ("postgres://", "postgresql://"):
            if url.startswith(prefixo):
                return "postgresql+psycopg://" + url[len(prefixo):]
        return url
    # No Vercel só se pode escrever em /tmp, e o conteúdo é temporário.
    return "sqlite:////tmp/loja.db" if no_vercel else "sqlite:///loja.db"


@contextmanager
def preparacao_exclusiva():
    """Evita que duas instâncias criem as tabelas e o catálogo ao mesmo tempo."""
    if db.engine.dialect.name != "postgresql":
        yield
        return
    with db.engine.begin() as ligacao:
        ligacao.execute(db.text("SELECT pg_advisory_xact_lock(20260812)"))
        yield


def adicionar_colunas_em_falta():
    """Atualiza bases de dados SQLite antigas sem apagar os registos existentes."""
    if db.engine.dialect.name != "sqlite":
        return

    valores_iniciais = {
        "produto": {"stock": "0", "descricao_longa": "NULL", "caracteristicas": "NULL"},
        "encomenda": {
            "nome": "''",
            "email": "''",
            "telefone": "''",
            "morada": "''",
            "observacoes": "NULL",
            "total": "0",
            "estado": "'Nova'",
            "criada_em": "CURRENT_TIMESTAMP",
        },
        "item_encomenda": {
            "encomenda_id": "NULL",
            "produto_id": "NULL",
            "nome_produto": "''",
            "preco_unitario": "0",
            "quantidade": "0",
        },
    }

    for tabela, colunas in valores_iniciais.items():
        existentes = {
            coluna[1]
            for coluna in db.session.execute(db.text(f"PRAGMA table_info({tabela})"))
        }
        for coluna, valor in colunas.items():
            if coluna not in existentes:
                tipo = db.metadata.tables[tabela].c[coluna].type.compile(db.engine.dialect)
                db.session.execute(db.text(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}"))
                db.session.execute(db.text(f"UPDATE {tabela} SET {coluna} = {valor}"))

    db.session.commit()


def create_app():
    load_dotenv()

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    no_vercel = bool(os.environ.get("VERCEL"))
    app.config["SQLALCHEMY_DATABASE_URI"] = endereco_base_dados(no_vercel)
    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgresql"):
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
            "pool_pre_ping": True,
            "connect_args": {"prepare_threshold": None},  # necessário com ligações partilhadas (pgbouncer)
        }
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    # Os valores predefinidos são públicos no GitHub, por isso só servem em local.
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or (
        secrets.token_hex(32) if no_vercel else "volt-mobile-local-key"
    )
    app.config["ADMIN_PASSWORD"] = os.environ.get("ADMIN_PASSWORD") or (None if no_vercel else "admin123")
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = no_vercel

    # O Vercel recusa pedidos acima de 4,5 MB.
    app.config["MAX_CONTENT_LENGTH"] = (4 if no_vercel else 50) * 1024 * 1024
    app.config["LIMITE_IMAGENS"] = "até 4 MB no total de cada envio" if no_vercel else "até 5 MB cada"

    db.init_app(app)

    with app.app_context():
        from . import models
        from . import routes

        with preparacao_exclusiva():
            db.create_all()
            adicionar_colunas_em_falta()
            models.criar_dados_iniciais()

        app.register_blueprint(routes.bp)

    @app.cli.command("adicionar-catalogo")
    def comando_adicionar_catalogo():
        """Adiciona os produtos do catálogo que faltam na base de dados."""
        print(f"Produtos adicionados: {models.adicionar_catalogo()}")

    return app
