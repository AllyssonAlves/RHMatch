from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text, inspect
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import re
import PyPDF2
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from werkzeug.utils import secure_filename
import tempfile

# Configuração do Flask
app = Flask(__name__)
app.secret_key = 'rhmatch_secret_key_2024_producao'

# Configurações de sessão e CORS para funcionar em IP público
app.config.update(
    SESSION_COOKIE_SECURE=False,  # Para desenvolvimento, True em produção com HTTPS
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    PREFERRED_URL_SCHEME='http'
)

# Configuração do Banco de Dados
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{os.path.join(basedir, "rhmatch.db")}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Configuração para upload de arquivos
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Palavras-chave para análise
PALAVRAS_CHAVE = ["Python", "JavaScript", "Java", "SQL", "HTML", "CSS", 
                  "React", "Angular", "Vue", "Node.js", "Django", "Flask",
                  "AWS", "Azure", "Docker", "Kubernetes", "Git", "Linux",
                  "Analise", "Desenvolvimento", "Programação", "Backend",
                  "Frontend", "Fullstack", "Mobile", "Web", "Design", "UX/UI",
                  "Banco de Dados", "API", "REST", "GraphQL", "Testes", "QA",
                  "Scrum", "Ágil", "DevOps", "CI/CD", "Machine Learning", "AI"]

db = SQLAlchemy(app)

# Modelos do Banco de Dados
class Usuario(db.Model):
    __tablename__ = 'usuarios'
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    senha = db.Column(db.String(200), nullable=False)
    tipo = db.Column(db.String(20), default='candidato')
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

class Vaga(db.Model):
    __tablename__ = 'vagas'
    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(100), nullable=False)
    descricao = db.Column(db.Text, nullable=False)
    requisitos = db.Column(db.Text, nullable=False)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='ativa')

class Candidatura(db.Model):
    __tablename__ = 'candidaturas'
    id = db.Column(db.Integer, primary_key=True)
    candidato_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    vaga_id = db.Column(db.Integer, db.ForeignKey('vagas.id'), nullable=False)
    data_candidatura = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='pendente')
    
    candidato = db.relationship('Usuario', foreign_keys=[candidato_id])
    vaga = db.relationship('Vaga', foreign_keys=[vaga_id])

class Analise(db.Model):
    __tablename__ = 'analise'
    id = db.Column(db.Integer, primary_key=True)
    vaga_id = db.Column(db.Integer, db.ForeignKey('vagas.id'), nullable=False)
    candidato_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    compatibilidade = db.Column(db.Float, nullable=False)
    pontos_fortes = db.Column(db.Text, nullable=False)
    pontos_fracos = db.Column(db.Text, nullable=False)
    recomendacoes = db.Column(db.Text, nullable=False)
    data_analise = db.Column(db.DateTime, default=datetime.utcnow)
    nome_relatorio = db.Column(db.String(100), nullable=True)
    
    vaga = db.relationship('Vaga', foreign_keys=[vaga_id])
    candidato = db.relationship('Usuario', foreign_keys=[candidato_id])

# Funções de análise de currículos
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extrair_palavras_chave(pdf_path, palavras_chave, contexto=40):
    """Extrai palavras-chave de um PDF e retorna suas ocorrências e trechos."""
    try:
        with open(pdf_path, 'rb') as file:
            leitor = PyPDF2.PdfReader(file)
            
            texto = ""
            for pagina in leitor.pages:
                if pagina.extract_text():
                    texto += pagina.extract_text() + " "
            
            texto_lower = texto.lower()
            resultados = {}
            
            for palavra in palavras_chave:
                palavra_lower = palavra.lower()
                ocorrencias = [m.start() for m in re.finditer(re.escape(palavra_lower), texto_lower)]
                
                if ocorrencias:
                    trechos = []
                    for pos in ocorrencias:
                        inicio = max(0, pos - contexto)
                        fim = min(len(texto), pos + len(palavra) + contexto)
                        trecho = texto[inicio:fim].strip()
                        # Destacar a palavra-chave no trecho
                        trecho_destacado = re.sub(
                            re.compile(re.escape(palavra), re.IGNORECASE), 
                            lambda match: f"<b>{match.group(0)}</b>", 
                            trecho
                        )
                        trechos.append(trecho_destacado)
                    
                    resultados[palavra] = {
                        "quantidade": len(ocorrencias),
                        "trechos": trechos
                    }
            
            return resultados, texto
    except Exception as e:
        print(f"Erro ao extrair texto do PDF: {e}")
        return {}, ""

def calcular_pontuacao(resultados):
    """Calcula pontuação baseada nas palavras-chave encontradas."""
    return sum(dados["quantidade"] for dados in resultados.values())

def gerar_relatorio_analise(candidato_nome, resultados, pontuacao, texto_completo):
    """Gera relatório HTML para exibição na web."""
    if not resultados:
        return "<p>Nenhuma palavra-chave encontrada no currículo.</p>"
    
    relatorio = f"""
    <div class="card mb-4">
        <div class="card-header bg-primary text-white">
            <h5 class="mb-0">📊 Análise de Currículo - {candidato_nome}</h5>
        </div>
        <div class="card-body">
            <div class="row mb-4">
                <div class="col-md-6">
                    <div class="card bg-light">
                        <div class="card-body text-center">
                            <h3 class="display-4">{pontuacao}</h3>
                            <p class="mb-0">Pontuação Total</p>
                        </div>
                    </div>
                </div>
                <div class="col-md-6">
                    <div class="card bg-info text-white">
                        <div class="card-body text-center">
                            <h3 class="display-4">{len(resultados)}</h3>
                            <p class="mb-0">Palavras-chave Encontradas</p>
                        </div>
                    </div>
                </div>
            </div>
    """
    
    # Tabela de palavras-chave
    relatorio += """
    <h6>📋 Palavras-chave Encontradas:</h6>
    <div class="table-responsive">
        <table class="table table-striped table-bordered">
            <thead class="table-dark">
                <tr>
                    <th>Palavra-chave</th>
                    <th>Ocorrências</th>
                    <th>Relevância</th>
                </tr>
            </thead>
            <tbody>
    """
    
    for palavra, dados in resultados.items():
        relevancia = "⭐" * min(dados["quantidade"], 5)
        relatorio += f"""
                <tr>
                    <td><strong>{palavra}</strong></td>
                    <td>{dados["quantidade"]}</td>
                    <td>{relevancia}</td>
                </tr>
        """
    
    relatorio += """
            </tbody>
        </table>
    </div>
    """
    
    # Trechos relevantes
    relatorio += """
    <h6 class="mt-4">🔍 Trechos Relevantes:</h6>
    <div class="accordion" id="accordionTrechos">
    """
    
    for i, (palavra, dados) in enumerate(resultados.items()):
        relatorio += f"""
        <div class="accordion-item">
            <h2 class="accordion-header" id="heading{i}">
                <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#collapse{i}" aria-expanded="false" aria-controls="collapse{i}">
                    {palavra} ({dados["quantidade"]} ocorrências)
                </button>
            </h2>
            <div id="collapse{i}" class="accordion-collapse collapse" aria-labelledby="heading{i}" data-bs-parent="#accordionTrechos">
                <div class="accordion-body">
        """
        
        for trecho in dados["trechos"]:
            relatorio += f"""
                    <div class="card mb-2">
                        <div class="card-body">
                            <p class="mb-0">{trecho}</p>
                        </div>
                    </div>
            """
        
        relatorio += """
                </div>
            </div>
        </div>
        """
    
    relatorio += """
        </div>
    </div>
    """
    
    # Texto completo (colapsado)
    relatorio += f"""
    <h6 class="mt-4">📄 Texto Extraído do Currículo:</h6>
    <div class="accordion mb-4">
        <div class="accordion-item">
            <h2 class="accordion-header" id="headingTexto">
                <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#collapseTexto" aria-expanded="false" aria-controls="collapseTexto">
                    Ver texto completo do currículo
                </button>
            </h2>
            <div id="collapseTexto" class="accordion-collapse collapse" aria-labelledby="headingTexto">
                <div class="accordion-body">
                    <pre style="white-space: pre-wrap; font-size: 0.9em;">{texto_completo[:2000]}...</pre>
                </div>
            </div>
        </div>
    </div>
    """
    
    relatorio += """
        </div>
    </div>
    """
    
    return relatorio

# Inicialização do Banco de Dados
def init_db():
    with app.app_context():
        try:
            # Criar tabelas se não existirem
            db.create_all()
            print("✅ Tabelas criadas/verificadas com sucesso!")
            
            # Criar usuário admin padrão
            admin_existe = Usuario.query.filter_by(email='admin@rhmatch.com').first()
            if not admin_existe:
                admin = Usuario(
                    nome='Administrador RhMatch',
                    email='admin@rhmatch.com',
                    senha=generate_password_hash('admin123'),
                    tipo='admin'
                )
                db.session.add(admin)
                db.session.commit()
                print("✅ Usuário admin criado: admin@rhmatch.com / admin123")
            else:
                print(f"✅ Usuário admin já existe: {admin_existe.email}")
                print(f"📋 Tipo do admin: {admin_existe.tipo}")
            
            # Criar algumas vagas de exemplo se não existirem
            vagas_existem = Vaga.query.first()
            if not vagas_existem:
                try:
                    vagas_data = [
                        {'titulo': 'Desenvolvedor Python Junior', 'descricao': 'Vaga para desenvolvedor Python iniciante.', 'requisitos': 'Python básico', 'status': 'ativa'},
                        {'titulo': 'Analista de Dados', 'descricao': 'Vaga para analista de dados.', 'requisitos': 'SQL e Python', 'status': 'ativa'}
                    ]
                    
                    for vaga_info in vagas_data:
                        vaga = Vaga(**vaga_info)
                        db.session.add(vaga)
                    
                    db.session.commit()
                    print("✅ Vagas de exemplo criadas!")
                    
                except Exception as e:
                    db.session.rollback()
                    print(f"⚠️  Erro ao criar vagas: {e}")
                        
        except Exception as e:
            print(f"❌ Erro crítico na inicialização do banco: {e}")

# Middleware para verificar autenticação
@app.before_request
def before_request():
    routes_publicas = ['login', 'cadastro', 'homepage', 'static', 'vagas_publicas', 'debug_usuarios', 'debug_sessao']
    routes_admin = ['admin_dashboard', 'candidaturas_recebidas', 'analise_curriculos', 'analisar_curriculo', 
                   'gerentes_analise', 'promover_gerente', 'rebaixar_gerente']
    
    # Se tentando acessar rota admin sem estar logado
    if request.endpoint and any(rota in request.endpoint for rota in ['admin', 'analise', 'gerente']):
        if 'usuario_id' not in session:
            flash('Faça login para acessar esta área', 'error')
            return redirect(url_for('login'))
        elif session.get('usuario_email') != 'admin@rhmatch.com' and session.get('usuario_tipo') != 'gerente':
            flash('Acesso restrito a administradores!', 'error')
            return redirect(url_for('dashboard'))
    
    # Se tentando acessar rota protegida sem estar logado
    elif request.endpoint not in routes_publicas and 'usuario_id' not in session:
        return redirect(url_for('login'))

# Rotas Públicas
@app.route('/', endpoint='homepage')
def index():
    return render_template('index.html')

@app.route('/vagas', endpoint='vagas_publicas')
def vagas_publicas():
    try:
        vagas = Vaga.query.filter_by(status='ativa').all()
        return render_template('vagas_disponiveis_publico.html', vagas=vagas)
    except Exception as e:
        flash('Erro ao carregar vagas.', 'error')
        return render_template('vagas_disponiveis_publico.html', vagas=[])

@app.route('/login', methods=['GET', 'POST'], endpoint='login')
def login():
    if request.method == 'POST':
        email = request.form['email']
        senha = request.form['senha']
        
        try:
            print(f"📧 Tentativa de login com email: {email}")
            
            usuario = Usuario.query.filter_by(email=email).first()
            
            if usuario:
                print(f"✅ Usuário encontrado: {usuario.email}")
                print(f"🔑 Tipo de usuário: {usuario.tipo}")
                
                # Verificar senha
                senha_correta = check_password_hash(usuario.senha, senha)
                print(f"🔐 Senha correta? {senha_correta}")
                
                if senha_correta:
                    session['usuario_id'] = usuario.id
                    session['usuario_nome'] = usuario.nome
                    session['usuario_tipo'] = usuario.tipo
                    session['usuario_email'] = usuario.email
                    
                    print(f"🎉 Login bem-sucedido! Redirecionando...")
                    
                    if usuario.email == 'admin@rhmatch.com':
                        flash('Login administrativo realizado com sucesso!', 'success')
                        return redirect(url_for('admin_dashboard'))
                    else:
                        flash('Login realizado com sucesso!', 'success')
                        return redirect(url_for('dashboard'))
                else:
                    print("❌ Senha incorreta")
                    flash('Email ou senha incorretos!', 'error')
            else:
                print("❌ Usuário não encontrado")
                flash('Email ou senha incorretos!', 'error')
                
        except Exception as e:
            print(f"💥 Erro no login: {e}")
            flash('Erro no sistema. Tente novamente.', 'error')
    
    return render_template('login.html')

@app.route('/cadastro', methods=['GET', 'POST'], endpoint='cadastro')
def cadastro():
    if request.method == 'POST':
        nome = request.form['nome']
        email = request.form['email']
        senha = request.form['senha']
        
        try:
            if Usuario.query.filter_by(email=email).first():
                flash('Email já cadastrado!', 'error')
                return redirect(url_for('cadastro'))
            
            novo_usuario = Usuario(
                nome=nome,
                email=email,
                senha=generate_password_hash(senha),
                tipo='candidato'
            )
            
            db.session.add(novo_usuario)
            db.session.commit()
            
            flash('Cadastro realizado com sucesso! Faça login.', 'success')
            return redirect(url_for('login'))
            
        except Exception as e:
            db.session.rollback()
            flash('Erro ao criar conta. Tente novamente.', 'error')
    
    return render_template('cadastro.html')

# Rotas Protegidas - Candidatos
@app.route('/dashboard', endpoint='dashboard')
def dashboard():
    if session.get('usuario_email') == 'admin@rhmatch.com':
        return redirect(url_for('admin_dashboard'))
    
    try:
        usuario_id = session['usuario_id']
        candidaturas = Candidatura.query.filter_by(candidato_id=usuario_id).count()
        vagas_ativas = Vaga.query.filter_by(status='ativa').count()
        
        return render_template('dashboard_candidato.html', 
                             candidaturas=candidaturas, 
                             vagas_ativas=vagas_ativas)
    except Exception as e:
        flash('Erro ao carregar dashboard.', 'error')
        return redirect(url_for('homepage'))

@app.route('/minhas_candidaturas', endpoint='minhas_candidaturas')
def minhas_candidaturas():
    if session.get('usuario_email') == 'admin@rhmatch.com':
        return redirect(url_for('admin_dashboard'))
    
    try:
        candidaturas = Candidatura.query.filter_by(
            candidato_id=session['usuario_id']
        ).join(Vaga).all()
        
        return render_template('minhas_candidaturas.html', candidaturas=candidaturas)
    except Exception as e:
        flash('Erro ao carregar candidaturas.', 'error')
        return render_template('minhas_candidaturas.html', candidaturas=[])

@app.route('/candidatar/<int:vaga_id>', endpoint='candidatar')
def candidatar(vaga_id):
    if session.get('usuario_email') == 'admin@rhmatch.com':
        flash('Administradores não podem se candidatar a vagas', 'error')
        return redirect(url_for('admin_dashboard'))
    
    try:
        candidatura_existente = Candidatura.query.filter_by(
            candidato_id=session['usuario_id'],
            vaga_id=vaga_id
        ).first()
        
        if candidatura_existente:
            flash('Você já se candidatou a esta vaga!', 'warning')
            return redirect(url_for('vagas_publicas'))
        
        nova_candidatura = Candidatura(
            candidato_id=session['usuario_id'],
            vaga_id=vaga_id
        )
        
        db.session.add(nova_candidatura)
        db.session.commit()
        
        flash('Candidatura realizada com sucesso!', 'success')
        return redirect(url_for('minhas_candidaturas'))
        
    except Exception as e:
        db.session.rollback()
        flash('Erro ao processar candidatura.', 'error')
        return redirect(url_for('vagas_publicas'))

# Rotas Administrativas
@app.route('/admin', endpoint='admin_dashboard')
def admin_dashboard():
    print(f"🔐 Tentativa de acesso ao admin. Sessão: {dict(session)}")
    
    if session.get('usuario_email') != 'admin@rhmatch.com':
        print("🚫 Acesso negado - não é admin")
        flash('Acesso restrito!', 'error')
        return redirect(url_for('dashboard'))
    
    try:
        total_usuarios = Usuario.query.count()
        total_vagas = Vaga.query.count()
        total_candidaturas = Candidatura.query.count()
        total_candidatos = Usuario.query.filter_by(tipo='candidato').count()
        
        print(f"📊 Dashboard admin acessado com sucesso!")
        return render_template('admin/dashboard.html', 
                             total_usuarios=total_usuarios,
                             total_vagas=total_vagas,
                             total_candidaturas=total_candidaturas,
                             total_candidatos=total_candidatos)
    except Exception as e:
        flash('Erro ao carregar dashboard administrativo.', 'error')
        return render_template('admin/dashboard.html', 
                             total_usuarios=0,
                             total_vagas=0,
                             total_candidaturas=0,
                             total_candidatos=0)

@app.route('/admin/candidaturas', endpoint='candidaturas_recebidas')
def candidaturas_recebidas():
    if session.get('usuario_email') != 'admin@rhmatch.com':
        flash('Acesso restrito!', 'error')
        return redirect(url_for('dashboard'))
    
    try:
        candidaturas = Candidatura.query.join(Usuario).join(Vaga).order_by(Candidatura.data_candidatura.desc()).all()
        return render_template('admin/candidaturas.html', candidaturas=candidaturas)
    except Exception as e:
        flash('Erro ao carregar candidaturas.', 'error')
        return render_template('admin/candidaturas.html', candidaturas=[])

# Rotas de Análise de Currículos
@app.route('/admin/analise_curriculos', endpoint='analise_curriculos')
def analise_curriculos():
    if session.get('usuario_email') != 'admin@rhmatch.com' and session.get('usuario_tipo') != 'gerente':
        flash('Acesso restrito!', 'error')
        return redirect(url_for('dashboard'))
    
    return render_template('admin/analise_curriculos.html', palavras_chave=PALAVRAS_CHAVE)

@app.route('/admin/analisar_curriculo', methods=['POST'], endpoint='analisar_curriculo')
def analisar_curriculo():
    if session.get('usuario_email') != 'admin@rhmatch.com' and session.get('usuario_tipo') != 'gerente':
        return jsonify({'error': 'Acesso restrito'}), 403
    
    try:
        if 'curriculo' not in request.files:
            return jsonify({'error': 'Nenhum arquivo enviado'}), 400
        
        file = request.files['curriculo']
        if file.filename == '':
            return jsonify({'error': 'Nenhum arquivo selecionado'}), 400
        
        if file and allowed_file(file.filename):
            # Criar pasta de uploads se não existir
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            
            # Salvar arquivo temporariamente
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Analisar currículo
            palavras_chave = request.form.getlist('palavras_chave[]') or PALAVRAS_CHAVE
            resultados, texto_completo = extrair_palavras_chave(filepath, palavras_chave)
            pontuacao = calcular_pontuacao(resultados)
            
            # Gerar relatório
            nome_candidato = os.path.splitext(filename)[0]
            relatorio = gerar_relatorio_analise(nome_candidato, resultados, pontuacao, texto_completo)
            
            # Limpar arquivo temporário
            os.remove(filepath)
            
            return jsonify({
                'success': True,
                'relatorio': relatorio,
                'pontuacao': pontuacao,
                'total_palavras': len(resultados),
                'nome_candidato': nome_candidato
            })
        else:
            return jsonify({'error': 'Tipo de arquivo não permitido'}), 400
            
    except Exception as e:
        print(f"Erro na análise: {e}")
        return jsonify({'error': f'Erro na análise: {str(e)}'}), 500

@app.route('/admin/gerentes_analise', endpoint='gerentes_analise')
def gerentes_analise():
    if session.get('usuario_email') != 'admin@rhmatch.com':
        flash('Acesso restrito!', 'error')
        return redirect(url_for('dashboard'))
    
    # Listar usuários que podem ser promovidos a gerentes
    usuarios = Usuario.query.filter(Usuario.tipo != 'admin').all()
    gerentes = Usuario.query.filter_by(tipo='gerente').all()
    
    return render_template('admin/gerentes_analise.html', 
                         usuarios=usuarios, 
                         gerentes=gerentes)

@app.route('/admin/promover_gerente/<int:usuario_id>', endpoint='promover_gerente')
def promover_gerente(usuario_id):
    if session.get('usuario_email') != 'admin@rhmatch.com':
        flash('Acesso restrito!', 'error')
        return redirect(url_for('dashboard'))
    
    try:
        usuario = Usuario.query.get_or_404(usuario_id)
        usuario.tipo = 'gerente'
        db.session.commit()
        flash(f'{usuario.nome} foi promovido a Gerente de Análise!', 'success')
    except Exception as e:
        flash('Erro ao promover usuário', 'error')
    
    return redirect(url_for('gerentes_analise'))

@app.route('/admin/rebaixar_gerente/<int:usuario_id>', endpoint='rebaixar_gerente')
def rebaixar_gerente(usuario_id):
    if session.get('usuario_email') != 'admin@rhmatch.com':
        flash('Acesso restrito!', 'error')
        return redirect(url_for('dashboard'))
    
    try:
        usuario = Usuario.query.get_or_404(usuario_id)
        usuario.tipo = 'candidato'
        db.session.commit()
        flash(f'{usuario.nome} foi rebaixado a Candidato!', 'success')
    except Exception as e:
        flash('Erro ao rebaixar usuário', 'error')
    
    return redirect(url_for('gerentes_analise'))

@app.route('/debug/usuarios')
def debug_usuarios():
    usuarios = Usuario.query.all()
    resultado = "<h1>Usuários no Banco</h1>"
    for usuario in usuarios:
        resultado += f"""
        <div style="border: 1px solid #ccc; padding: 10px; margin: 10px;">
            <strong>ID:</strong> {usuario.id}<br>
            <strong>Nome:</strong> {usuario.nome}<br>
            <strong>Email:</strong> {usuario.email}<br>
            <strong>Tipo:</strong> {usuario.tipo}<br>
            <strong>Data:</strong> {usuario.data_criacao}<br>
            <strong>Senha Hash:</strong> {usuario.senha[:50]}...
        </div>
        """
    return resultado

@app.route('/debug/sessao')
def debug_sessao():
    return f"""
    <h1>Dados da Sessão</h1>
    <pre>{dict(session)}</pre>
    <a href="/">Voltar</a>
    """

@app.route('/logout', endpoint='logout')
def logout():
    session.clear()
    flash('Logout realizado com sucesso!', 'success')
    return redirect(url_for('homepage'))

# Error Handlers
@app.errorhandler(404)
def pagina_nao_encontrada(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def erro_servidor(e):
    return render_template('500.html'), 500

# Adicione isso após as outras configurações
from werkzeug.middleware.proxy_fix import ProxyFix
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Função principal
if __name__ == '__main__':
    # Criar estrutura de pastas
    os.makedirs('templates/admin', exist_ok=True)
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/js', exist_ok=True)
    os.makedirs('uploads', exist_ok=True)
    
    # Inicializar banco
    init_db()
    
    # Obter IP local
    import socket
    def get_local_ip():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"
    
    local_ip = get_local_ip()
    
    print("=" * 60)
    print("🚀 RHMatch - Sistema de Recrutamento")
    print("=" * 60)
    print(f"📍 Local:      http://127.0.0.1:5000")
    print(f"🌐 Rede:       http://{local_ip}:5000")
    print("👤 Admin:      admin@rhmatch.com")
    print("🔑 Senha:      admin123")
    print("🔧 Debug:      http://127.0.0.1:5000/debug/usuarios")
    print("=" * 60)
    print("💡 Dica: Para acesso externo, use o IP da sua rede")
    print("=" * 60)
    
    # Executar aplicação permitindo conexões externas
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)