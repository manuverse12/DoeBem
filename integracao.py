"""
DoeBem - Integração com o DoeJá
--------------------------------
O DoeBem registra as entregas (kit + itens + instituição) e envia cada uma ao
DoeJá, que é quem executa a entrega. O DoeJá devolve o andamento (Agendada,
Entregue, Cancelada) pelo endpoint /api/integracao/entregas/<id>/status.

Configuração por variáveis de ambiente:
  DOEJA_URL           endereço do DoeJá            (padrão http://127.0.0.1:5001)
  INTEGRACAO_TOKEN    segredo compartilhado        (use o MESMO valor nos dois sistemas)
  INTEGRACAO_TIMEOUT  tempo limite em segundos     (padrão 5)
"""

import hmac
import json
import os
import urllib.error
import urllib.request
from datetime import datetime

from flask import request

from db import get_db

# CONFIGURAÇÃO DA INTEGRAÇÃO COM O DOEJÁ

import os

DOEJA_URL = os.environ.get(
    "DOEJA_URL",
    "https://doej.onrender.com"
).rstrip("/")

TOKEN = os.environ.get(
    "INTEGRACAO_TOKEN"
)

if not TOKEN:
    raise RuntimeError(
        "A variável INTEGRACAO_TOKEN não foi configurada."
    )

TIMEOUT = float(os.environ.get("INTEGRACAO_TIMEOUT", "30"))

# Vocabulário do DoeJá -> vocabulário do DoeBem
STATUS_DOEJA_PARA_DOEBEM = {
    "pendente": "AGUARDANDO",
    "agendada": "AGENDADA",
    "entregue": "ENTREGUE",
    "cancelada": "CANCELADA",
}
STATUS_FINAIS = ("ENTREGUE", "CANCELADA")

# Colunas acrescentadas à tabela "entregas" (migração aditiva, não mexe nos dados existentes).
# Entregas antigas ficam como ENTREGUE e sem envio (status_envio NULL).
COLUNAS_NOVAS = {
    "status_entrega": "TEXT NOT NULL DEFAULT 'ENTREGUE'",  # AGUARDANDO | AGENDADA | ENTREGUE | CANCELADA
    "status_envio": "TEXT",                                # PENDENTE | ENVIADA | FALHA (NULL = entrega antiga)
    "id_entrega_doeja": "INTEGER",
    "enviado_em": "TEXT",
    "erro_envio": "TEXT",
    "responsavel_doeja": "TEXT",
    "concluido_em": "TEXT",
}


class IntegracaoErro(Exception):
    pass


def agora():
    return datetime.now().isoformat(timespec="seconds")


# ----------------------------------------------------------------------------
# Banco
# ----------------------------------------------------------------------------
# Schema do DoeBem (reconstruído a partir das consultas do app.py). Só é usado se o banco estiver vazio:
# todos os comandos são "IF NOT EXISTS", então em um banco já populado nada é alterado.
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    senha TEXT NOT NULL,
    sistema TEXT,
    ativo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS doadores (
    id_doador INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    telefone TEXT,
    email TEXT
);
CREATE TABLE IF NOT EXISTS instituicoes (
    id_instituicao INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    responsavel TEXT,
    telefone TEXT,
    email TEXT,
    endereco TEXT
);
CREATE TABLE IF NOT EXISTS doacoes (
    id_doacao INTEGER PRIMARY KEY AUTOINCREMENT,
    id_doador INTEGER NOT NULL REFERENCES doadores(id_doador),
    data_doacao TEXT NOT NULL,
    observacao TEXT
);
CREATE TABLE IF NOT EXISTS itens (
    id_item INTEGER PRIMARY KEY AUTOINCREMENT,
    id_doacao INTEGER NOT NULL REFERENCES doacoes(id_doacao),
    categoria TEXT NOT NULL CHECK (categoria IN ('ROUPA','BRINQUEDO','MATERIAL_ESCOLAR','OUTRO')),
    descricao TEXT NOT NULL,
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    estado TEXT NOT NULL CHECK (estado IN ('NOVO','BOM','REGULAR','INADEQUADO')),
    status TEXT
);
CREATE TABLE IF NOT EXISTS triagens (
    id_triagem INTEGER PRIMARY KEY AUTOINCREMENT,
    id_item INTEGER NOT NULL REFERENCES itens(id_item),
    data_triagem TEXT,
    resultado TEXT,
    observacao TEXT
);
CREATE TABLE IF NOT EXISTS estoque (
    id_estoque INTEGER PRIMARY KEY AUTOINCREMENT,
    id_item INTEGER NOT NULL UNIQUE REFERENCES itens(id_item),
    quantidade_disponivel INTEGER NOT NULL DEFAULT 0,
    data_entrada TEXT DEFAULT CURRENT_DATE
);
CREATE TABLE IF NOT EXISTS kits (
    id_kit INTEGER PRIMARY KEY AUTOINCREMENT,
    id_instituicao INTEGER NOT NULL REFERENCES instituicoes(id_instituicao),
    data_criacao TEXT,
    status TEXT,
    observacao TEXT
);
CREATE TABLE IF NOT EXISTS itens_kit (
    id_item_kit INTEGER PRIMARY KEY AUTOINCREMENT,
    id_kit INTEGER NOT NULL REFERENCES kits(id_kit),
    id_item INTEGER NOT NULL REFERENCES itens(id_item),
    quantidade INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS entregas (
    id_entrega INTEGER PRIMARY KEY AUTOINCREMENT,
    id_kit INTEGER NOT NULL REFERENCES kits(id_kit),
    id_instituicao INTEGER NOT NULL REFERENCES instituicoes(id_instituicao),
    data_entrega TEXT NOT NULL,
    quantidade_beneficiados INTEGER NOT NULL DEFAULT 1,
    observacao TEXT
);
"""


def criar_schema_se_vazio(conn):
    """Banco vazio (0 bytes)? Cria as tabelas e o usuário de demonstração mostrado na tela de login."""
    conn.executescript(SCHEMA_SQL)
    if conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO usuarios (nome, email, senha, sistema, ativo) VALUES (?,?,?,?,1)",
            ("Administrador", "admin@doerenove.com", "123456", "DOEBEM"),
        )
        print("[doebem] Banco vazio: tabelas criadas. Login inicial: admin@doerenove.com / 123456")
    conn.commit()


def migrar_banco():
    """Cria o schema se o banco estiver vazio e adiciona as colunas de integração em 'entregas'."""
    conn = get_db()
    try:
        criar_schema_se_vazio(conn)
        existentes = {r["name"] for r in conn.execute("PRAGMA table_info(entregas)")}
        if not existentes:
            print("[integracao] Tabela 'entregas' não existe em doebem.db; migração ignorada.")
            return
        for coluna, definicao in COLUNAS_NOVAS.items():
            if coluna not in existentes:
                conn.execute(f"ALTER TABLE entregas ADD COLUMN {coluna} {definicao}")
        conn.commit()
    finally:
        conn.close()


# ----------------------------------------------------------------------------
# Autenticação entre sistemas
# ----------------------------------------------------------------------------
def token_valido():
    enviado = request.headers.get("X-Integracao-Token", "")
    return hmac.compare_digest(enviado.encode(), TOKEN.encode())


# ----------------------------------------------------------------------------
# HTTP
# ----------------------------------------------------------------------------
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # chamada interna: sem proxy


def _post_json(url, payload):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Integracao-Token": TOKEN},
        method="POST",
    )
    try:
        with _opener.open(req, timeout=TIMEOUT) as resp:
            return resp.status, _json_ou_vazio(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, _json_ou_vazio(e.read())
    except (urllib.error.URLError, OSError) as e:
        raise IntegracaoErro(f"DoeJá indisponível em {DOEJA_URL} ({getattr(e, 'reason', e)})")


def _json_ou_vazio(raw):
    try:
        return json.loads(raw or b"{}")
    except ValueError:
        return {}


# ----------------------------------------------------------------------------
# DoeBem -> DoeJá
# ----------------------------------------------------------------------------
def montar_payload(conn, id_entrega):
    e = conn.execute(
        """SELECT en.id_entrega, en.id_kit, en.data_entrega, en.quantidade_beneficiados, en.observacao,
                  ins.id_instituicao, ins.nome, ins.responsavel, ins.telefone, ins.email, ins.endereco
           FROM entregas en JOIN instituicoes ins ON ins.id_instituicao = en.id_instituicao
           WHERE en.id_entrega = ?""",
        (id_entrega,),
    ).fetchone()
    if not e:
        return None
    itens = conn.execute(
        """SELECT it.descricao, it.categoria, ik.quantidade
           FROM itens_kit ik JOIN itens it ON it.id_item = ik.id_item
           WHERE ik.id_kit = ?""",
        (e["id_kit"],),
    ).fetchall()
    return {
        "origem": "DoeBem",
        "id_entrega_origem": e["id_entrega"],
        "data_entrega": e["data_entrega"],
        "quantidade_beneficiados": e["quantidade_beneficiados"],
        "observacao": e["observacao"] or "",
        "instituicao": {
            "id": e["id_instituicao"],
            "nome": e["nome"],
            "responsavel": e["responsavel"] or "",
            "telefone": e["telefone"] or "",
            "email": e["email"] or "",
            "endereco": e["endereco"] or "",
        },
        "itens": [dict(i) for i in itens],
    }


def enviar_entrega(id_entrega):
    """Envia a entrega ao DoeJá e grava o resultado. Retorna (ok, mensagem)."""
    conn = get_db()
    try:
        payload = montar_payload(conn, id_entrega)
        if payload is None:
            return False, "Entrega não encontrada."
        try:
            http, corpo = _post_json(f"{DOEJA_URL}/api/integracao/entregas", payload)
            if http in (200, 201) and corpo.get("sucesso"):
                conn.execute(
                    """UPDATE entregas SET status_envio='ENVIADA', id_entrega_doeja=?, enviado_em=?, erro_envio=NULL
                       WHERE id_entrega=?""",
                    (corpo.get("id_entrega_doeja"), agora(), id_entrega),
                )
                conn.commit()
                return True, "Entrega enviada ao DoeJá."
            erro = corpo.get("mensagem") or f"DoeJá respondeu HTTP {http}."
        except IntegracaoErro as e:
            erro = str(e)
        conn.execute(
            "UPDATE entregas SET status_envio='FALHA', erro_envio=? WHERE id_entrega=?", (erro, id_entrega)
        )
        conn.commit()
        return False, erro
    finally:
        conn.close()


# ----------------------------------------------------------------------------
# DoeJá -> DoeBem (retorno de status)
# ----------------------------------------------------------------------------
def aplicar_status(id_entrega, dados):
    """Aplica o status informado pelo DoeJá. Retorna (http_status, corpo_json)."""
    novo = STATUS_DOEJA_PARA_DOEBEM.get(str(dados.get("status", "")).strip().lower())
    if not novo:
        return 400, {"sucesso": False, "mensagem": "Status inválido."}

    conn = get_db()
    try:
        entrega = conn.execute(
            "SELECT id_entrega, id_kit, status_entrega FROM entregas WHERE id_entrega = ?", (id_entrega,)
        ).fetchone()
        if not entrega:
            return 404, {"sucesso": False, "mensagem": "Entrega não encontrada."}

        atual = entrega["status_entrega"]
        if atual == novo:  # reenvio do mesmo status: nada a fazer (idempotente)
            return 200, {"sucesso": True, "status": atual}
        if atual in STATUS_FINAIS:
            return 409, {"sucesso": False, "mensagem": f"Entrega já está {atual} e não pode mudar."}

        conn.execute(
            """UPDATE entregas SET status_entrega=?, responsavel_doeja=?, concluido_em=?
               WHERE id_entrega=?""",
            (
                novo,
                dados.get("responsavel"),
                dados.get("data_conclusao") if novo in STATUS_FINAIS else None,
                id_entrega,
            ),
        )
        # Entrega cancelada: os itens voltam para o estoque do DoeBem.
        if novo == "CANCELADA":
            itens = conn.execute(
                "SELECT id_item, quantidade FROM itens_kit WHERE id_kit = ?", (entrega["id_kit"],)
            ).fetchall()
            for it in itens:
                conn.execute(
                    "UPDATE estoque SET quantidade_disponivel = quantidade_disponivel + ? WHERE id_item = ?",
                    (it["quantidade"], it["id_item"]),
                )
        conn.commit()
        return 200, {"sucesso": True, "status": novo}
    except Exception as e:
        conn.rollback()
        return 500, {"sucesso": False, "mensagem": str(e)}
    finally:
        conn.close()
