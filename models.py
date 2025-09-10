from app import db
from datetime import datetime

class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    senha = db.Column(db.String(200), nullable=False)
    perfil_id = db.Column(db.Integer, db.ForeignKey('perfil.id'), nullable=False)
    ativo = db.Column(db.Boolean, default=True)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)
    
    perfil = db.relationship('Perfil', backref=db.backref('usuarios', lazy=True))

class Perfil(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), unique=True, nullable=False)
    descricao = db.Column(db.String(200))
    permissoes = db.relationship('Permissao', secondary='perfil_permissao', backref=db.backref('perfis', lazy=True))

class Permissao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), unique=True, nullable=False)
    descricao = db.Column(db.String(200))

perfil_permissao = db.Table('perfil_permissao',
    db.Column('perfil_id', db.Integer, db.ForeignKey('perfil.id'), primary_key=True),
    db.Column('permissao_id', db.Integer, db.ForeignKey('permissoes.id'), primary_key=True)
)

class PalavraChave(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    palavra = db.Column(db.String(100), nullable=False)
    ativa = db.Column(db.Boolean, default=True)

class Analise(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    nome_analise = db.Column(db.String(100), nullable=False)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)
    resultado = db.Column(db.Text)  # JSON com resultados
    
    usuario = db.relationship('Usuario', backref=db.backref('analises', lazy=True))