from datetime import datetime

from flask import url_for

from . import db
from .catalogo import PRODUTOS


def endereco_imagem(imagem):
    """Endereço da imagem: guardada na base de dados, ficheiro em static ou URL externo."""
    if imagem.startswith(("http://", "https://")):
        return imagem
    if imagem.startswith("bd/"):
        return url_for("main.imagem_enviada", imagem_id=imagem[3:])
    return url_for("static", filename=imagem)


class Produto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    marca = db.Column(db.String(80), nullable=False)
    categoria = db.Column(db.String(50), nullable=False)
    preco = db.Column(db.Float, nullable=False)
    preco_antigo = db.Column(db.Float)
    imagem = db.Column(db.String(500), nullable=False)
    descricao = db.Column(db.String(300), nullable=False)
    stock = db.Column(db.Integer, nullable=False, default=0)
    descricao_longa = db.Column(db.Text)
    caracteristicas = db.Column(db.Text)  # uma por linha, no formato "Nome: valor"
    fotos = db.relationship("FotoProduto", cascade="all, delete-orphan", order_by="FotoProduto.id")

    @property
    def imagem_url(self):
        return endereco_imagem(self.imagem)

    @property
    def lista_caracteristicas(self):
        """Pares (nome, valor); o nome fica vazio nas linhas sem dois pontos."""
        pares = []
        for linha in (self.caracteristicas or "").splitlines():
            nome, separador, valor = linha.partition(":")
            if not separador:
                nome, valor = "", linha
            if valor.strip():
                pares.append((nome.strip(), valor.strip()))
        return pares


class FotoProduto(db.Model):
    """Fotografias adicionais; a principal está em Produto.imagem."""

    id = db.Column(db.Integer, primary_key=True)
    produto_id = db.Column(db.Integer, db.ForeignKey("produto.id"), nullable=False)
    ficheiro = db.Column(db.String(500), nullable=False)

    @property
    def url(self):
        return endereco_imagem(self.ficheiro)


class ImagemEnviada(db.Model):
    """Imagens enviadas na área reservada. Ficam na base de dados porque o Vercel não guarda ficheiros."""

    id = db.Column(db.String(32), primary_key=True)
    tipo = db.Column(db.String(20), nullable=False)
    dados = db.Column(db.LargeBinary, nullable=False)


class Encomenda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), nullable=False)
    telefone = db.Column(db.String(40), nullable=False)
    morada = db.Column(db.String(300), nullable=False)
    observacoes = db.Column(db.String(500))
    total = db.Column(db.Float, nullable=False)
    estado = db.Column(db.String(40), nullable=False, default="Nova")
    criada_em = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    itens = db.relationship("ItemEncomenda", backref="encomenda", cascade="all, delete-orphan", lazy=True)


class ItemEncomenda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    encomenda_id = db.Column(db.Integer, db.ForeignKey("encomenda.id"), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey("produto.id"), nullable=True)
    nome_produto = db.Column(db.String(120), nullable=False)
    preco_unitario = db.Column(db.Float, nullable=False)
    quantidade = db.Column(db.Integer, nullable=False)


def adicionar_catalogo():
    """Adiciona os produtos do catálogo que ainda não existem e devolve quantos criou.

    Nos que já existem, preenche apenas a informação que estiver em falta.
    """
    existentes = {produto.nome: produto for produto in Produto.query}
    novos = 0
    for item in PRODUTOS:
        dados = dict(item, caracteristicas="\n".join(item["caracteristicas"]))
        fotos = dados.pop("fotos")
        produto = existentes.get(dados["nome"])
        if produto is None:
            produto = Produto(**dados)
            db.session.add(produto)
            novos += 1
        else:
            if produto.imagem.startswith("https://images.unsplash.com/"):
                # Versões antigas da loja usavam imagens externas.
                produto.imagem = dados["imagem"]
            produto.descricao_longa = produto.descricao_longa or dados["descricao_longa"]
            produto.caracteristicas = produto.caracteristicas or dados["caracteristicas"]
        if not produto.fotos:
            produto.fotos = [FotoProduto(ficheiro=ficheiro) for ficheiro in fotos]
    db.session.commit()
    return novos


def criar_dados_iniciais():
    if not Produto.query.first():
        adicionar_catalogo()
