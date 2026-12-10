from functools import wraps

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from . import db
from .models import Produto


bp = Blueprint("main", __name__)


def login_required(view):
    @wraps(view)
    def protected_view(*args, **kwargs):
        if not session.get("admin_authenticated"):
            return redirect(url_for("main.admin_login", next=request.path))
        return view(*args, **kwargs)

    return protected_view


@bp.route("/")
def index():
    categoria = request.args.get("categoria", "Todos")
    pesquisa = request.args.get("pesquisa", "").strip()

    query = Produto.query

    if categoria != "Todos":
        query = query.filter_by(categoria=categoria)

    if pesquisa:
        termo = f"%{pesquisa}%"
        query = query.filter(
            db.or_(
                Produto.nome.ilike(termo),
                Produto.marca.ilike(termo),
            )
        )

    produtos = query.all()
    categorias = ["Todos", "Smartphones", "Smartwatches", "Acessórios"]

    return render_template(
        "index.html",
        produtos=produtos,
        categorias=categorias,
        categoria=categoria,
    )


@bp.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("admin_authenticated"):
        return redirect(url_for("main.admin"))

    if request.method == "POST":
        password = request.form.get("password", "")
        if password == current_app.config["ADMIN_PASSWORD"]:
            session.clear()
            session["admin_authenticated"] = True
            next_page = request.args.get("next")
            return redirect(next_page or url_for("main.admin"))
        flash("Password incorreta.", "erro")

    return render_template("admin/login.html")


@bp.route("/admin/logout", methods=["POST"])
@login_required
def admin_logout():
    session.clear()
    flash("Sessão terminada.", "sucesso")
    return redirect(url_for("main.index"))


@bp.route("/admin")
@login_required
def admin():
    produtos = Produto.query.order_by(Produto.id.desc()).all()
    return render_template("admin/dashboard.html", produtos=produtos)


def dados_produto():
    stock = int(request.form.get("stock", 0))
    return {
        "nome": request.form.get("nome", "").strip(),
        "marca": request.form.get("marca", "").strip(),
        "categoria": request.form.get("categoria", "").strip(),
        "preco": float(request.form.get("preco", 0)),
        "preco_antigo": float(request.form.get("preco_antigo") or 0) or None,
        "imagem": request.form.get("imagem", "").strip(),
        "descricao": request.form.get("descricao", "").strip(),
        "stock": max(stock, 0),
    }


@bp.route("/admin/produtos/adicionar", methods=["POST"])
@login_required
def adicionar_produto():
    try:
        dados = dados_produto()
        if not dados["nome"] or not dados["marca"] or not dados["imagem"]:
            flash("Preencha nome, marca e imagem.", "erro")
            return redirect(url_for("main.admin"))

        db.session.add(Produto(**dados))
        db.session.commit()
        flash("Produto adicionado com sucesso.", "sucesso")
    except (TypeError, ValueError):
        db.session.rollback()
        flash("Verifique os preços e o stock.", "erro")

    return redirect(url_for("main.admin"))


@bp.route("/admin/produtos/<int:produto_id>/editar", methods=["GET", "POST"])
@login_required
def editar_produto(produto_id):
    produto = db.session.get(Produto, produto_id)
    if produto is None:
        flash("Produto não encontrado.", "erro")
        return redirect(url_for("main.admin"))

    if request.method == "POST":
        try:
            dados = dados_produto()
            for campo, valor in dados.items():
                setattr(produto, campo, valor)
            db.session.commit()
            flash("Produto atualizado com sucesso.", "sucesso")
            return redirect(url_for("main.admin"))
        except (TypeError, ValueError):
            db.session.rollback()
            flash("Verifique os preços e o stock.", "erro")

    return render_template("admin/editar.html", produto=produto)


@bp.route("/admin/produtos/<int:produto_id>/eliminar", methods=["POST"])
@login_required
def eliminar_produto(produto_id):
    produto = db.session.get(Produto, produto_id)
    if produto is None:
        flash("Produto não encontrado.", "erro")
    else:
        db.session.delete(produto)
        db.session.commit()
        flash("Produto eliminado.", "sucesso")

    return redirect(url_for("main.admin"))
