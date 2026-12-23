import os

from dotenv import load_dotenv
from flask import Flask
from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


def adicionar_colunas_em_falta():
    """Atualiza bases de dados antigas sem apagar os registos existentes."""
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
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///loja.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "volt-mobile-local-key")
    app.config["ADMIN_PASSWORD"] = os.environ.get("ADMIN_PASSWORD", "admin123")

    app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # total por envio; cada imagem até 5 MB

    db.init_app(app)

    with app.app_context():
        from . import models
        from . import routes

        db.create_all()

        adicionar_colunas_em_falta()
        models.criar_dados_iniciais()

        app.register_blueprint(routes.bp)

    @app.cli.command("adicionar-catalogo")
    def comando_adicionar_catalogo():
        """Adiciona os produtos do catálogo que faltam na base de dados."""
        print(f"Produtos adicionados: {models.adicionar_catalogo()}")

    return app
