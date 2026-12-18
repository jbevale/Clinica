"""
Sistema da Clínica de Estética - Servidor
=========================================

Roda em UM computador da recepção. Os 3 computadores (incluindo este)
acessam o sistema pelo navegador, em http://IP-DESTE-PC:8000

Usa apenas a biblioteca padrão do Python (não precisa instalar nada):
  - http.server  -> servidor web
  - sqlite3      -> banco de dados (arquivo clinica.db)
  - json         -> troca de dados com a tela (navegador)

Como rodar:  python servidor.py

Organização deste arquivo:
  1. Configuração
  2. Banco de dados (criação das tabelas e atualização de bancos antigos)
  3. Utilitários (validações, histórico/auditoria)
  4. Login, senhas e usuários
  5. Cadastros: médicos, procedimentos, pacientes
  6. Consultas e lembretes de 24h
  7. Estoque
  8. Relatórios
  9. Backup automático
 10. Pagamentos e financeiro
 11. Rotas e servidor web
"""

import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import unquote_plus

# ===========================================================================
# 1. Configuração
# ===========================================================================
PORTA = 8000
PASTA = os.path.dirname(os.path.abspath(__file__))
BANCO = os.path.join(PASTA, "clinica.db")
PASTA_STATIC = os.path.join(PASTA, "static")
FORMATO_DATA = "%Y-%m-%dT%H:%M"  # ex.: 2026-11-25T14:30

BACKUPS_GUARDADOS = 30                 # quantas cópias do banco manter

# Formas de pagamento aceitas pela clínica (pode acrescentar ou tirar daqui)
FORMAS_PAGAMENTO = ["Dinheiro", "Pix", "Cartão de débito", "Cartão de crédito", "Transferência bancária"]
MAX_PARCELAS = 12                      # parcelamento máximo no cartão de crédito
DURACAO_SESSAO = timedelta(hours=12)   # depois disso, precisa entrar de novo
MAX_TENTATIVAS = 5                     # senhas erradas seguidas antes de bloquear
BLOQUEIO = timedelta(minutes=5)

# Uma trava garante que dois recepcionistas não gravem ao mesmo tempo
# (ex.: dois agendamentos no mesmo horário para o mesmo médico).
trava_escrita = threading.Lock()


# ===========================================================================
# 2. Banco de dados
# ===========================================================================

@contextmanager
def conectar():
    """Abre o banco, confirma (commit) se tudo deu certo, desfaz (rollback)
    se deu erro, e sempre fecha a conexão no final."""
    con = sqlite3.connect(BANCO, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def adicionar_coluna(con, tabela, coluna, tipo):
    """Usado para atualizar bancos criados por versões antigas do sistema."""
    colunas = [c["name"] for c in con.execute(f"PRAGMA table_info({tabela})")]
    if coluna not in colunas:
        con.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}")


def criar_tabelas():
    with conectar() as con:
        con.execute("PRAGMA journal_mode = WAL")  # melhor com vários acessos
        con.executescript("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            nome        TEXT NOT NULL,
            login       TEXT NOT NULL UNIQUE,
            senha_hash  TEXT NOT NULL,   -- nunca guardamos a senha em si
            sal         TEXT NOT NULL,
            admin       INTEGER NOT NULL DEFAULT 0,
            ativo       INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS sessoes (
            token       TEXT PRIMARY KEY,
            usuario_id  INTEGER NOT NULL REFERENCES usuarios(id),
            expira      TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS medicos (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            nome          TEXT NOT NULL,
            especialidade TEXT
        );

        CREATE TABLE IF NOT EXISTS procedimentos (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            nome         TEXT NOT NULL,
            duracao_min  INTEGER NOT NULL DEFAULT 60
        );

        CREATE TABLE IF NOT EXISTS pacientes (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            nome      TEXT NOT NULL,
            cpf       TEXT,             -- só os 11 dígitos, ex.: 12345678909
            telefone  TEXT,
            endereco  TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS consultas (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            paciente_id      INTEGER NOT NULL REFERENCES pacientes(id),
            medico_id        INTEGER NOT NULL REFERENCES medicos(id),
            procedimento_id  INTEGER NOT NULL REFERENCES procedimentos(id),
            data_hora        TEXT NOT NULL,          -- AAAA-MM-DDTHH:MM
            status           TEXT NOT NULL DEFAULT 'agendada',
                             -- agendada | realizada | cancelada
            contatado        INTEGER NOT NULL DEFAULT 0,  -- 1 = lembrete feito
            observacao       TEXT
        );

        CREATE TABLE IF NOT EXISTS produtos (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            nome            TEXT NOT NULL,
            unidade         TEXT NOT NULL DEFAULT 'un',
            quantidade      REAL NOT NULL DEFAULT 0,
            estoque_minimo  REAL NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS movimentacoes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            produto_id  INTEGER NOT NULL REFERENCES produtos(id),
            tipo        TEXT NOT NULL,      -- entrada | saida
            quantidade  REAL NOT NULL,
            data_hora   TEXT NOT NULL,
            observacao  TEXT
        );

        -- Quais produtos (e quanto) cada procedimento gasta.
        -- Ex.: Botox gasta 1 frasco de toxina + 2 seringas.
        CREATE TABLE IF NOT EXISTS procedimento_produtos (
            procedimento_id  INTEGER NOT NULL REFERENCES procedimentos(id),
            produto_id       INTEGER NOT NULL REFERENCES produtos(id),
            quantidade       REAL NOT NULL,
            PRIMARY KEY (procedimento_id, produto_id)
        );

        -- Pagamentos recebidos. Uma consulta pode ter mais de um pagamento
        -- (ex.: metade no Pix e metade no cartão, ou um sinal antes do dia).
        -- Valores em CENTAVOS (número inteiro) para não ter erro de arredondamento.
        CREATE TABLE IF NOT EXISTS pagamentos (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            consulta_id     INTEGER NOT NULL REFERENCES consultas(id),
            valor_centavos  INTEGER NOT NULL,
            forma           TEXT NOT NULL,
            parcelas        INTEGER NOT NULL DEFAULT 1,
            data_hora       TEXT NOT NULL,
            usuario_id      INTEGER REFERENCES usuarios(id),
            observacao      TEXT,
            estornado       INTEGER NOT NULL DEFAULT 0,   -- 1 = devolvido/cancelado
            estornado_em    TEXT,
            estornado_por   INTEGER REFERENCES usuarios(id)
        );

        -- Histórico (auditoria): quem fez o quê e quando.
        CREATE TABLE IF NOT EXISTS auditoria (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            data_hora     TEXT NOT NULL,
            usuario_id    INTEGER,
            usuario_nome  TEXT,
            acao          TEXT NOT NULL,
            detalhe       TEXT
        );
        """)

        # Atualiza bancos criados por versões anteriores (não perde dados)
        adicionar_coluna(con, "pacientes", "cpf", "TEXT")
        adicionar_coluna(con, "consultas", "criado_por", "INTEGER")
        adicionar_coluna(con, "movimentacoes", "usuario_id", "INTEGER")
        adicionar_coluna(con, "procedimentos", "valor_centavos", "INTEGER NOT NULL DEFAULT 0")
        adicionar_coluna(con, "consultas", "valor_centavos", "INTEGER NOT NULL DEFAULT 0")
        con.execute("CREATE INDEX IF NOT EXISTS idx_pagamentos_consulta ON pagamentos(consulta_id)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_pagamentos_data ON pagamentos(data_hora)")

        con.execute("""CREATE UNIQUE INDEX IF NOT EXISTS idx_pacientes_cpf
                       ON pacientes(cpf) WHERE cpf IS NOT NULL""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_consultas_data ON consultas(data_hora)")


# ===========================================================================
# 3. Utilitários
# ===========================================================================

def linhas(cursor):
    return [dict(l) for l in cursor.fetchall()]


def agora_txt():
    return datetime.now().strftime(FORMATO_DATA)


class ErroValidacao(Exception):
    """Erro com mensagem para mostrar ao recepcionista."""


def exigir(dados, *campos):
    for c in campos:
        v = dados.get(c)
        if v is None or (isinstance(v, str) and not v.strip()):
            raise ErroValidacao(f"O campo '{c}' é obrigatório.")


def texto(dados, campo):
    return str(dados.get(campo) or "").strip()


def numero(dados, campo, padrao=0.0):
    try:
        v = dados.get(campo)
        return float(v) if v not in (None, "") else padrao
    except (TypeError, ValueError):
        raise ErroValidacao(f"O campo '{campo}' precisa ser um número.")


def ler_centavos(dados, campo, padrao=None):
    """Lê um valor em reais ("150", "150.5", "150,50") e devolve em centavos (15050)."""
    v = dados.get(campo)
    if v in (None, ""):
        return padrao
    try:
        centavos = round(float(str(v).replace("R$", "").strip().replace(",", ".")) * 100)
    except ValueError:
        raise ErroValidacao(f"O valor '{v}' não é um número válido.")
    if centavos < 0:
        raise ErroValidacao("O valor não pode ser negativo.")
    return centavos


def reais(centavos):
    """15050 -> 'R$ 150,50' (para mensagens e histórico)."""
    txt = f"{(centavos or 0) / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + txt


def ler_data(txt):
    try:
        return datetime.strptime(txt, FORMATO_DATA)
    except (TypeError, ValueError):
        raise ErroValidacao("Data/hora inválida.")


def buscar(con, tabela, id_):
    """Busca um registro pelo id ou dá erro amigável se não existir."""
    r = con.execute(f"SELECT * FROM {tabela} WHERE id = ?", (id_,)).fetchone()
    if not r:
        raise ErroValidacao("Registro não encontrado (talvez já tenha sido excluído).")
    return r


def registrar(con, u, acao, detalhe=""):
    """Grava no histórico quem fez a ação. Chamado por todas as alterações."""
    con.execute("""INSERT INTO auditoria (data_hora, usuario_id, usuario_nome, acao, detalhe)
                   VALUES (?, ?, ?, ?, ?)""",
                (agora_txt(), u["id"] if u else None, u["nome"] if u else "-", acao, detalhe))


def validar_cpf(txt):
    """Confere o CPF pelos dois dígitos verificadores (regra da Receita Federal).
    Aceita com ou sem pontuação e devolve só os 11 dígitos."""
    cpf = re.sub(r"\D", "", txt or "")
    if len(cpf) != 11 or cpf == cpf[0] * 11:   # 111.111.111-11 etc. são inválidos
        raise ErroValidacao("CPF inválido. Confira os números digitados.")
    for tamanho in (9, 10):                     # 1º e 2º dígito verificador
        soma = sum(int(cpf[i]) * (tamanho + 1 - i) for i in range(tamanho))
        if (soma * 10 % 11) % 10 != int(cpf[tamanho]):
            raise ErroValidacao("CPF inválido. Confira os números digitados.")
    return cpf


def cpf_fmt(cpf):
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}" if cpf and len(cpf) == 11 else (cpf or "")


# ===========================================================================
# 4. Login, senhas e usuários
# ===========================================================================
# A senha nunca é gravada. Gravamos um "hash" (PBKDF2-SHA256 com 200 mil
# repetições e um "sal" aleatório por usuário). No login, calculamos o hash da
# senha digitada e comparamos. Quem roubar o arquivo do banco não descobre as senhas.

tentativas = {}  # login -> (erros, bloqueado_ate)


def hash_senha(senha, sal):
    return hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"),
                               bytes.fromhex(sal), 200_000).hex()


def senha_confere(usuario_row, senha):
    return hmac.compare_digest(usuario_row["senha_hash"], hash_senha(senha, usuario_row["sal"]))


def checar_senha_nova(senha):
    if len(senha or "") < 6:
        raise ErroValidacao("A senha precisa ter pelo menos 6 caracteres.")


def gravar_usuario(con, nome, login, senha, admin=False):
    checar_senha_nova(senha)
    if con.execute("SELECT 1 FROM usuarios WHERE login = ?", (login,)).fetchone():
        raise ErroValidacao("Já existe um usuário com esse login.")
    sal = secrets.token_hex(16)
    cur = con.execute("""INSERT INTO usuarios (nome, login, senha_hash, sal, admin)
                         VALUES (?, ?, ?, ?, ?)""",
                      (nome, login, hash_senha(senha, sal), sal, int(admin)))
    return cur.lastrowid


def trocar_senha_no_banco(con, usuario_id, senha):
    checar_senha_nova(senha)
    sal = secrets.token_hex(16)
    con.execute("UPDATE usuarios SET senha_hash = ?, sal = ? WHERE id = ?",
                (hash_senha(senha, sal), sal, usuario_id))


def fazer_login(con, u, d):
    exigir(d, "login", "senha")
    login = d["login"].strip().lower()
    agora = datetime.now()

    erros, bloqueado_ate = tentativas.get(login, (0, None))
    if bloqueado_ate and agora < bloqueado_ate:
        raise ErroValidacao("Muitas tentativas erradas. Aguarde alguns minutos e tente de novo.")

    row = con.execute("SELECT * FROM usuarios WHERE login = ? AND ativo = 1", (login,)).fetchone()
    if not row or not senha_confere(row, d["senha"]):
        erros += 1
        tentativas[login] = (erros, agora + BLOQUEIO if erros >= MAX_TENTATIVAS else None)
        raise ErroValidacao("Usuário ou senha incorretos.")  # não diz qual dos dois errou

    tentativas.pop(login, None)
    token = secrets.token_urlsafe(32)
    con.execute("DELETE FROM sessoes WHERE expira < ?", (agora.isoformat(),))
    con.execute("INSERT INTO sessoes (token, usuario_id, expira) VALUES (?, ?, ?)",
                (token, row["id"], (agora + DURACAO_SESSAO).isoformat()))
    registrar(con, dict(row), "Entrou no sistema")
    return {"_token": token, "nome": row["nome"]}


def sair(con, u, d):
    con.execute("DELETE FROM sessoes WHERE token = ?", (d.get("_token_atual"),))
    return {"ok": True}


def usuario_da_sessao(con, token):
    if not token:
        return None
    r = con.execute("""SELECT u.id, u.nome, u.login, u.admin FROM sessoes s
                         JOIN usuarios u ON u.id = s.usuario_id
                        WHERE s.token = ? AND s.expira > ? AND u.ativo = 1""",
                    (token, datetime.now().isoformat())).fetchone()
    return dict(r) if r else None


def quem_sou(con, u, _):
    return u


def trocar_minha_senha(con, u, d):
    """O próprio usuário troca a senha, informando a senha atual."""
    exigir(d, "senha_atual", "senha_nova")
    row = buscar(con, "usuarios", u["id"])
    if not senha_confere(row, d["senha_atual"]):
        raise ErroValidacao("A senha atual está incorreta.")
    trocar_senha_no_banco(con, u["id"], d["senha_nova"])
    # encerra as sessões em outros computadores, mantém a atual
    con.execute("DELETE FROM sessoes WHERE usuario_id = ? AND token != ?",
                (u["id"], d.get("_token_atual")))
    registrar(con, u, "Trocou a própria senha")
    return {"ok": True}


def listar_usuarios(con, u, _):
    return linhas(con.execute("SELECT id, nome, login, admin, ativo FROM usuarios ORDER BY nome"))


def criar_usuario(con, u, d):
    exigir(d, "nome", "login", "senha")
    login = d["login"].strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", login):
        raise ErroValidacao("Login deve ter 3 a 30 letras minúsculas, números, ponto, hífen ou _.")
    admin = d.get("admin") in (True, 1, "1", "on")
    novo = gravar_usuario(con, texto(d, "nome"), login, d["senha"], admin=admin)
    registrar(con, u, "Criou usuário", f"{login} ({'administrador' if admin else 'recepcionista'})")
    return {"id": novo}


def ativar_usuario(con, u, usuario_id, d):
    alvo = buscar(con, "usuarios", usuario_id)
    ativo = 1 if d.get("ativo") else 0
    if not ativo:
        if alvo["id"] == u["id"]:
            raise ErroValidacao("Você não pode desativar o seu próprio usuário.")
        resta = con.execute("""SELECT COUNT(*) FROM usuarios
                               WHERE admin = 1 AND ativo = 1 AND id != ?""", (usuario_id,)).fetchone()[0]
        if alvo["admin"] and resta == 0:
            raise ErroValidacao("Não é possível desativar o último administrador.")
        con.execute("DELETE FROM sessoes WHERE usuario_id = ?", (usuario_id,))  # derruba na hora
    con.execute("UPDATE usuarios SET ativo = ? WHERE id = ?", (ativo, usuario_id))
    registrar(con, u, "Ativou usuário" if ativo else "Desativou usuário", alvo["login"])
    return {"ok": True}


def redefinir_senha(con, u, usuario_id, d):
    """O administrador define uma senha nova para quem esqueceu a sua."""
    exigir(d, "senha")
    alvo = buscar(con, "usuarios", usuario_id)
    trocar_senha_no_banco(con, usuario_id, d["senha"])
    con.execute("DELETE FROM sessoes WHERE usuario_id = ?", (usuario_id,))
    registrar(con, u, "Redefiniu a senha de", alvo["login"])
    return {"ok": True}


def listar_auditoria(con, u, q):
    sql, args = "SELECT * FROM auditoria WHERE 1=1", []
    if q.get("busca"):
        sql += " AND (acao LIKE ? OR detalhe LIKE ? OR usuario_nome LIKE ?)"
        args += [f"%{q['busca']}%"] * 3
    if q.get("data"):
        sql += " AND substr(data_hora, 1, 10) = ?"
        args.append(q["data"])
    sql += " ORDER BY id DESC LIMIT 300"
    return linhas(con.execute(sql, args))


def criar_admin_inicial():
    """Na primeira execução não existe ninguém para entrar no sistema.
    Então o servidor pede, no terminal, os dados do primeiro administrador."""
    with conectar() as con:
        if con.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]:
            return
        print("\nPrimeira execução: vamos criar o usuário ADMINISTRADOR.")
        nome = input("Nome completo: ").strip() or "Administrador"
        login = input("Login (ex.: admin): ").strip().lower() or "admin"
        while True:
            senha = getpass.getpass("Senha (mín. 6 caracteres, não aparece ao digitar): ")
            if senha != getpass.getpass("Repita a senha: "):
                print("As senhas não conferem. Tente de novo.")
                continue
            try:
                gravar_usuario(con, nome, login, senha, admin=True)
                break
            except ErroValidacao as e:
                print(e)
        print(f"Administrador '{login}' criado.\n")


# ===========================================================================
# 5. Cadastros: médicos, procedimentos, pacientes
# ===========================================================================

# --- Médicos ---------------------------------------------------------------
def listar_medicos(con, u, _):
    return linhas(con.execute("""
        SELECT m.*, (SELECT COUNT(*) FROM consultas c WHERE c.medico_id = m.id) AS total_consultas
          FROM medicos m ORDER BY m.nome"""))


def criar_medico(con, u, d):
    exigir(d, "nome")
    cur = con.execute("INSERT INTO medicos (nome, especialidade) VALUES (?, ?)",
                      (texto(d, "nome"), texto(d, "especialidade")))
    registrar(con, u, "Cadastrou médico", texto(d, "nome"))
    return {"id": cur.lastrowid}


def editar_medico(con, u, medico_id, d):
    exigir(d, "nome")
    buscar(con, "medicos", medico_id)
    con.execute("UPDATE medicos SET nome = ?, especialidade = ? WHERE id = ?",
                (texto(d, "nome"), texto(d, "especialidade"), medico_id))
    registrar(con, u, "Editou médico", texto(d, "nome"))
    return {"ok": True}


def excluir_medico(con, u, medico_id, _):
    m = buscar(con, "medicos", medico_id)
    if con.execute("SELECT 1 FROM consultas WHERE medico_id = ?", (medico_id,)).fetchone():
        raise ErroValidacao("Este médico tem consultas registradas e não pode ser excluído.")
    con.execute("DELETE FROM medicos WHERE id = ?", (medico_id,))
    registrar(con, u, "Excluiu médico", m["nome"])
    return {"ok": True}


# --- Procedimentos ---------------------------------------------------------
def listar_procedimentos(con, u, _):
    procs = linhas(con.execute("SELECT *, valor_centavos / 100.0 AS valor FROM procedimentos ORDER BY nome"))
    for p in procs:  # junta a lista de produtos que cada um gasta
        p["produtos"] = linhas(con.execute("""
            SELECT pp.produto_id, pp.quantidade, pr.nome, pr.unidade
              FROM procedimento_produtos pp JOIN produtos pr ON pr.id = pp.produto_id
             WHERE pp.procedimento_id = ? ORDER BY pr.nome""", (p["id"],)))
    return procs


def gravar_produtos_do_procedimento(con, proc_id, lista):
    """Substitui a lista de produtos gastos pelo procedimento."""
    con.execute("DELETE FROM procedimento_produtos WHERE procedimento_id = ?", (proc_id,))
    for item in lista or []:
        if not item.get("produto_id"):
            continue
        qtd = numero(item, "quantidade")
        if qtd <= 0:
            raise ErroValidacao("A quantidade de cada produto usado deve ser maior que zero.")
        buscar(con, "produtos", item["produto_id"])
        con.execute("""INSERT OR REPLACE INTO procedimento_produtos
                       (procedimento_id, produto_id, quantidade) VALUES (?, ?, ?)""",
                    (proc_id, int(item["produto_id"]), qtd))


def dados_procedimento(d):
    exigir(d, "nome")
    duracao = int(numero(d, "duracao_min", 60))
    if duracao <= 0:
        raise ErroValidacao("A duração deve ser maior que zero.")
    return texto(d, "nome"), duracao, ler_centavos(d, "valor", 0)


def criar_procedimento(con, u, d):
    nome, duracao, valor = dados_procedimento(d)
    cur = con.execute("INSERT INTO procedimentos (nome, duracao_min, valor_centavos) VALUES (?, ?, ?)",
                      (nome, duracao, valor))
    gravar_produtos_do_procedimento(con, cur.lastrowid, d.get("produtos"))
    registrar(con, u, "Cadastrou procedimento", f"{nome} ({reais(valor)})")
    return {"id": cur.lastrowid}


def editar_procedimento(con, u, proc_id, d):
    antes = buscar(con, "procedimentos", proc_id)
    nome, duracao, valor = dados_procedimento(d)
    con.execute("UPDATE procedimentos SET nome = ?, duracao_min = ?, valor_centavos = ? WHERE id = ?",
                (nome, duracao, valor, proc_id))
    gravar_produtos_do_procedimento(con, proc_id, d.get("produtos"))
    detalhe = nome
    if antes["valor_centavos"] != valor:
        detalhe += f" (preço: {reais(antes['valor_centavos'])} → {reais(valor)})"
    registrar(con, u, "Editou procedimento", detalhe)
    return {"ok": True}


def excluir_procedimento(con, u, proc_id, _):
    p = buscar(con, "procedimentos", proc_id)
    if con.execute("SELECT 1 FROM consultas WHERE procedimento_id = ?", (proc_id,)).fetchone():
        raise ErroValidacao("Este procedimento tem consultas registradas e não pode ser excluído.")
    con.execute("DELETE FROM procedimento_produtos WHERE procedimento_id = ?", (proc_id,))
    con.execute("DELETE FROM procedimentos WHERE id = ?", (proc_id,))
    registrar(con, u, "Excluiu procedimento", p["nome"])
    return {"ok": True}


# --- Pacientes -------------------------------------------------------------
def listar_pacientes(con, u, _):
    return linhas(con.execute("""
        SELECT p.*, (SELECT COUNT(*) FROM consultas c WHERE c.paciente_id = p.id) AS total_consultas,
               (SELECT MAX(data_hora) FROM consultas c
                 WHERE c.paciente_id = p.id AND c.status = 'realizada') AS ultima_visita
          FROM pacientes p ORDER BY p.nome"""))


def dados_paciente(con, d, ignorar_id=None):
    exigir(d, "nome", "cpf", "endereco")
    cpf = validar_cpf(d["cpf"])
    existente = con.execute("SELECT nome FROM pacientes WHERE cpf = ? AND id != ?",
                            (cpf, ignorar_id or -1)).fetchone()
    if existente:
        raise ErroValidacao(f"Já existe um paciente com este CPF ({existente['nome']}).")
    return texto(d, "nome"), cpf, texto(d, "telefone"), texto(d, "endereco")


def criar_paciente(con, u, d):
    nome, cpf, tel, end = dados_paciente(con, d)
    cur = con.execute("INSERT INTO pacientes (nome, cpf, telefone, endereco) VALUES (?, ?, ?, ?)",
                      (nome, cpf, tel, end))
    registrar(con, u, "Cadastrou paciente", f"{nome} (CPF {cpf_fmt(cpf)})")
    return {"id": cur.lastrowid}


def editar_paciente(con, u, paciente_id, d):
    buscar(con, "pacientes", paciente_id)
    nome, cpf, tel, end = dados_paciente(con, d, ignorar_id=paciente_id)
    con.execute("UPDATE pacientes SET nome = ?, cpf = ?, telefone = ?, endereco = ? WHERE id = ?",
                (nome, cpf, tel, end, paciente_id))
    registrar(con, u, "Editou paciente", f"{nome} (CPF {cpf_fmt(cpf)})")
    return {"ok": True}


def excluir_paciente(con, u, paciente_id, _):
    p = buscar(con, "pacientes", paciente_id)
    if con.execute("SELECT 1 FROM consultas WHERE paciente_id = ?", (paciente_id,)).fetchone():
        raise ErroValidacao("Este paciente tem consultas registradas e não pode ser excluído.")
    con.execute("DELETE FROM pacientes WHERE id = ?", (paciente_id,))
    registrar(con, u, "Excluiu paciente", p["nome"])
    return {"ok": True}


# ===========================================================================
# 6. Consultas e lembretes de 24h
# ===========================================================================
SQL_CONSULTAS = """
    SELECT c.*, p.nome AS paciente, p.cpf, p.telefone, p.endereco,
           m.nome AS medico, pr.nome AS procedimento, pr.duracao_min,
           us.nome AS criado_por_nome,
           COALESCE((SELECT SUM(pg.valor_centavos) FROM pagamentos pg
                      WHERE pg.consulta_id = c.id AND pg.estornado = 0), 0) AS pago_centavos
      FROM consultas c
      JOIN pacientes p      ON p.id  = c.paciente_id
      JOIN medicos m        ON m.id  = c.medico_id
      JOIN procedimentos pr ON pr.id = c.procedimento_id
      LEFT JOIN usuarios us ON us.id = c.criado_por
"""


def listar_consultas(con, u, q):
    sql, args = SQL_CONSULTAS + " WHERE 1=1", []
    if q.get("data"):                      # um dia: AAAA-MM-DD
        sql += " AND substr(c.data_hora, 1, 10) = ?"
        args.append(q["data"])
    if q.get("medico_id"):
        sql += " AND c.medico_id = ?"
        args.append(int(q["medico_id"]))
    if q.get("paciente_id"):
        sql += " AND c.paciente_id = ?"
        args.append(int(q["paciente_id"]))
    if q.get("status"):
        sql += " AND c.status = ?"
        args.append(q["status"])
    if q.get("a_partir"):                  # só daqui para frente
        sql += " AND c.data_hora >= ?"
        args.append(q["a_partir"])
    if q.get("de"):                        # período (usado pela agenda semanal)
        sql += " AND c.data_hora >= ?"
        args.append(q["de"])
    if q.get("ate"):
        sql += " AND c.data_hora < ?"
        args.append(q["ate"])
    sql += " ORDER BY c.data_hora"
    return [completar_financeiro(c) for c in linhas(con.execute(sql, args))]


def completar_financeiro(c):
    """Acrescenta valor, pago, saldo (em reais) e a situação do pagamento:
    sem_valor | pendente | parcial | pago"""
    saldo = c["valor_centavos"] - c["pago_centavos"]
    c["valor"] = c["valor_centavos"] / 100
    c["pago"] = c["pago_centavos"] / 100
    c["saldo"] = max(saldo, 0) / 100
    if c["valor_centavos"] == 0 and c["pago_centavos"] == 0:
        c["situacao_pagamento"] = "sem_valor"
    elif saldo <= 0:
        c["situacao_pagamento"] = "pago"
    elif c["pago_centavos"] > 0:
        c["situacao_pagamento"] = "parcial"
    else:
        c["situacao_pagamento"] = "pendente"
    return c


def ver_consulta(con, u, consulta_id, _):
    """Uma consulta com a lista de pagamentos dela (usado na janela de detalhes)."""
    c = con.execute(SQL_CONSULTAS + " WHERE c.id = ?", (consulta_id,)).fetchone()
    if not c:
        raise ErroValidacao("Consulta não encontrada.")
    c = completar_financeiro(dict(c))
    c["pagamentos"] = linhas(con.execute("""
        SELECT pg.*, pg.valor_centavos / 100.0 AS valor, us.nome AS recebido_por
          FROM pagamentos pg LEFT JOIN usuarios us ON us.id = pg.usuario_id
         WHERE pg.consulta_id = ? ORDER BY pg.id""", (consulta_id,)))
    return c


def verificar_conflito(con, medico_id, inicio, duracao, ignorar_id=None):
    """Impede dois atendimentos do mesmo médico em horários que se sobrepõem."""
    fim = inicio + timedelta(minutes=duracao)
    outras = con.execute("""
        SELECT c.id, c.data_hora, pr.duracao_min, p.nome AS paciente
          FROM consultas c
          JOIN procedimentos pr ON pr.id = c.procedimento_id
          JOIN pacientes p      ON p.id  = c.paciente_id
         WHERE c.medico_id = ? AND c.status != 'cancelada' AND c.id != ?
    """, (medico_id, ignorar_id or -1)).fetchall()
    for o in outras:
        o_ini = datetime.strptime(o["data_hora"], FORMATO_DATA)
        o_fim = o_ini + timedelta(minutes=o["duracao_min"])
        if inicio < o_fim and o_ini < fim:
            raise ErroValidacao(
                f"Este médico já tem atendimento em {o_ini:%d/%m/%Y às %H:%M} "
                f"({o['paciente']}). Escolha outro horário.")


def dados_consulta(con, d, ignorar_id=None):
    exigir(d, "paciente_id", "medico_id", "procedimento_id", "data_hora")
    inicio = ler_data(d["data_hora"])
    if inicio < datetime.now():
        raise ErroValidacao("Não é possível agendar no passado.")
    buscar(con, "pacientes", d["paciente_id"])
    buscar(con, "medicos", d["medico_id"])
    proc = buscar(con, "procedimentos", d["procedimento_id"])
    verificar_conflito(con, int(d["medico_id"]), inicio, proc["duracao_min"], ignorar_id)
    # valor da consulta: o informado (ex.: com desconto) ou o preço do procedimento
    valor = ler_centavos(d, "valor", proc["valor_centavos"])
    return inicio, valor


def descrever_consulta(con, consulta_id):
    c = con.execute(SQL_CONSULTAS + " WHERE c.id = ?", (consulta_id,)).fetchone()
    return f"{c['paciente']} · {c['procedimento']} com {c['medico']} em " \
           f"{datetime.strptime(c['data_hora'], FORMATO_DATA):%d/%m/%Y %H:%M}"


def criar_consulta(con, u, d):
    inicio, valor = dados_consulta(con, d)
    cur = con.execute("""
        INSERT INTO consultas (paciente_id, medico_id, procedimento_id,
                               data_hora, observacao, criado_por, valor_centavos)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (d["paciente_id"], d["medico_id"], d["procedimento_id"],
         inicio.strftime(FORMATO_DATA), texto(d, "observacao"), u["id"], valor))
    registrar(con, u, "Agendou consulta", f"{descrever_consulta(con, cur.lastrowid)} · {reais(valor)}")
    return {"id": cur.lastrowid}


def editar_consulta(con, u, consulta_id, d):
    atual = buscar(con, "consultas", consulta_id)
    if atual["status"] != "agendada":
        raise ErroValidacao("Só é possível editar consultas que ainda estão agendadas.")
    inicio, valor = dados_consulta(con, d, ignorar_id=consulta_id)
    pago = total_pago(con, consulta_id)
    if valor < pago:
        raise ErroValidacao(f"O valor não pode ficar menor que o já pago ({reais(pago)}).")
    novo_horario = inicio.strftime(FORMATO_DATA)
    # se mudou o horário, o lembrete de 24h precisa ser feito de novo
    contatado = atual["contatado"] if novo_horario == atual["data_hora"] else 0
    con.execute("""UPDATE consultas SET paciente_id = ?, medico_id = ?, procedimento_id = ?,
                   data_hora = ?, observacao = ?, contatado = ?, valor_centavos = ? WHERE id = ?""",
                (d["paciente_id"], d["medico_id"], d["procedimento_id"], novo_horario,
                 texto(d, "observacao"), contatado, valor, consulta_id))
    detalhe = descrever_consulta(con, consulta_id)
    if valor != atual["valor_centavos"]:
        detalhe += f" · valor: {reais(atual['valor_centavos'])} → {reais(valor)}"
    registrar(con, u, "Editou consulta", detalhe)
    return {"ok": True}


def baixar_estoque_da_consulta(con, u, consulta_id, procedimento_id):
    """Quando a consulta é realizada, tira do estoque os produtos que o
    procedimento usa. Se faltar algum, nada é baixado e aparece o aviso."""
    itens = con.execute("""
        SELECT pp.produto_id, pp.quantidade AS usar, pr.nome, pr.unidade, pr.quantidade AS tem
          FROM procedimento_produtos pp JOIN produtos pr ON pr.id = pp.produto_id
         WHERE pp.procedimento_id = ?""", (procedimento_id,)).fetchall()
    faltando = [f"{i['nome']} (precisa {i['usar']:g} {i['unidade']}, tem {i['tem']:g})"
                for i in itens if i["tem"] < i["usar"]]
    if faltando:
        raise ErroValidacao("Estoque insuficiente para este procedimento: " + "; ".join(faltando)
                            + ". Registre a entrada dos produtos antes de concluir.")
    baixados = []
    for i in itens:
        con.execute("UPDATE produtos SET quantidade = quantidade - ? WHERE id = ?",
                    (i["usar"], i["produto_id"]))
        con.execute("""INSERT INTO movimentacoes (produto_id, tipo, quantidade, data_hora,
                                                  observacao, usuario_id)
                       VALUES (?, 'saida', ?, ?, ?, ?)""",
                    (i["produto_id"], i["usar"], agora_txt(),
                     f"Baixa automática - consulta #{consulta_id}", u["id"]))
        baixados.append(f"{i['usar']:g} {i['unidade']} de {i['nome']}")
    return baixados


def mudar_status(con, u, consulta_id, d):
    status = d.get("status")
    if status not in ("realizada", "cancelada"):
        raise ErroValidacao("Status inválido.")
    c = buscar(con, "consultas", consulta_id)
    if c["status"] != "agendada":
        raise ErroValidacao(f"Esta consulta já está {c['status']}.")
    if status == "cancelada" and total_pago(con, consulta_id) > 0:
        raise ErroValidacao("Esta consulta tem pagamento registrado. Peça ao administrador para "
                            "estornar o pagamento antes de cancelar.")
    baixados = []
    if status == "realizada":
        baixados = baixar_estoque_da_consulta(con, u, consulta_id, c["procedimento_id"])
    con.execute("UPDATE consultas SET status = ? WHERE id = ?", (status, consulta_id))
    detalhe = descrever_consulta(con, consulta_id)
    if baixados:
        detalhe += " · baixa no estoque: " + ", ".join(baixados)
    registrar(con, u, "Marcou consulta como " + status, detalhe)

    # Ao concluir, a tela pode mandar o pagamento junto. Se o pagamento tiver
    # algum erro, NADA é gravado (nem a conclusão, nem a baixa no estoque).
    pagamento = None
    if status == "realizada" and d.get("pagamento"):
        pagamento = inserir_pagamento(con, u, consulta_id, d["pagamento"])
    return {"ok": True, "baixados": baixados, "pagamento": pagamento}


def marcar_contatado(con, u, consulta_id, _):
    buscar(con, "consultas", consulta_id)
    con.execute("UPDATE consultas SET contatado = 1 WHERE id = ?", (consulta_id,))
    registrar(con, u, "Fez lembrete 24h", descrever_consulta(con, consulta_id))
    return {"ok": True}


def listar_alertas(con, u, _):
    """Consultas que acontecem nas próximas 24 horas e cujo paciente
    ainda não foi contatado. A tela consulta isto a cada minuto."""
    agora = datetime.now()
    limite = agora + timedelta(hours=24)
    return linhas(con.execute(SQL_CONSULTAS + """
        WHERE c.status = 'agendada' AND c.contatado = 0
          AND c.data_hora >= ? AND c.data_hora <= ?
        ORDER BY c.data_hora""",
        (agora.strftime(FORMATO_DATA), limite.strftime(FORMATO_DATA))))


# ===========================================================================
# 7. Estoque
# ===========================================================================
def listar_produtos(con, u, _):
    return linhas(con.execute("""
        SELECT *, (quantidade <= estoque_minimo) AS abaixo_minimo
          FROM produtos ORDER BY nome"""))


def dados_produto(d):
    exigir(d, "nome")
    minimo = numero(d, "estoque_minimo")
    if minimo < 0:
        raise ErroValidacao("O estoque mínimo não pode ser negativo.")
    return texto(d, "nome"), texto(d, "unidade") or "un", minimo


def criar_produto(con, u, d):
    nome, unidade, minimo = dados_produto(d)
    qtd = numero(d, "quantidade")
    if qtd < 0:
        raise ErroValidacao("A quantidade não pode ser negativa.")
    cur = con.execute("""INSERT INTO produtos (nome, unidade, quantidade, estoque_minimo)
                         VALUES (?, ?, ?, ?)""", (nome, unidade, qtd, minimo))
    if qtd > 0:
        con.execute("""INSERT INTO movimentacoes (produto_id, tipo, quantidade, data_hora,
                                                  observacao, usuario_id)
                       VALUES (?, 'entrada', ?, ?, 'Estoque inicial', ?)""",
                    (cur.lastrowid, qtd, agora_txt(), u["id"]))
    registrar(con, u, "Cadastrou produto", f"{nome} ({qtd:g} {unidade})")
    return {"id": cur.lastrowid}


def editar_produto(con, u, produto_id, d):
    """Edita nome, unidade e mínimo. A quantidade só muda por entrada/saída,
    para o histórico do estoque ficar sempre correto."""
    buscar(con, "produtos", produto_id)
    nome, unidade, minimo = dados_produto(d)
    con.execute("UPDATE produtos SET nome = ?, unidade = ?, estoque_minimo = ? WHERE id = ?",
                (nome, unidade, minimo, produto_id))
    registrar(con, u, "Editou produto", nome)
    return {"ok": True}


def excluir_produto(con, u, produto_id, _):
    p = buscar(con, "produtos", produto_id)
    usado = con.execute("""SELECT pr.nome FROM procedimento_produtos pp
                           JOIN procedimentos pr ON pr.id = pp.procedimento_id
                           WHERE pp.produto_id = ?""", (produto_id,)).fetchall()
    if usado:
        raise ErroValidacao("Este produto é usado no(s) procedimento(s): "
                            + ", ".join(r["nome"] for r in usado)
                            + ". Tire-o desses procedimentos antes de excluir.")
    con.execute("DELETE FROM movimentacoes WHERE produto_id = ?", (produto_id,))
    con.execute("DELETE FROM produtos WHERE id = ?", (produto_id,))
    registrar(con, u, "Excluiu produto", p["nome"])
    return {"ok": True}


def movimentar_produto(con, u, produto_id, d):
    exigir(d, "tipo", "quantidade")
    tipo = d["tipo"]
    qtd = numero(d, "quantidade")
    if tipo not in ("entrada", "saida"):
        raise ErroValidacao("Tipo deve ser 'entrada' ou 'saida'.")
    if qtd <= 0:
        raise ErroValidacao("Informe uma quantidade maior que zero.")
    prod = buscar(con, "produtos", produto_id)
    nova = prod["quantidade"] + (qtd if tipo == "entrada" else -qtd)
    if nova < 0:
        raise ErroValidacao(f"Estoque insuficiente (disponível: {prod['quantidade']:g} {prod['unidade']}).")
    con.execute("UPDATE produtos SET quantidade = ? WHERE id = ?", (nova, produto_id))
    con.execute("""INSERT INTO movimentacoes (produto_id, tipo, quantidade, data_hora,
                                              observacao, usuario_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (produto_id, tipo, qtd, agora_txt(), texto(d, "observacao"), u["id"]))
    registrar(con, u, "Entrada no estoque" if tipo == "entrada" else "Saída do estoque",
              f"{qtd:g} {prod['unidade']} de {prod['nome']}")
    return {"quantidade": nova}


def listar_movimentacoes(con, u, produto_id, _):
    return linhas(con.execute("""
        SELECT m.*, us.nome AS usuario FROM movimentacoes m
          LEFT JOIN usuarios us ON us.id = m.usuario_id
         WHERE m.produto_id = ? ORDER BY m.id DESC LIMIT 100""", (produto_id,)))


# ===========================================================================
# 8. Relatórios
# ===========================================================================
def relatorio_mensal(con, u, q):
    mes = q.get("mes") or datetime.now().strftime("%Y-%m")   # AAAA-MM
    if not re.fullmatch(r"\d{4}-\d{2}", mes):
        raise ErroValidacao("Mês inválido.")

    por_medico = linhas(con.execute("""
        SELECT m.nome AS medico,
               SUM(c.status = 'agendada')  AS agendadas,
               SUM(c.status = 'realizada') AS realizadas,
               SUM(c.status = 'cancelada') AS canceladas,
               COUNT(*) AS total
          FROM consultas c JOIN medicos m ON m.id = c.medico_id
         WHERE substr(c.data_hora, 1, 7) = ?
         GROUP BY m.id ORDER BY realizadas DESC, total DESC""", (mes,)))

    procedimentos = linhas(con.execute("""
        SELECT pr.nome, COUNT(*) AS realizadas
          FROM consultas c JOIN procedimentos pr ON pr.id = c.procedimento_id
         WHERE substr(c.data_hora, 1, 7) = ? AND c.status = 'realizada'
         GROUP BY pr.id ORDER BY realizadas DESC""", (mes,)))

    produtos = linhas(con.execute("""
        SELECT p.nome, p.unidade, SUM(m.quantidade) AS usado
          FROM movimentacoes m JOIN produtos p ON p.id = m.produto_id
         WHERE m.tipo = 'saida' AND substr(m.data_hora, 1, 7) = ?
         GROUP BY p.id ORDER BY usado DESC LIMIT 15""", (mes,)))

    resumo = dict(con.execute("""
        SELECT COUNT(*) AS total,
               COALESCE(SUM(status = 'realizada'), 0) AS realizadas,
               COALESCE(SUM(status = 'cancelada'), 0) AS canceladas,
               COALESCE(SUM(status = 'agendada'), 0)  AS agendadas,
               COUNT(DISTINCT paciente_id) AS pacientes_atendidos
          FROM consultas WHERE substr(data_hora, 1, 7) = ?""", (mes,)).fetchone())

    return {"mes": mes, "resumo": resumo, "por_medico": por_medico,
            "procedimentos": procedimentos, "produtos": produtos}


# ===========================================================================
# 9. Backup automático
# ===========================================================================
# Uma vez por dia o servidor copia o banco para a pasta "backups", com a data
# no nome (ex.: clinica-2026-11-25_0800.db), e apaga as cópias mais antigas,
# guardando só as últimas 30. Usa a função de backup do próprio SQLite, que faz
# a cópia com segurança mesmo com o sistema em uso.
# Para RESTAURAR: desligue o servidor, troque o clinica.db pela cópia desejada
# (renomeando-a para clinica.db) e ligue de novo.

def pasta_backups():
    return os.path.join(os.path.dirname(BANCO), "backups")


def listar_arquivos_backup():
    pasta = pasta_backups()
    if not os.path.isdir(pasta):
        return []
    nomes = sorted((n for n in os.listdir(pasta)
                    if n.startswith("clinica-") and n.endswith(".db")), reverse=True)
    return [{"nome": n, "tamanho_kb": round(os.path.getsize(os.path.join(pasta, n)) / 1024, 1),
             "data_hora": datetime.strptime(n[8:23], "%Y-%m-%d_%H%M").strftime(FORMATO_DATA)}
            for n in nomes if re.fullmatch(r"clinica-\d{4}-\d{2}-\d{2}_\d{4}\.db", n)]


def fazer_backup():
    pasta = pasta_backups()
    os.makedirs(pasta, exist_ok=True)
    nome = f"clinica-{datetime.now():%Y-%m-%d_%H%M}.db"
    destino_con = sqlite3.connect(os.path.join(pasta, nome))
    with conectar() as origem:
        origem.backup(destino_con)
    destino_con.close()
    for antigo in listar_arquivos_backup()[BACKUPS_GUARDADOS:]:   # apaga os mais velhos
        os.remove(os.path.join(pasta, antigo["nome"]))
    return nome


def backup_de_hoje_existe():
    hoje = datetime.now().strftime("%Y-%m-%d")
    return any(b["nome"].startswith(f"clinica-{hoje}") for b in listar_arquivos_backup())


def rotina_de_backup():
    """Roda em segundo plano: a cada hora confere se já tem backup de hoje."""
    while True:
        try:
            if not backup_de_hoje_existe():
                print(f"[{datetime.now():%H:%M:%S}] Backup automático criado:", fazer_backup())
        except Exception as e:
            print("ERRO no backup automático:", repr(e))
        threading.Event().wait(60 * 60)


def listar_backups(con, u, _):
    return {"pasta": pasta_backups(), "backups": listar_arquivos_backup(),
            "guardados": BACKUPS_GUARDADOS}


def backup_agora(con, u, _):
    nome = fazer_backup()
    registrar(con, u, "Fez backup manual", nome)
    return {"nome": nome}


# ===========================================================================
# 10. Pagamentos e financeiro
# ===========================================================================
def total_pago(con, consulta_id):
    return con.execute("""SELECT COALESCE(SUM(valor_centavos), 0) FROM pagamentos
                          WHERE consulta_id = ? AND estornado = 0""", (consulta_id,)).fetchone()[0]


def formas_de_pagamento(con, u, _):
    return {"formas": FORMAS_PAGAMENTO, "max_parcelas": MAX_PARCELAS}


def inserir_pagamento(con, u, consulta_id, d):
    c = buscar(con, "consultas", consulta_id)
    if c["status"] == "cancelada":
        raise ErroValidacao("Não é possível receber pagamento de consulta cancelada.")
    forma = texto(d, "forma")
    if forma not in FORMAS_PAGAMENTO:
        raise ErroValidacao("Escolha uma forma de pagamento.")
    parcelas = int(numero(d, "parcelas", 1))
    if forma != "Cartão de crédito":
        parcelas = 1
    if not 1 <= parcelas <= MAX_PARCELAS:
        raise ErroValidacao(f"O parcelamento vai de 1 a {MAX_PARCELAS} vezes.")
    if c["valor_centavos"] == 0:
        raise ErroValidacao("Esta consulta está sem valor. Edite a consulta e informe o valor antes de receber.")
    saldo = c["valor_centavos"] - total_pago(con, consulta_id)
    valor = ler_centavos(d, "valor", saldo)        # sem valor informado = paga o que falta
    if valor <= 0:
        raise ErroValidacao("Informe um valor maior que zero." if saldo > 0 else "Esta consulta já está paga.")
    if valor > saldo:
        raise ErroValidacao(f"O valor é maior do que falta pagar ({reais(saldo)}).")
    cur = con.execute("""INSERT INTO pagamentos (consulta_id, valor_centavos, forma, parcelas,
                                                 data_hora, usuario_id, observacao)
                         VALUES (?, ?, ?, ?, ?, ?, ?)""",
                      (consulta_id, valor, forma, parcelas, agora_txt(), u["id"], texto(d, "observacao")))
    descricao = f"{reais(valor)} em {forma}" + (f" ({parcelas}x)" if parcelas > 1 else "")
    registrar(con, u, "Recebeu pagamento", f"{descricao} · {descrever_consulta(con, consulta_id)}")
    return {"id": cur.lastrowid, "descricao": descricao, "falta": (saldo - valor) / 100}


def registrar_pagamento(con, u, consulta_id, d):
    return inserir_pagamento(con, u, consulta_id, d)


def estornar_pagamento(con, u, pagamento_id, d):
    """Desfaz um pagamento (ex.: lançado errado ou devolvido ao paciente).
    O registro não é apagado: fica marcado como estornado, para auditoria."""
    pg = buscar(con, "pagamentos", pagamento_id)
    if pg["estornado"]:
        raise ErroValidacao("Este pagamento já foi estornado.")
    con.execute("""UPDATE pagamentos SET estornado = 1, estornado_em = ?, estornado_por = ?
                   WHERE id = ?""", (agora_txt(), u["id"], pagamento_id))
    registrar(con, u, "Estornou pagamento",
              f"{reais(pg['valor_centavos'])} em {pg['forma']} · {descrever_consulta(con, pg['consulta_id'])}"
              + (f" · motivo: {texto(d, 'motivo')}" if texto(d, "motivo") else ""))
    return {"ok": True}


def relatorio_financeiro(con, u, q):
    mes = q.get("mes") or datetime.now().strftime("%Y-%m")
    if not re.fullmatch(r"\d{4}-\d{2}", mes):
        raise ErroValidacao("Mês inválido.")
    hoje = datetime.now().strftime("%Y-%m-%d")
    valido = "pg.estornado = 0"

    def soma(where, *args):
        return con.execute(f"SELECT COALESCE(SUM(pg.valor_centavos), 0), COUNT(*) FROM pagamentos pg "
                           f"WHERE {valido} AND {where}", args).fetchone()

    recebido_mes, qtd_mes = soma("substr(pg.data_hora, 1, 7) = ?", mes)
    recebido_hoje, qtd_hoje = soma("substr(pg.data_hora, 1, 10) = ?", hoje)
    atendimentos_pagos = con.execute(f"""SELECT COUNT(DISTINCT consulta_id) FROM pagamentos pg
                                         WHERE {valido} AND substr(pg.data_hora, 1, 7) = ?""", (mes,)).fetchone()[0]

    por_forma = [dict(r) for r in con.execute(f"""
        SELECT pg.forma, SUM(pg.valor_centavos) / 100.0 AS total, COUNT(*) AS quantidade
          FROM pagamentos pg WHERE {valido} AND substr(pg.data_hora, 1, 7) = ?
         GROUP BY pg.forma ORDER BY total DESC""", (mes,))]

    por_procedimento = [dict(r) for r in con.execute(f"""
        SELECT pr.nome, SUM(pg.valor_centavos) / 100.0 AS total, COUNT(DISTINCT c.id) AS atendimentos
          FROM pagamentos pg JOIN consultas c ON c.id = pg.consulta_id
          JOIN procedimentos pr ON pr.id = c.procedimento_id
         WHERE {valido} AND substr(pg.data_hora, 1, 7) = ?
         GROUP BY pr.id ORDER BY total DESC""", (mes,))]

    pagamentos = [dict(r) for r in con.execute("""
        SELECT pg.id, pg.data_hora, pg.forma, pg.parcelas, pg.valor_centavos / 100.0 AS valor,
               pg.estornado, pg.observacao, p.nome AS paciente, pr.nome AS procedimento,
               us.nome AS recebido_por, c.id AS consulta_id
          FROM pagamentos pg JOIN consultas c ON c.id = pg.consulta_id
          JOIN pacientes p ON p.id = c.paciente_id
          JOIN procedimentos pr ON pr.id = c.procedimento_id
          LEFT JOIN usuarios us ON us.id = pg.usuario_id
         WHERE substr(pg.data_hora, 1, 7) = ? ORDER BY pg.id DESC""", (mes,))]

    # A receber: consultas já realizadas que ainda têm saldo (de qualquer mês)
    a_receber = [completar_financeiro(dict(r)) for r in con.execute(
        SQL_CONSULTAS + " WHERE c.status = 'realizada' ORDER BY c.data_hora")]
    a_receber = [c for c in a_receber if c["situacao_pagamento"] in ("pendente", "parcial")]

    # Previsão: o que ainda falta receber das consultas agendadas daqui para frente
    previsto = sum(c["saldo"] for c in (completar_financeiro(dict(r)) for r in con.execute(
        SQL_CONSULTAS + " WHERE c.status = 'agendada' AND c.data_hora >= ?", (agora_txt(),))))

    return {
        "mes": mes,
        "resumo": {
            "recebido_mes": recebido_mes / 100, "pagamentos_mes": qtd_mes,
            "recebido_hoje": recebido_hoje / 100, "pagamentos_hoje": qtd_hoje,
            "ticket_medio": (recebido_mes / atendimentos_pagos / 100) if atendimentos_pagos else 0,
            "a_receber": sum(c["saldo"] for c in a_receber), "previsto": previsto,
        },
        "por_forma": por_forma, "por_procedimento": por_procedimento,
        "pagamentos": pagamentos, "a_receber": a_receber,
    }


# ===========================================================================
# 11. Rotas e servidor web
# ===========================================================================
# Cada rota: (método, caminho, função, quem pode usar)
#   "publico" = qualquer um (só o login) | "logado" = qualquer usuário
#   "admin"   = só administradores
# As funções recebem (con, usuario_logado, *ids_da_url, dados)
ROTAS = [
    ("POST", r"/api/login",                          fazer_login,          "publico"),
    ("POST", r"/api/logout",                         sair,                 "logado"),
    ("GET",  r"/api/eu",                             quem_sou,             "logado"),
    ("POST", r"/api/minha-senha",                    trocar_minha_senha,   "logado"),

    ("GET",  r"/api/usuarios",                       listar_usuarios,      "admin"),
    ("POST", r"/api/usuarios",                       criar_usuario,        "admin"),
    ("POST", r"/api/usuarios/(\d+)/ativo",           ativar_usuario,       "admin"),
    ("POST", r"/api/usuarios/(\d+)/senha",           redefinir_senha,      "admin"),
    ("GET",  r"/api/auditoria",                      listar_auditoria,     "admin"),

    ("GET",  r"/api/medicos",                        listar_medicos,       "logado"),
    ("POST", r"/api/medicos",                        criar_medico,         "logado"),
    ("POST", r"/api/medicos/(\d+)/editar",           editar_medico,        "logado"),
    ("POST", r"/api/medicos/(\d+)/excluir",          excluir_medico,       "logado"),

    ("GET",  r"/api/procedimentos",                  listar_procedimentos, "logado"),
    ("POST", r"/api/procedimentos",                  criar_procedimento,   "logado"),
    ("POST", r"/api/procedimentos/(\d+)/editar",     editar_procedimento,  "logado"),
    ("POST", r"/api/procedimentos/(\d+)/excluir",    excluir_procedimento, "logado"),

    ("GET",  r"/api/pacientes",                      listar_pacientes,     "logado"),
    ("POST", r"/api/pacientes",                      criar_paciente,       "logado"),
    ("POST", r"/api/pacientes/(\d+)/editar",         editar_paciente,      "logado"),
    ("POST", r"/api/pacientes/(\d+)/excluir",        excluir_paciente,     "logado"),

    ("GET",  r"/api/consultas",                      listar_consultas,     "logado"),
    ("POST", r"/api/consultas",                      criar_consulta,       "logado"),
    ("GET",  r"/api/consultas/(\d+)",                ver_consulta,         "logado"),
    ("POST", r"/api/consultas/(\d+)/editar",         editar_consulta,      "logado"),
    ("POST", r"/api/consultas/(\d+)/pagamento",      registrar_pagamento,  "logado"),
    ("POST", r"/api/pagamentos/(\d+)/estornar",      estornar_pagamento,   "admin"),
    ("GET",  r"/api/formas-pagamento",               formas_de_pagamento,  "logado"),
    ("GET",  r"/api/financeiro",                     relatorio_financeiro, "logado"),
    ("POST", r"/api/consultas/(\d+)/status",         mudar_status,         "logado"),
    ("POST", r"/api/consultas/(\d+)/contatado",      marcar_contatado,     "logado"),
    ("GET",  r"/api/alertas",                        listar_alertas,       "logado"),

    ("GET",  r"/api/produtos",                       listar_produtos,      "logado"),
    ("POST", r"/api/produtos",                       criar_produto,        "logado"),
    ("POST", r"/api/produtos/(\d+)/editar",          editar_produto,       "logado"),
    ("POST", r"/api/produtos/(\d+)/excluir",         excluir_produto,      "logado"),
    ("POST", r"/api/produtos/(\d+)/movimentar",      movimentar_produto,   "logado"),
    ("GET",  r"/api/produtos/(\d+)/movimentacoes",   listar_movimentacoes, "logado"),

    ("GET",  r"/api/relatorios",                     relatorio_mensal,     "logado"),

    ("GET",  r"/api/backups",                        listar_backups,       "admin"),
    ("POST", r"/api/backup",                         backup_agora,         "admin"),
]

# Arquivos que podem ser abertos sem login (a própria tela de login)
ARQUIVOS_PUBLICOS = {"/login.html", "/estilo.css"}


class Manipulador(BaseHTTPRequestHandler):

    def log_message(self, formato, *args):  # log mais limpo
        print(f"[{datetime.now():%H:%M:%S}] {self.client_address[0]} {formato % args}")

    def responder(self, codigo, corpo, tipo="application/json; charset=utf-8", cabecalhos=None):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        for nome, valor in (cabecalhos or {}).items():
            self.send_header(nome, valor)
        self.end_headers()
        self.wfile.write(corpo)

    def redirecionar(self, destino):
        self.send_response(302)
        self.send_header("Location", destino)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def token_do_cookie(self):
        for parte in (self.headers.get("Cookie") or "").split(";"):
            nome, _, valor = parte.strip().partition("=")
            if nome == "sessao":
                return valor
        return None

    def usuario_atual(self):
        with conectar() as con:
            return usuario_da_sessao(con, self.token_do_cookie())

    def do_GET(self):
        self.tratar("GET")

    def do_POST(self):
        self.tratar("POST")

    def tratar(self, metodo):
        caminho, _, consulta = self.path.partition("?")

        if not caminho.startswith("/api/"):
            return self.arquivo_estatico(caminho)

        params = {}
        for par in consulta.split("&"):
            if "=" in par:
                k, v = par.split("=", 1)
                params[unquote_plus(k)] = unquote_plus(v)

        dados = {}
        if metodo == "POST":
            tamanho = int(self.headers.get("Content-Length") or 0)
            if tamanho:
                try:
                    dados = json.loads(self.rfile.read(tamanho).decode("utf-8"))
                except json.JSONDecodeError:
                    return self.responder(400, {"erro": "JSON inválido."})
            if not isinstance(dados, dict):
                return self.responder(400, {"erro": "JSON inválido."})
            dados["_token_atual"] = self.token_do_cookie()

        for m, padrao, funcao, acesso in ROTAS:
            achou = re.fullmatch(padrao, caminho)
            if not (m == metodo and achou):
                continue

            # ---- controle de acesso: o "porteiro" do sistema ----
            usuario = None
            if acesso != "publico":
                usuario = self.usuario_atual()
                if not usuario:
                    return self.responder(401, {"erro": "Faça login para continuar."})
                if acesso == "admin" and not usuario["admin"]:
                    return self.responder(403, {"erro": "Apenas administradores podem fazer isso."})

            try:
                with trava_escrita if metodo == "POST" else _sem_trava:
                    with conectar() as con:
                        ids = [int(g) for g in achou.groups()]
                        resultado = funcao(con, usuario, *ids, dados if metodo == "POST" else params)
            except ErroValidacao as e:
                return self.responder(400, {"erro": str(e)})
            except (ValueError, sqlite3.IntegrityError) as e:
                return self.responder(400, {"erro": f"Dados inválidos: {e}"})
            except Exception as e:  # erro inesperado
                print("ERRO:", repr(e))
                return self.responder(500, {"erro": "Erro interno no servidor."})

            # login/logout gravam ou apagam o cookie da sessão no navegador
            cab = {}
            if funcao is fazer_login:
                token = resultado.pop("_token")
                cab["Set-Cookie"] = (f"sessao={token}; HttpOnly; SameSite=Strict; Path=/; "
                                     f"Max-Age={int(DURACAO_SESSAO.total_seconds())}")
            elif funcao is sair:
                cab["Set-Cookie"] = "sessao=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"
            return self.responder(200, resultado, cabecalhos=cab)

        self.responder(404, {"erro": "Rota não encontrada."})

    def arquivo_estatico(self, caminho):
        if caminho in ("", "/"):
            caminho = "/index.html"
        # Sem login, qualquer tela (menos a de login) manda para o login
        if caminho not in ARQUIVOS_PUBLICOS and not self.usuario_atual():
            return self.redirecionar("/login.html")
        arquivo = os.path.normpath(os.path.join(PASTA_STATIC, caminho.lstrip("/")))
        if not arquivo.startswith(PASTA_STATIC) or not os.path.isfile(arquivo):
            return self.responder(404, b"Nao encontrado", "text/plain")
        tipos = {".html": "text/html; charset=utf-8", ".js": "application/javascript",
                 ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}
        with open(arquivo, "rb") as f:
            self.responder(200, f.read(), tipos.get(os.path.splitext(arquivo)[1], "application/octet-stream"))


class _SemTrava:
    def __enter__(self): return self
    def __exit__(self, *a): return False


_sem_trava = _SemTrava()


def conferir_arquivos():
    """Avisa logo no início se faltar algum arquivo da pasta static
    (evita o erro 404 na tela de login)."""
    faltando = [n for n in ("index.html", "login.html", "estilo.css", "app.js")
                if not os.path.isfile(os.path.join(PASTA_STATIC, n))]
    if faltando:
        print("ATENÇÃO: não encontrei estes arquivos em", PASTA_STATIC)
        for n in faltando:
            print("   -", n)
        print("Coloque-os dentro da pasta 'static', ao lado deste servidor.py.\n")


def ip_local():
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # não envia nada, só descobre o IP da rede
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


if __name__ == "__main__":
    conferir_arquivos()
    criar_tabelas()
    criar_admin_inicial()
    threading.Thread(target=rotina_de_backup, daemon=True).start()
    servidor = ThreadingHTTPServer(("0.0.0.0", PORTA), Manipulador)
    print("=" * 60)
    print(" Sistema da Clínica de Estética - servidor iniciado")
    print(f" Neste computador:        http://localhost:{PORTA}")
    print(f" Nos outros computadores: http://{ip_local()}:{PORTA}")
    print(f" Backups diários em:      {pasta_backups()}")
    print(" Para desligar: Ctrl + C")
    print("=" * 60)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
