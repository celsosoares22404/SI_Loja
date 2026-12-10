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
from .models import Encomenda, ItemEncomenda, Produto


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
    encomendas = Encomenda.query.order_by(Encomenda.criada_em.desc()).all()

    clientes_por_email = {}
    for encomenda in encomendas:
        chave = encomenda.email.strip().lower()
        if chave not in clientes_por_email:
            clientes_por_email[chave] = {
                "nome": encomenda.nome,
                "email": encomenda.email,
                "telefone": encomenda.telefone,
                "morada": encomenda.morada,
                "numero_encomendas": 0,
                "total_gasto": 0,
                "ultima_encomenda": encomenda.criada_em,
            }

        cliente = clientes_por_email[chave]
        cliente["numero_encomendas"] += 1
        cliente["total_gasto"] += encomenda.total
        if encomenda.criada_em > cliente["ultima_encomenda"]:
            cliente["ultima_encomenda"] = encomenda.criada_em

    clientes = sorted(clientes_por_email.values(), key=lambda cliente: cliente["ultima_encomenda"], reverse=True)
    return render_template(
        "admin/dashboard.html",
        produtos=produtos,
        encomendas=encomendas,
        clientes=clientes,
    )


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


@bp.route("/admin/encomendas/<int:encomenda_id>/estado", methods=["POST"])
@login_required
def atualizar_estado_encomenda(encomenda_id):
    encomenda = db.session.get(Encomenda, encomenda_id)
    if encomenda:
        estado = request.form.get("estado", "Nova")
        if estado in ("Nova", "Confirmada", "Preparação", "Enviada", "Entregue", "Cancelada"):
            encomenda.estado = estado
            db.session.commit()
            flash("Estado da encomenda atualizado.", "sucesso")
    return redirect(url_for("main.admin"))


def obter_carrinho():
    carrinho = session.get("carrinho", {})
    itens = []
    total = 0

    for produto_id, quantidade in carrinho.items():
        produto = db.session.get(Produto, int(produto_id))
        if produto:
            quantidade = min(max(int(quantidade), 1), produto.stock)
            subtotal = produto.preco * quantidade
            itens.append({"produto": produto, "quantidade": quantidade, "subtotal": subtotal})
            total += subtotal

    return itens, total


@bp.app_context_processor
def contexto_carrinho():
    carrinho = session.get("carrinho", {})
    return {"quantidade_carrinho": sum(int(q) for q in carrinho.values())}


@bp.route("/produto/<int:produto_id>")
def detalhe_produto(produto_id):
    produto = db.session.get(Produto, produto_id)
    if produto is None:
        return render_template("404.html"), 404

    relacionados = Produto.query.filter(
        Produto.categoria == produto.categoria,
        Produto.id != produto.id,
    ).limit(4).all()
    return render_template("produto.html", produto=produto, relacionados=relacionados)


@bp.route("/carrinho/adicionar/<int:produto_id>", methods=["POST"])
def adicionar_ao_carrinho(produto_id):
    produto = db.session.get(Produto, produto_id)
    if produto is None:
        flash("Produto não encontrado.", "erro")
        return redirect(url_for("main.index"))

    if produto.stock < 1:
        flash("Este produto está esgotado.", "erro")
        return redirect(request.referrer or url_for("main.index"))

    carrinho = session.get("carrinho", {})
    quantidade = int(carrinho.get(str(produto_id), 0)) + 1
    carrinho[str(produto_id)] = min(quantidade, produto.stock)
    session["carrinho"] = carrinho
    session.modified = True
    flash("Produto adicionado ao carrinho.", "sucesso")
    return redirect(request.referrer or url_for("main.carrinho"))


@bp.route("/carrinho")
def carrinho():
    itens, total = obter_carrinho()
    return render_template("carrinho.html", itens=itens, total=total)


@bp.route("/carrinho/atualizar/<int:produto_id>", methods=["POST"])
def atualizar_carrinho(produto_id):
    quantidade = int(request.form.get("quantidade", 1))
    carrinho = session.get("carrinho", {})
    produto = db.session.get(Produto, produto_id)

    if produto and quantidade > 0:
        carrinho[str(produto_id)] = min(quantidade, produto.stock)
    elif str(produto_id) in carrinho:
        carrinho.pop(str(produto_id))

    session["carrinho"] = carrinho
    session.modified = True
    return redirect(url_for("main.carrinho"))


@bp.route("/carrinho/remover/<int:produto_id>", methods=["POST"])
def remover_carrinho(produto_id):
    carrinho = session.get("carrinho", {})
    carrinho.pop(str(produto_id), None)
    session["carrinho"] = carrinho
    session.modified = True
    return redirect(url_for("main.carrinho"))


@bp.route("/encomendar", methods=["POST"])
def encomendar():
    itens, total = obter_carrinho()
    if not itens:
        flash("O carrinho está vazio.", "erro")
        return redirect(url_for("main.carrinho"))

    nome = request.form.get("nome", "").strip()
    email = request.form.get("email", "").strip()
    telefone = request.form.get("telefone", "").strip()
    morada = request.form.get("morada", "").strip()

    if not nome or not email or not telefone or not morada:
        flash("Preencha todos os dados de entrega.", "erro")
        return redirect(url_for("main.carrinho"))

    encomenda = Encomenda(
        nome=nome,
        email=email,
        telefone=telefone,
        morada=morada,
        observacoes=request.form.get("observacoes", "").strip(),
        total=total,
    )

    for item in itens:
        produto = item["produto"]
        quantidade = item["quantidade"]

        if produto.stock < quantidade:
            db.session.rollback()
            flash("Existe um produto com stock insuficiente.", "erro")
            return redirect(url_for("main.carrinho"))

        produto.stock -= quantidade
        encomenda.itens.append(ItemEncomenda(
            produto_id=produto.id,
            nome_produto=produto.nome,
            preco_unitario=produto.preco,
            quantidade=quantidade,
        ))

    db.session.add(encomenda)
    db.session.commit()
    session.pop("carrinho", None)
    flash("Encomenda registada com sucesso. Não houve qualquer pagamento.", "sucesso")
    return redirect(url_for("main.confirmacao_encomenda", encomenda_id=encomenda.id))


@bp.route("/encomenda/<int:encomenda_id>/confirmacao")
def confirmacao_encomenda(encomenda_id):
    encomenda = db.session.get(Encomenda, encomenda_id)
    if encomenda is None:
        return render_template("404.html"), 404
    return render_template("confirmacao.html", encomenda=encomenda)
