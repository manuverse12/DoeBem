"""
DoeBem - Módulo de acesso ao banco de dados
--------------------------------------------
Centraliza a conexão com o SQLite e funções auxiliares
usadas pelas rotas do app.py.
"""

import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "doebem.db")


def get_db():
    """Abre uma nova conexão com o banco, com linhas acessíveis por nome de coluna."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def dict_rows(rows):
    """Converte uma lista de sqlite3.Row em uma lista de dicionários (serializável em JSON)."""
    return [dict(r) for r in rows]