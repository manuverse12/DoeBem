"""
DoeBem - Sistema de Gestão de Doações
Projeto 1 - Doe Bem (roupas, brinquedos e materiais escolares)
--------------------------------------------------------------
Backend Flask com API JSON + páginas HTML separadas.
Banco de dados: SQLite (database/doebem.db)
"""

import os

from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from datetime import datetime, date
from functools import wraps
from db import get_db, dict_rows

# Segredo compartilhado com o DoeJá (tem que ser IGUAL nos dois). Uma variável de ambiente INTEGRACAO_TOKEN tem prioridade.
os.environ.setdefault("INTEGRACAO_TOKEN", "PtodL-8qug9sh43Wmbp2oiYQwAufCf3M")
import integracao

app = Flask(__name__)
app.secret_key = "doebem-chave-secreta-projeto-2026"

# Garante as colunas usadas na integração com o DoeJá (não altera dados existentes)
integracao.migrar_banco()

# Limite mínimo para considerar "estoque baixo"
ESTOQUE_BAIXO_LIMITE = 5

# Categorias / Tipos de doação aceitos pelo sistema (deve bater com o CHECK da tabela "itens")
TIPOS_DOACAO = ["ROUPA", "BRINQUEDO", "MATERIAL_ESCOLAR", "OUTRO"]

# Estados aceitos para os itens doados (deve bater com o CHECK da tabela "itens")
ESTADOS_ITEM = ["NOVO", "BOM", "REGULAR", "INADEQUADO"]


# ----------------------------------------------------------------------------
# Autenticação
# ----------------------------------------------------------------------------
def login_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"erro": "Não autenticado"}), 401
            return redirect(url_for("login_page"))
        return view_func(*args, **kwargs)
    return wrapper


# ----------------------------------------------------------------------------
# PÁGINAS
# ----------------------------------------------------------------------------
@app.route("/")
def login_page():
    if "user_id" in session:
        return redirect(url_for("menu_page"))
    return render_template("login.html")


@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or request.form
    email = (data.get("email") or "").strip()
    senha = (data.get("senha") or "").strip()

    conn = get_db()
    user = conn.execute(
        "SELECT * FROM usuarios WHERE email = ? AND senha = ? AND ativo = 1",
        (email, senha),
    ).fetchone()
    conn.close()

    if user:
        session["user_id"] = user["id_usuario"]
        session["user_nome"] = user["nome"]
        session["user_sistema"] = user["sistema"]
        return jsonify({"sucesso": True, "redirect": url_for("menu_page")})
    return jsonify({"sucesso": False, "mensagem": "E-mail ou senha inválidos."}), 401


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login_page"))


@app.route("/menu")
@login_required
def menu_page():
    return render_template("menu.html", nome=session.get("user_nome"))


@app.route("/dashboard")
@login_required
def dashboard_page():
    return render_template("dashboard.html", nome=session.get("user_nome"))


@app.route("/doadores")
@login_required
def doadores_page():
    return render_template("doadores.html", nome=session.get("user_nome"))


@app.route("/instituicoes")
@login_required
def instituicoes_page():
    return render_template("instituicoes.html", nome=session.get("user_nome"))


@app.route("/doacoes")
@login_required
def doacoes_page():
    return render_template("doacoes.html", nome=session.get("user_nome"), tipos=TIPOS_DOACAO)


@app.route("/estoque")
@login_required
def estoque_page():
    return render_template("estoque.html", nome=session.get("user_nome"))


@app.route("/entregas")
@login_required
def entregas_page():
    return render_template("entregas.html", nome=session.get("user_nome"))


# ----------------------------------------------------------------------------
# API - DASHBOARD
# ----------------------------------------------------------------------------
@app.route("/api/dashboard")
@login_required
def api_dashboard():
    conn = get_db()

    doadores = conn.execute("SELECT COUNT(*) c FROM doadores").fetchone()["c"]
    beneficiarios = conn.execute("SELECT COUNT(*) c FROM instituicoes").fetchone()["c"]
    doacoes_recebidas = conn.execute("SELECT COUNT(*) c FROM doacoes").fetchone()["c"]
    doacoes_distribuidas = conn.execute(
        "SELECT COUNT(*) c FROM entregas WHERE status_entrega = 'ENTREGUE'"
    ).fetchone()["c"]
    itens_disponiveis = conn.execute(
        "SELECT COALESCE(SUM(quantidade_disponivel),0) c FROM estoque"
    ).fetchone()["c"]
    itens_baixo = conn.execute(
        "SELECT COUNT(*) c FROM estoque WHERE quantidade_disponivel <= ? AND quantidade_disponivel > 0",
        (ESTOQUE_BAIXO_LIMITE,),
    ).fetchone()["c"]
    itens_zerados = conn.execute(
        "SELECT COUNT(*) c FROM estoque WHERE quantidade_disponivel = 0"
    ).fetchone()["c"]

    hoje = date.today()
    primeiro_dia_mes = hoje.replace(day=1).isoformat()
    doacoes_mes = conn.execute(
        "SELECT COUNT(*) c FROM doacoes WHERE data_doacao >= ?", (primeiro_dia_mes,)
    ).fetchone()["c"]

    beneficiados_total = conn.execute(
        "SELECT COALESCE(SUM(quantidade_beneficiados),0) c FROM entregas WHERE status_entrega = 'ENTREGUE'"
    ).fetchone()["c"]

    por_categoria = conn.execute(
        """SELECT i.categoria, COALESCE(SUM(e.quantidade_disponivel),0) total
           FROM itens i
           LEFT JOIN estoque e ON e.id_item = i.id_item
           GROUP BY i.categoria
           ORDER BY total DESC"""
    ).fetchall()

    estoque_criticos = conn.execute(
        """SELECT i.descricao, i.categoria, e.quantidade_disponivel
           FROM estoque e
           JOIN itens i ON i.id_item = e.id_item
           WHERE e.quantidade_disponivel <= ?
           ORDER BY e.quantidade_disponivel ASC
           LIMIT 8""",
        (ESTOQUE_BAIXO_LIMITE,),
    ).fetchall()

    ultimas_doacoes = conn.execute(
        """SELECT d.id_doacao, d.data_doacao, dr.nome AS doador, d.observacao
           FROM doacoes d
           JOIN doadores dr ON dr.id_doador = d.id_doador
           ORDER BY d.id_doacao DESC LIMIT 5"""
    ).fetchall()

    conn.close()

    return jsonify({
        "doadores": doadores,
        "beneficiarios": beneficiarios,
        "doacoes_recebidas": doacoes_recebidas,
        "doacoes_distribuidas": doacoes_distribuidas,
        "itens_disponiveis": itens_disponiveis,
        "itens_estoque_baixo": itens_baixo,
        "itens_zerados": itens_zerados,
        "doacoes_no_mes": doacoes_mes,
        "beneficiados_total": beneficiados_total,
        "por_categoria": dict_rows(por_categoria),
        "estoque_criticos": dict_rows(estoque_criticos),
        "ultimas_doacoes": dict_rows(ultimas_doacoes),
        "limite_estoque_baixo": ESTOQUE_BAIXO_LIMITE,
    })


# ----------------------------------------------------------------------------
# API - DOADORES
# ----------------------------------------------------------------------------
@app.route("/api/doadores", methods=["GET", "POST"])
@login_required
def api_doadores():
    conn = get_db()
    if request.method == "GET":
        rows = conn.execute("SELECT * FROM doadores ORDER BY nome").fetchall()
        conn.close()
        return jsonify(dict_rows(rows))

    data = request.get_json()
    conn.execute(
        "INSERT INTO doadores (nome, telefone, email) VALUES (?,?,?)",
        (data["nome"], data.get("telefone"), data.get("email")),
    )
    conn.commit()
    conn.close()
    return jsonify({"sucesso": True}), 201


@app.route("/api/doadores/<int:id_doador>", methods=["PUT", "DELETE"])
@login_required
def api_doador_detail(id_doador):
    conn = get_db()
    if request.method == "DELETE":
        conn.execute("DELETE FROM doadores WHERE id_doador = ?", (id_doador,))
        conn.commit()
        conn.close()
        return jsonify({"sucesso": True})

    data = request.get_json()
    conn.execute(
        "UPDATE doadores SET nome=?, telefone=?, email=? WHERE id_doador=?",
        (data["nome"], data.get("telefone"), data.get("email"), id_doador),
    )
    conn.commit()
    conn.close()
    return jsonify({"sucesso": True})


# ----------------------------------------------------------------------------
# API - INSTITUIÇÕES (BENEFICIÁRIOS)
# ----------------------------------------------------------------------------
@app.route("/api/instituicoes", methods=["GET", "POST"])
@login_required
def api_instituicoes():
    conn = get_db()
    if request.method == "GET":
        rows = conn.execute("SELECT * FROM instituicoes ORDER BY nome").fetchall()
        conn.close()
        return jsonify(dict_rows(rows))

    data = request.get_json()
    conn.execute(
        "INSERT INTO instituicoes (nome, responsavel, telefone, email, endereco) VALUES (?,?,?,?,?)",
        (data["nome"], data.get("responsavel"), data.get("telefone"), data.get("email"), data.get("endereco")),
    )
    conn.commit()
    conn.close()
    return jsonify({"sucesso": True}), 201


@app.route("/api/instituicoes/<int:id_instituicao>", methods=["PUT", "DELETE"])
@login_required
def api_instituicao_detail(id_instituicao):
    conn = get_db()
    if request.method == "DELETE":
        conn.execute("DELETE FROM instituicoes WHERE id_instituicao = ?", (id_instituicao,))
        conn.commit()
        conn.close()
        return jsonify({"sucesso": True})

    data = request.get_json()
    conn.execute(
        "UPDATE instituicoes SET nome=?, responsavel=?, telefone=?, email=?, endereco=? WHERE id_instituicao=?",
        (data["nome"], data.get("responsavel"), data.get("telefone"), data.get("email"), data.get("endereco"), id_instituicao),
    )
    conn.commit()
    conn.close()
    return jsonify({"sucesso": True})


# ----------------------------------------------------------------------------
# API - DOAÇÕES RECEBIDAS (doação + itens + triagem + estoque)
# ----------------------------------------------------------------------------
@app.route("/api/doacoes", methods=["GET", "POST"])
@login_required
def api_doacoes():
    conn = get_db()
    if request.method == "GET":
        rows = conn.execute(
            """SELECT d.id_doacao, d.data_doacao, d.observacao, dr.nome AS doador, dr.id_doador
               FROM doacoes d JOIN doadores dr ON dr.id_doador = d.id_doador
               ORDER BY d.id_doacao DESC"""
        ).fetchall()
        resultado = []
        for d in rows:
            itens = conn.execute(
                """SELECT it.*, t.resultado, t.observacao AS obs_triagem
                   FROM itens it LEFT JOIN triagens t ON t.id_item = it.id_item
                   WHERE it.id_doacao = ?""",
                (d["id_doacao"],),
            ).fetchall()
            item_dict = dict(d)
            item_dict["itens"] = dict_rows(itens)
            resultado.append(item_dict)
        conn.close()
        return jsonify(resultado)

    # POST - cria doação com lista de itens
    data = request.get_json()
    id_doador = data["id_doador"]
    data_doacao = data.get("data_doacao") or date.today().isoformat()
    observacao = data.get("observacao", "")
    itens = data.get("itens", [])

    if not itens:
        return jsonify({"sucesso": False, "mensagem": "Informe ao menos um item."}), 400

    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO doacoes (id_doador, data_doacao, observacao) VALUES (?,?,?)",
            (id_doador, data_doacao, observacao),
        )
        id_doacao = cur.lastrowid

        for item in itens:
            estado = item.get("estado", "BOM")
            resultado_triagem = "APROVADO" if estado in ("NOVO", "BOM") else "RECUSADO"

            cur.execute(
                "INSERT INTO itens (id_doacao, categoria, descricao, quantidade, estado, status) VALUES (?,?,?,?,?,?)",
                (id_doacao, item["categoria"], item["descricao"], int(item["quantidade"]), estado, resultado_triagem),
            )
            id_item = cur.lastrowid

            cur.execute(
                "INSERT INTO triagens (id_item, data_triagem, resultado, observacao) VALUES (?,?,?,?)",
                (id_item, data_doacao, resultado_triagem, item.get("obs_triagem", "")),
            )

            # Só entra no estoque se aprovado na triagem
            if resultado_triagem == "APROVADO":
                cur.execute(
                    "INSERT INTO estoque (id_item, quantidade_disponivel) VALUES (?,?)",
                    (id_item, int(item["quantidade"])),
                )

        conn.commit()
        return jsonify({"sucesso": True, "id_doacao": id_doacao}), 201
    except Exception as e:
        conn.rollback()
        return jsonify({"sucesso": False, "mensagem": str(e)}), 400
    finally:
        conn.close()


@app.route("/api/doacoes/<int:id_doacao>", methods=["DELETE"])
@login_required
def api_doacao_delete(id_doacao):
    conn = get_db()
    itens = conn.execute("SELECT id_item FROM itens WHERE id_doacao = ?", (id_doacao,)).fetchall()
    for it in itens:
        conn.execute("DELETE FROM estoque WHERE id_item = ?", (it["id_item"],))
        conn.execute("DELETE FROM triagens WHERE id_item = ?", (it["id_item"],))
    conn.execute("DELETE FROM itens WHERE id_doacao = ?", (id_doacao,))
    conn.execute("DELETE FROM doacoes WHERE id_doacao = ?", (id_doacao,))
    conn.commit()
    conn.close()
    return jsonify({"sucesso": True})


# ----------------------------------------------------------------------------
# API - ESTOQUE (saldo disponível por item)
# ----------------------------------------------------------------------------
@app.route("/api/estoque", methods=["GET"])
@login_required
def api_estoque():
    conn = get_db()
    rows = conn.execute(
        """SELECT e.id_estoque, e.id_item, e.quantidade_disponivel, e.data_entrada,
                  i.categoria, i.descricao, i.estado
           FROM estoque e JOIN itens i ON i.id_item = e.id_item
           ORDER BY e.quantidade_disponivel ASC"""
    ).fetchall()
    conn.close()
    return jsonify(dict_rows(rows))


# ----------------------------------------------------------------------------
# API - ENTREGAS (doações distribuídas) -> cria kit + itens_kit + entrega
# ----------------------------------------------------------------------------
@app.route("/api/entregas", methods=["GET", "POST"])
@login_required
def api_entregas():
    conn = get_db()
    if request.method == "GET":
        rows = conn.execute(
            """SELECT en.id_entrega, en.data_entrega, en.quantidade_beneficiados, en.observacao,
                      en.status_entrega, en.status_envio, en.erro_envio, en.responsavel_doeja,
                      en.concluido_em, ins.nome AS instituicao, k.id_kit
               FROM entregas en
               JOIN instituicoes ins ON ins.id_instituicao = en.id_instituicao
               JOIN kits k ON k.id_kit = en.id_kit
               ORDER BY en.id_entrega DESC"""
        ).fetchall()
        resultado = []
        for r in rows:
            itens_kit = conn.execute(
                """SELECT ik.quantidade, it.descricao, it.categoria
                   FROM itens_kit ik JOIN itens it ON it.id_item = ik.id_item
                   WHERE ik.id_kit = ?""",
                (r["id_kit"],),
            ).fetchall()
            d = dict(r)
            d["itens"] = dict_rows(itens_kit)
            resultado.append(d)
        conn.close()
        return jsonify(resultado)

    data = request.get_json()
    id_instituicao = data["id_instituicao"]
    data_entrega = data.get("data_entrega") or date.today().isoformat()
    quantidade_beneficiados = int(data.get("quantidade_beneficiados", 1))
    observacao = data.get("observacao", "")
    itens = data.get("itens", [])  # [{id_item, quantidade}]

    if not itens:
        return jsonify({"sucesso": False, "mensagem": "Selecione ao menos um item para distribuir."}), 400

    try:
        cur = conn.cursor()

        # valida saldo disponível
        for item in itens:
            saldo = cur.execute(
                "SELECT quantidade_disponivel FROM estoque WHERE id_item = ?", (item["id_item"],)
            ).fetchone()
            if not saldo or saldo["quantidade_disponivel"] < int(item["quantidade"]):
                return jsonify({
                    "sucesso": False,
                    "mensagem": f"Saldo insuficiente para o item selecionado."
                }), 400

        cur.execute(
            "INSERT INTO kits (id_instituicao, data_criacao, status, observacao) VALUES (?,?,?,?)",
            (id_instituicao, data_entrega, "ENTREGUE", observacao),
        )
        id_kit = cur.lastrowid

        for item in itens:
            qtd = int(item["quantidade"])
            cur.execute(
                "INSERT INTO itens_kit (id_kit, id_item, quantidade) VALUES (?,?,?)",
                (id_kit, item["id_item"], qtd),
            )
            cur.execute(
                "UPDATE estoque SET quantidade_disponivel = quantidade_disponivel - ? WHERE id_item = ?",
                (qtd, item["id_item"]),
            )

        cur.execute(
            """INSERT INTO entregas (id_kit, id_instituicao, data_entrega, quantidade_beneficiados, observacao,
                                    status_entrega, status_envio)
               VALUES (?,?,?,?,?, 'AGUARDANDO', 'PENDENTE')""",
            (id_kit, id_instituicao, data_entrega, quantidade_beneficiados, observacao),
        )
        id_entrega = cur.lastrowid

        conn.commit()

        # Envia ao DoeJá. Se ele estiver fora do ar a entrega fica salva com status_envio=FALHA
        # e pode ser reenviada em /api/entregas/<id>/reenviar.
        enviada, mensagem = integracao.enviar_entrega(id_entrega)
        resposta = {"sucesso": True, "id_entrega": id_entrega, "enviada_doeja": enviada}
        if not enviada:
            resposta["aviso"] = f"Entrega registrada, mas não foi enviada ao DoeJá: {mensagem}"
        return jsonify(resposta), 201
    except Exception as e:
        conn.rollback()
        return jsonify({"sucesso": False, "mensagem": str(e)}), 400
    finally:
        conn.close()


@app.route("/api/entregas/<int:id_entrega>/reenviar", methods=["POST"])
@login_required
def api_entrega_reenviar(id_entrega):
    conn = get_db()
    row = conn.execute(
        "SELECT status_envio FROM entregas WHERE id_entrega = ?", (id_entrega,)
    ).fetchone()
    conn.close()
    if not row:
        return jsonify({"sucesso": False, "mensagem": "Entrega não encontrada."}), 404
    if row["status_envio"] not in ("PENDENTE", "FALHA"):
        return jsonify({"sucesso": False, "mensagem": "Esta entrega não está pendente de envio."}), 400

    enviada, mensagem = integracao.enviar_entrega(id_entrega)
    return jsonify({"sucesso": enviada, "mensagem": mensagem}), (200 if enviada else 502)


# ----------------------------------------------------------------------------
# API - INTEGRAÇÃO (chamada pelo DoeJá; autenticada por token, não por sessão)
# ----------------------------------------------------------------------------
@app.route("/api/integracao/entregas/<int:id_entrega>/status", methods=["POST"])
def api_integracao_status(id_entrega):
    if not integracao.token_valido():
        return jsonify({"sucesso": False, "mensagem": "Token de integração inválido."}), 401
    dados = request.get_json(silent=True) or {}
    codigo, corpo = integracao.aplicar_status(id_entrega, dados)
    return jsonify(corpo), codigo


# ----------------------------------------------------------------------------
# API - Auxiliares (combos)
# ----------------------------------------------------------------------------
@app.route("/api/tipos-doacao")
@login_required
def api_tipos_doacao():
    return jsonify(TIPOS_DOACAO)


@app.route("/api/itens-disponiveis")
@login_required
def api_itens_disponiveis():
    conn = get_db()
    rows = conn.execute(
        """SELECT i.id_item, i.categoria, i.descricao, i.estado, e.quantidade_disponivel
           FROM itens i JOIN estoque e ON e.id_item = i.id_item
           WHERE e.quantidade_disponivel > 0
           ORDER BY i.categoria, i.descricao"""
    ).fetchall()
    conn.close()
    return jsonify(dict_rows(rows))


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)