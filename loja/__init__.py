import os

from dotenv import load_dotenv
from flask import Flask
from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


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

    db.init_app(app)

    with app.app_context():
        from . import models
        from . import routes

        db.create_all()

        encomenda_columns = db.session.execute(db.text("PRAGMA table_info(encomenda)")).fetchall()
        encomenda_required = {"nome", "email", "telefone", "morada", "observacoes", "total", "estado", "criada_em"}
        if encomenda_columns:
            existing_encomenda_columns = {column[1] for column in encomenda_columns}
            if not encomenda_required.issubset(existing_encomenda_columns):
                db.session.execute(db.text("DROP TABLE IF EXISTS item_encomenda"))
                db.session.execute(db.text("DROP TABLE IF EXISTS encomenda"))
                db.session.commit()
                db.create_all()

        item_columns = db.session.execute(db.text("PRAGMA table_info(item_encomenda)")).fetchall()
        item_required = {"encomenda_id", "produto_id", "nome_produto", "preco_unitario", "quantidade"}
        if item_columns:
            existing_item_columns = {column[1] for column in item_columns}
            if not item_required.issubset(existing_item_columns):
                db.session.execute(db.text("DROP TABLE IF EXISTS item_encomenda"))
                db.session.commit()
                db.create_all()

        columns = db.session.execute(db.text("PRAGMA table_info(produto)")).fetchall()
        if columns and not any(column[1] == "stock" for column in columns):
            db.session.execute(db.text("ALTER TABLE produto ADD COLUMN stock INTEGER NOT NULL DEFAULT 0"))
            db.session.commit()

        models.criar_dados_iniciais()

        app.register_blueprint(routes.bp)

    return app
