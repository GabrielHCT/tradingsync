import os
import sqlite3
from pathlib import Path
import bcrypt

DB_PATH = Path("data/trading.db")


def get_conn():
    # Produção atual usa SQLite. PostgreSQL fica preparado no docker-compose,
    # mas a camada de app atual continua em sqlite3 para manter compatibilidade.
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def check_password(password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def _column_exists(cur, table: str, column: str) -> bool:
    cur.execute(f"PRAGMA table_info({table})")
    return any(row["name"] == column for row in cur.fetchall())


def _safe_add_column(cur, table: str, column: str, definition: str):
    if not _column_exists(cur, table, column):
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            nome TEXT NOT NULL,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT DEFAULT '',
            admin INTEGER DEFAULT 0,
            ativo INTEGER DEFAULT 1,
            publico INTEGER DEFAULT 0,
            public_slug TEXT DEFAULT '',
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            account_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            corretora TEXT NOT NULL,
            plataforma TEXT NOT NULL,
            apelido TEXT NOT NULL,
            moeda TEXT DEFAULT 'USD',
            tipo_conta TEXT DEFAULT 'NORMAL',
            money_multiplier REAL DEFAULT 1,
            terminal_path TEXT DEFAULT '',
            login TEXT DEFAULT '',
            senha TEXT DEFAULT '',
            servidor TEXT DEFAULT '',
            ativa INTEGER DEFAULT 1,
            publico INTEGER DEFAULT 0,
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            data_hora TEXT NOT NULL,
            balance REAL DEFAULT 0,
            equity REAL DEFAULT 0,
            profit_aberto REAL DEFAULT 0,
            margem REAL DEFAULT 0,
            margem_livre REAL DEFAULT 0
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket TEXT NOT NULL,
            account_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            corretora TEXT NOT NULL,
            plataforma TEXT NOT NULL,
            data_fechamento TEXT NOT NULL,
            ativo TEXT NOT NULL,
            tipo TEXT NOT NULL,
            lote REAL DEFAULT 0,
            preco REAL DEFAULT 0,
            lucro REAL DEFAULT 0,
            swap REAL DEFAULT 0,
            comissao REAL DEFAULT 0,
            magic TEXT DEFAULT '',
            robo TEXT DEFAULT '',
            comentario TEXT DEFAULT '',
            UNIQUE(ticket, account_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS open_positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            position_id TEXT NOT NULL,
            ticket TEXT DEFAULT '',
            account_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            corretora TEXT NOT NULL,
            plataforma TEXT NOT NULL,
            data_abertura TEXT DEFAULT '',
            ativo TEXT NOT NULL,
            tipo TEXT NOT NULL,
            lote REAL DEFAULT 0,
            preco_abertura REAL DEFAULT 0,
            preco_atual REAL DEFAULT 0,
            sl REAL DEFAULT 0,
            tp REAL DEFAULT 0,
            lucro REAL DEFAULT 0,
            swap REAL DEFAULT 0,
            magic TEXT DEFAULT '',
            robo TEXT DEFAULT '',
            comentario TEXT DEFAULT '',
            atualizado_em TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(position_id, account_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS balance_operations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket TEXT NOT NULL,
            account_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            corretora TEXT NOT NULL,
            plataforma TEXT NOT NULL,
            data_operacao TEXT NOT NULL,
            tipo TEXT DEFAULT '',
            valor REAL DEFAULT 0,
            comentario TEXT DEFAULT '',
            UNIQUE(ticket, account_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS robots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            magic TEXT NOT NULL,
            nome TEXT NOT NULL,
            categoria TEXT DEFAULT '',
            ativo_padrao TEXT DEFAULT '',
            observacao TEXT DEFAULT '',
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, magic)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS assets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            simbolo TEXT NOT NULL UNIQUE,
            nome TEXT DEFAULT '',
            categoria TEXT DEFAULT '',
            observacao TEXT DEFAULT '',
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            chave TEXT PRIMARY KEY,
            valor TEXT DEFAULT '',
            descricao TEXT DEFAULT '',
            atualizado_em TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS collector_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_hora TEXT DEFAULT CURRENT_TIMESTAMP,
            tipo TEXT DEFAULT '',
            mensagem TEXT DEFAULT ''
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT DEFAULT '',
            tipo TEXT DEFAULT '',
            mensagem TEXT DEFAULT '',
            enviado INTEGER DEFAULT 0,
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS service_status (
            service_name TEXT PRIMARY KEY,
            status TEXT DEFAULT '',
            last_run TEXT DEFAULT '',
            last_success TEXT DEFAULT '',
            last_error TEXT DEFAULT '',
            heartbeat TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    for col, definition in {
        "password_hash": "TEXT DEFAULT ''",
        "ativo": "INTEGER DEFAULT 1",
        "publico": "INTEGER DEFAULT 0",
        "public_slug": "TEXT DEFAULT ''",
        "criado_em": "TEXT DEFAULT CURRENT_TIMESTAMP",
    }.items():
        _safe_add_column(cur, "users", col, definition)

    for col, definition in {
        "tipo_conta": "TEXT DEFAULT 'NORMAL'",
        "money_multiplier": "REAL DEFAULT 1",
        "terminal_path": "TEXT DEFAULT ''",
        "login": "TEXT DEFAULT ''",
        "senha": "TEXT DEFAULT ''",
        "servidor": "TEXT DEFAULT ''",
        "publico": "INTEGER DEFAULT 0",
        "criado_em": "TEXT DEFAULT CURRENT_TIMESTAMP",
    }.items():
        _safe_add_column(cur, "accounts", col, definition)

    cur.execute("SELECT COUNT(*) AS total FROM users")
    if cur.fetchone()["total"] == 0:
        cur.execute(
            """
            INSERT INTO users (
                user_id, nome, username, password_hash, admin, ativo, publico, public_slug
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("gabriel", "Gabriel", "gabriel", hash_password("123456"), 1, 1, 1, "gabriel"),
        )

    cur.execute("SELECT user_id FROM users WHERE password_hash = '' OR password_hash IS NULL")
    for row in cur.fetchall():
        cur.execute("UPDATE users SET password_hash = ? WHERE user_id = ?", (hash_password("123456"), row["user_id"]))

    default_settings = [
        ("moeda_padrao", "USD", "Moeda base do sistema"),
        ("dias_historico_mt5", "30", "Dias de histórico coletados do MT5"),
        ("timezone", "America/Sao_Paulo", "Fuso horário principal"),
        ("autorefresh_segundos", "30", "Intervalo de atualização automática do dashboard"),
        ("telegram_bot_token", "", "Token do bot Telegram"),
        ("telegram_chat_id", "", "Chat ID para receber alertas"),
        ("alerta_drawdown_pct", "10", "Alerta quando drawdown percentual superar este valor"),
        ("alerta_profit_aberto_negativo", "0", "Alerta quando lucro aberto ficar abaixo deste valor"),
        ("alerta_sem_coleta_minutos", "10", "Alerta se collector ficar sem rodar por X minutos"),
        ("alerta_equity_minimo", "0", "Alerta se equity consolidado cair abaixo deste valor"),
        ("public_pages_enabled", "1", "Habilita páginas públicas"),
        ("api_enabled", "1", "Habilita API local"),
        ("api_token", "troque-este-token", "Token simples para proteger API"),
    ]
    cur.executemany("INSERT OR IGNORE INTO settings (chave, valor, descricao) VALUES (?, ?, ?)", default_settings)

    conn.commit()
    conn.close()


def read_df(sql, params=()):
    import pandas as pd
    conn = get_conn()
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df
