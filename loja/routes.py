import math
import os
from functools import wraps
from urllib.parse import urlsplit
from uuid import uuid4

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from . import db
from .models import Encomenda, FotoProduto, ImagemEnviada, ItemEncomenda, Produto


bp = Blueprint("main", __name__)

CATEGORIAS = ("Smartphones", "Smartwatches", "Acessórios")
TAMANHO_MAXIMO_IMAGEM = 5 * 1024 * 1024
MAXIMO_FOTOS = 8
TIPOS_IMAGEM = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
STOCK_MAXIMO = 1_000_000


def campo_demasiado_longo(modelo, dados):
    """Nome do primeiro campo que excede o tamanho da coluna (o PostgreSQL recusa-o)."""
    for campo, valor in dados.items():
        limite = getattr(modelo.__table__.c[campo].type, "length", None)
        if limite and isinstance(valor, str) and len(valor) > limite:
            return f"{campo} (máximo {limite} caracteres)"
    return None


def destino_seguro(destino):
    """Aceita apenas caminhos internos da loja."""
    if not destino or not destino.startswith("/") or "\\" in destino or not destino.isprintable():
        return False
    try:
        partes = urlsplit(destino)
    except ValueError:
        return False
    return not partes.scheme and not partes.netloc and not destino.startswith("//")


def login_required(view):
    @wraps(view)
    def protected_view(*args, **kwargs):
        if not session.get("admin_authenticated"):
            return redirect(url_for("main.admin_login", next=request.path))
        return view(*args, **kwargs)

    return protected_view


ORDENACOES = {
    "destaques": ("Destaques", Produto.id.asc()),
    "preco_asc": ("Preço: mais baixo", Produto.preco.asc()),
    "preco_desc": ("Preço: mais alto", Produto.preco.desc()),
    "nome": ("Nome (A-Z)", Produto.nome.asc()),
}


def ler_preco(campo):
    """Lê um preço dos filtros; valores inválidos são ignorados."""
    try:
        valor = float(request.args.get(campo, "").replace(",", "."))
    except ValueError:
        return None
    return valor if math.isfinite(valor) and valor >= 0 else None


def ler_filtros():
    categoria = request.args.get("categoria", "")
    ordenar = request.args.get("ordenar", "")
    return {
        "pesquisa": request.args.get("pesquisa", "").strip(),
        "categoria": categoria if categoria in CATEGORIAS else "",
        "marca": request.args.get("marca", "").strip(),
        "preco_min": ler_preco("preco_min"),
        "preco_max": ler_preco("preco_max"),
        "em_stock": request.args.get("em_stock") == "1",
        "em_oferta": request.args.get("em_oferta") == "1",
        "ordenar": ordenar if ordenar in ORDENACOES else "destaques",
    }


@bp.route("/")
def index():
    filtros = ler_filtros()
    query = Produto.query

    if filtros["pesquisa"]:
        termo = f"%{filtros['pesquisa']}%"
        query = query.filter(
            db.or_(
                Produto.nome.ilike(termo),
                Produto.marca.ilike(termo),
                Produto.descricao.ilike(termo),
            )
        )
    if filtros["categoria"]:
        query = query.filter(Produto.categoria == filtros["categoria"])
    if filtros["marca"]:
        query = query.filter(Produto.marca == filtros["marca"])
    if filtros["preco_min"] is not None:
        query = query.filter(Produto.preco >= filtros["preco_min"])
    if filtros["preco_max"] is not None:
        query = query.filter(Produto.preco <= filtros["preco_max"])
    if filtros["em_stock"]:
        query = query.filter(Produto.stock > 0)
    if filtros["em_oferta"]:
        query = query.filter(Produto.preco_antigo.isnot(None))

    produtos = query.order_by(ORDENACOES[filtros["ordenar"]][1]).all()
    marcas = db.session.scalars(db.select(Produto.marca).distinct().order_by(Produto.marca)).all()

    return render_template(
        "index.html",
        produtos=produtos,
        filtros=filtros,
        categorias=CATEGORIAS,
        marcas=marcas,
        ordenacoes={chave: nome for chave, (nome, _) in ORDENACOES.items()},
    )


@bp.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("admin_authenticated"):
        return redirect(url_for("main.admin"))

    if request.method == "POST":
        password = request.form.get("password", "")
        password_admin = current_app.config["ADMIN_PASSWORD"]
        if password_admin is None:
            flash("Área reservada desativada: falta definir ADMIN_PASSWORD no Vercel.", "erro")
        elif password == password_admin:
            session.clear()
            session["admin_authenticated"] = True
            next_page = request.args.get("next")
            return redirect(next_page if destino_seguro(next_page) else url_for("main.admin"))
        else:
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
        if encomenda.estado != "Cancelada":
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


class DadosInvalidos(Exception):
    """Dados do formulário de produto que não podem ser guardados."""


def dados_produto():
    try:
        stock = int(request.form.get("stock", 0))
        preco = float(request.form.get("preco", 0))
        preco_antigo = float(request.form.get("preco_antigo") or 0)
    except ValueError:
        raise DadosInvalidos("Verifique os preços e o stock.")

    if stock < 0 or any(not math.isfinite(valor) or valor < 0 for valor in (preco, preco_antigo)):
        raise DadosInvalidos("Os preços e o stock não podem ser negativos.")

    dados = {
        "nome": request.form.get("nome", "").strip(),
        "marca": request.form.get("marca", "").strip(),
        "categoria": request.form.get("categoria", "").strip(),
        "preco": preco,
        "preco_antigo": preco_antigo or None,
        "descricao": request.form.get("descricao", "").strip(),
        "stock": stock,
        "descricao_longa": request.form.get("descricao_longa", "").strip(),
        "caracteristicas": request.form.get("caracteristicas", "").strip(),
    }

    if not all(dados[campo] for campo in ("nome", "marca", "descricao")):
        raise DadosInvalidos("Preencha nome, marca e descrição.")
    if dados["categoria"] not in CATEGORIAS:
        raise DadosInvalidos("Escolha uma categoria válida.")
    if stock > STOCK_MAXIMO:
        raise DadosInvalidos(f"O stock máximo é {STOCK_MAXIMO}.")
    longo = campo_demasiado_longo(Produto, dados)
    if longo:
        raise DadosInvalidos(f"Texto demasiado longo: {longo}.")

    return dados


def tipo_imagem(inicio):
    """Identifica a imagem pelo conteúdo, porque a extensão pode ser enganadora."""
    if inicio.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if inicio.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if inicio.startswith(b"RIFF") and inicio[8:12] == b"WEBP":
        return "webp"
    return None


def ler_imagens(campo):
    """Valida as imagens enviadas, sem as guardar, e devolve pares (ficheiro, extensão)."""
    imagens = []
    for ficheiro in request.files.getlist(campo):
        if not ficheiro.filename:
            continue
        extensao = tipo_imagem(ficheiro.stream.read(12))
        tamanho = ficheiro.stream.seek(0, os.SEEK_END)
        ficheiro.stream.seek(0)
        if extensao is None:
            raise DadosInvalidos("As imagens têm de ser ficheiros JPG, PNG ou WebP.")
        if tamanho > TAMANHO_MAXIMO_IMAGEM:
            raise DadosInvalidos("Cada imagem pode ter no máximo 5 MB.")
        imagens.append((ficheiro, extensao))
    return imagens


def guardar_imagem(ficheiro, extensao):
    """Junta a imagem à sessão da base de dados e devolve a sua referência."""
    imagem = ImagemEnviada(id=uuid4().hex, tipo=TIPOS_IMAGEM[extensao], dados=ficheiro.read())
    db.session.add(imagem)
    return f"bd/{imagem.id}"


def apagar_imagem(imagem):
    """Apaga uma imagem enviada; as do catálogo inicial e os URLs não são tocados."""
    if imagem.startswith("bd/"):
        ImagemEnviada.query.filter_by(id=imagem[3:]).delete()
        db.session.commit()
    elif imagem.startswith("uploads/"):
        # Versões anteriores da loja guardavam as imagens em static/uploads.
        try:
            os.remove(os.path.join(current_app.static_folder, "uploads", os.path.basename(imagem)))
        except OSError:
            current_app.logger.warning("Não foi possível apagar a imagem %s", imagem)


@bp.route("/imagem/<imagem_id>")
def imagem_enviada(imagem_id):
    imagem = db.session.get(ImagemEnviada, imagem_id)
    if imagem is None:
        return "", 404
    resposta = Response(imagem.dados, mimetype=imagem.tipo)
    resposta.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    return resposta


@bp.app_errorhandler(413)
def ficheiro_demasiado_grande(_erro):
    flash(f"O envio é demasiado grande. Imagens: {current_app.config['LIMITE_IMAGENS']}.", "erro")
    return redirect(url_for("main.admin"))


@bp.route("/admin/produtos/adicionar", methods=["POST"])
@login_required
def adicionar_produto():
    try:
        dados = dados_produto()
        principal = ler_imagens("imagem")
        fotos = ler_imagens("fotos")
        if not principal:
            raise DadosInvalidos("Escolha uma imagem para o produto.")
        if len(fotos) > MAXIMO_FOTOS:
            raise DadosInvalidos(f"Cada produto pode ter no máximo {MAXIMO_FOTOS} fotografias adicionais.")

        produto = Produto(**dados, imagem=guardar_imagem(*principal[0]))
        produto.fotos = [FotoProduto(ficheiro=guardar_imagem(*foto)) for foto in fotos]
        db.session.add(produto)
        db.session.commit()
        flash("Produto adicionado com sucesso.", "sucesso")
    except DadosInvalidos as erro:
        flash(str(erro), "erro")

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
            principal = ler_imagens("imagem")
            novas = ler_imagens("fotos")
            a_remover = set(request.form.getlist("remover_fotos"))
            removidas = [foto for foto in produto.fotos if str(foto.id) in a_remover]
            if len(produto.fotos) - len(removidas) + len(novas) > MAXIMO_FOTOS:
                raise DadosInvalidos(f"Cada produto pode ter no máximo {MAXIMO_FOTOS} fotografias adicionais.")

            a_apagar = [foto.ficheiro for foto in removidas]
            if principal:
                a_apagar.append(produto.imagem)
                dados["imagem"] = guardar_imagem(*principal[0])
            for foto in removidas:
                produto.fotos.remove(foto)
            for foto in novas:
                produto.fotos.append(FotoProduto(ficheiro=guardar_imagem(*foto)))
            for campo, valor in dados.items():
                setattr(produto, campo, valor)
            db.session.commit()
            for imagem in a_apagar:
                apagar_imagem(imagem)
            flash("Produto atualizado com sucesso.", "sucesso")
            return redirect(url_for("main.admin"))
        except DadosInvalidos as erro:
            flash(str(erro), "erro")

    return render_template("admin/editar.html", produto=produto)


@bp.route("/admin/produtos/<int:produto_id>/eliminar", methods=["POST"])
@login_required
def eliminar_produto(produto_id):
    produto = db.session.get(Produto, produto_id)
    if produto is None:
        flash("Produto não encontrado.", "erro")
    else:
        # O SQLite pode reutilizar o id; as encomendas antigas não podem apontar para outro produto.
        ItemEncomenda.query.filter_by(produto_id=produto.id).update({"produto_id": None})
        imagens = [produto.imagem, *(foto.ficheiro for foto in produto.fotos)]
        db.session.delete(produto)
        db.session.commit()
        for imagem in imagens:
            apagar_imagem(imagem)
        flash("Produto eliminado.", "sucesso")

    return redirect(url_for("main.admin"))


def ajustar_stock(encomenda, novo_estado):
    """Repõe o stock ao cancelar e volta a descontá-lo ao reativar.

    Devolve False se não houver stock suficiente para reativar a encomenda.
    """
    estava_cancelada = encomenda.estado == "Cancelada"
    fica_cancelada = novo_estado == "Cancelada"
    if estava_cancelada == fica_cancelada:
        return True

    linhas = []
    for item in encomenda.itens:
        produto = db.session.get(Produto, item.produto_id) if item.produto_id else None
        if produto:
            linhas.append((produto, item.quantidade))

    if estava_cancelada and any(produto.stock < quantidade for produto, quantidade in linhas):
        return False

    for produto, quantidade in linhas:
        produto.stock += quantidade if fica_cancelada else -quantidade
    return True


@bp.route("/admin/encomendas/<int:encomenda_id>/estado", methods=["POST"])
@login_required
def atualizar_estado_encomenda(encomenda_id):
    encomenda = db.session.get(Encomenda, encomenda_id)
    if encomenda:
        estado = request.form.get("estado", "Nova")
        if estado in ("Nova", "Confirmada", "Preparação", "Enviada", "Entregue", "Cancelada"):
            if ajustar_stock(encomenda, estado):
                encomenda.estado = estado
                db.session.commit()
                flash("Estado da encomenda atualizado.", "sucesso")
            else:
                flash("Não há stock suficiente para reativar esta encomenda.", "erro")
    return redirect(url_for("main.admin"))


def ler_carrinho():
    """Junta o carrinho da sessão aos produtos que ainda têm stock."""
    linhas = []
    for produto_id, quantidade in session.get("carrinho", {}).items():
        produto = db.session.get(Produto, int(produto_id))
        if produto and produto.stock > 0:
            linhas.append((produto, min(max(int(quantidade), 1), produto.stock)))
    return linhas


def obter_carrinho():
    """Devolve os itens, o total e se o carrinho teve de ser corrigido."""
    linhas = ler_carrinho()
    atualizado = {str(produto.id): quantidade for produto, quantidade in linhas}
    alterado = atualizado != session.get("carrinho", {})
    if alterado:
        session["carrinho"] = atualizado
        flash("O carrinho foi atualizado porque o stock de um ou mais produtos mudou.", "erro")

    itens = [
        {"produto": produto, "quantidade": quantidade, "subtotal": produto.preco * quantidade}
        for produto, quantidade in linhas
    ]
    return itens, sum(item["subtotal"] for item in itens), alterado


@bp.app_context_processor
def contexto_carrinho():
    return {"quantidade_carrinho": sum(quantidade for _, quantidade in ler_carrinho())}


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
    itens, total, _ = obter_carrinho()
    return render_template("carrinho.html", itens=itens, total=total)


@bp.route("/carrinho/atualizar/<int:produto_id>", methods=["POST"])
def atualizar_carrinho(produto_id):
    try:
        quantidade = int(request.form.get("quantidade", 1))
    except ValueError:
        flash("Indique uma quantidade válida.", "erro")
        return redirect(url_for("main.carrinho"))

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
    itens, total, alterado = obter_carrinho()
    if alterado:
        # O cliente deve rever o carrinho antes de confirmar.
        return redirect(url_for("main.carrinho"))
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

    observacoes = request.form.get("observacoes", "").strip()
    longo = campo_demasiado_longo(Encomenda, {
        "nome": nome, "email": email, "telefone": telefone, "morada": morada, "observacoes": observacoes,
    })
    if longo:
        flash(f"Texto demasiado longo: {longo}.", "erro")
        return redirect(url_for("main.carrinho"))

    encomenda = Encomenda(
        nome=nome,
        email=email,
        telefone=telefone,
        morada=morada,
        observacoes=observacoes,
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
    session["encomendas"] = session.get("encomendas", []) + [encomenda.id]
    flash("Encomenda registada com sucesso. Não houve qualquer pagamento.", "sucesso")
    return redirect(url_for("main.confirmacao_encomenda", encomenda_id=encomenda.id))


@bp.route("/encomenda/<int:encomenda_id>/confirmacao")
def confirmacao_encomenda(encomenda_id):
    encomenda = db.session.get(Encomenda, encomenda_id)
    autorizado = session.get("admin_authenticated") or encomenda_id in session.get("encomendas", [])
    if encomenda is None or not autorizado:
        return render_template("404.html"), 404
    return render_template("confirmacao.html", encomenda=encomenda)
