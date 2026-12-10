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

        columns = db.session.execute(db.text("PRAGMA table_info(produto)")).fetchall()
        if columns and not any(column[1] == "stock" for column in columns):
            db.session.execute(db.text("ALTER TABLE produto ADD COLUMN stock INTEGER NOT NULL DEFAULT 0"))
            db.session.commit()

        models.criar_dados_iniciais()

        app.register_blueprint(routes.bp)

    return app
