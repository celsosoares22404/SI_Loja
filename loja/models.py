from datetime import datetime

from . import db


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


def criar_dados_iniciais():
    if Produto.query.first():
        return

    produtos = [
        Produto(nome="Galaxy S25 Ultra", marca="Samsung", categoria="Smartphones", preco=1299.90, preco_antigo=1399.90,
                imagem="https://images.unsplash.com/photo-1610945415295-d9bbf067e59c?auto=format&fit=crop&w=900&q=85",
                descricao="256 GB · 12 GB RAM · Câmara 200 MP", stock=12),
        Produto(nome="iPhone 16 Pro", marca="Apple", categoria="Smartphones", preco=1199.00,
                imagem="https://images.unsplash.com/photo-1592750475338-74b7b21085ab?auto=format&fit=crop&w=900&q=85",
                descricao="128 GB · Titanio · Câmara Pro", stock=4),
        Produto(nome="Pixel 9 Pro", marca="Google", categoria="Smartphones", preco=999.90,
                imagem="https://images.unsplash.com/photo-1598327105666-5b89351aff97?auto=format&fit=crop&w=900&q=85",
                descricao="256 GB · Android puro · IA integrada", stock=8),
        Produto(nome="Xiaomi 14T Pro", marca="Xiaomi", categoria="Smartphones", preco=749.90, preco_antigo=799.90,
                imagem="https://images.unsplash.com/photo-1580910051074-3eb694886505?auto=format&fit=crop&w=900&q=85",
                descricao="512 GB · 12 GB RAM · Carga rápida", stock=3),
        Produto(nome="Apple Watch Series 10", marca="Apple", categoria="Smartwatches", preco=449.00,
                imagem="https://images.unsplash.com/photo-1434493789847-2f02dc6ca35d?auto=format&fit=crop&w=900&q=85",
                descricao="GPS · Caixa de alumínio · 42 mm", stock=7),
        Produto(nome="Galaxy Watch 7", marca="Samsung", categoria="Smartwatches", preco=329.90,
                imagem="https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=900&q=85",
                descricao="Bluetooth · GPS · Resistência à água", stock=0)
    ]

    db.session.add_all(produtos)
    db.session.commit()
