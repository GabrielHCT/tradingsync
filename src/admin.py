import re
from src.db import get_conn, read_df, hash_password


def slugify(texto: str) -> str:
    texto = (texto or "").strip().lower()
    texto = re.sub(r"[^a-z0-9]+", "_", texto)
    return texto.strip("_") or "item"


def listar_usuarios():
    return read_df("SELECT user_id, nome, username, admin, ativo, publico, public_slug, criado_em FROM users ORDER BY nome")


def salvar_usuario(user_id, nome, username, senha, admin, ativo, publico=0, public_slug=""):
    user_id = slugify(user_id or username or nome)
    public_slug = slugify(public_slug or user_id)
    conn = get_conn(); cur = conn.cursor()
    if senha:
        cur.execute("""
            INSERT INTO users (user_id, nome, username, password_hash, admin, ativo, publico, public_slug)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET nome=excluded.nome, username=excluded.username,
            password_hash=excluded.password_hash, admin=excluded.admin, ativo=excluded.ativo,
            publico=excluded.publico, public_slug=excluded.public_slug
        """, (user_id, nome, username, hash_password(senha), int(admin), int(ativo), int(publico), public_slug))
    else:
        cur.execute("""
            INSERT INTO users (user_id, nome, username, admin, ativo, publico, public_slug)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET nome=excluded.nome, username=excluded.username,
            admin=excluded.admin, ativo=excluded.ativo, publico=excluded.publico, public_slug=excluded.public_slug
        """, (user_id, nome, username, int(admin), int(ativo), int(publico), public_slug))
    conn.commit(); conn.close()


def listar_contas():
    return read_df("""SELECT account_id, user_id, corretora, plataforma, apelido, moeda, tipo_conta,
               money_multiplier, terminal_path, login, servidor, ativa, publico, criado_em
        FROM accounts ORDER BY user_id, corretora, plataforma, apelido""")


def salvar_conta(account_id, user_id, corretora, plataforma, apelido, moeda, tipo_conta, money_multiplier, terminal_path, login, senha, servidor, ativa, publico=0):
    account_id = slugify(account_id or f"{user_id}_{corretora}_{plataforma}_{apelido}")
    conn = get_conn(); cur = conn.cursor()
    if senha:
        cur.execute("""
            INSERT INTO accounts (account_id, user_id, corretora, plataforma, apelido, moeda, tipo_conta,
                money_multiplier, terminal_path, login, senha, servidor, ativa, publico)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(account_id) DO UPDATE SET user_id=excluded.user_id, corretora=excluded.corretora,
            plataforma=excluded.plataforma, apelido=excluded.apelido, moeda=excluded.moeda,
            tipo_conta=excluded.tipo_conta, money_multiplier=excluded.money_multiplier,
            terminal_path=excluded.terminal_path, login=excluded.login, senha=excluded.senha,
            servidor=excluded.servidor, ativa=excluded.ativa, publico=excluded.publico
        """, (account_id, user_id, corretora, plataforma, apelido, moeda, tipo_conta, float(money_multiplier), terminal_path, login, senha, servidor, int(ativa), int(publico)))
    else:
        cur.execute("""
            INSERT INTO accounts (account_id, user_id, corretora, plataforma, apelido, moeda, tipo_conta,
                money_multiplier, terminal_path, login, servidor, ativa, publico)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(account_id) DO UPDATE SET user_id=excluded.user_id, corretora=excluded.corretora,
            plataforma=excluded.plataforma, apelido=excluded.apelido, moeda=excluded.moeda,
            tipo_conta=excluded.tipo_conta, money_multiplier=excluded.money_multiplier,
            terminal_path=excluded.terminal_path, login=excluded.login,
            servidor=excluded.servidor, ativa=excluded.ativa, publico=excluded.publico
        """, (account_id, user_id, corretora, plataforma, apelido, moeda, tipo_conta, float(money_multiplier), terminal_path, login, servidor, int(ativa), int(publico)))
    conn.commit(); conn.close()


def listar_robos_admin(): return read_df("SELECT * FROM robots ORDER BY user_id, nome")
def listar_ativos(): return read_df("SELECT * FROM assets ORDER BY categoria, simbolo")
def listar_configuracoes(): return read_df("SELECT * FROM settings ORDER BY chave")
def listar_status_coletores(): return read_df("SELECT * FROM collector_logs ORDER BY data_hora DESC LIMIT 300")
def listar_alertas(): return read_df("SELECT * FROM alerts ORDER BY criado_em DESC LIMIT 300")


def salvar_robo_admin(user_id, magic, nome, categoria, ativo_padrao, observacao):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("""INSERT INTO robots (user_id, magic, nome, categoria, ativo_padrao, observacao)
        VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(user_id, magic) DO UPDATE SET nome=excluded.nome,
        categoria=excluded.categoria, ativo_padrao=excluded.ativo_padrao, observacao=excluded.observacao""",
        (user_id, str(magic), nome, categoria, ativo_padrao, observacao))
    conn.commit(); conn.close()


def salvar_ativo(simbolo, nome, categoria, observacao):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("""INSERT INTO assets (simbolo, nome, categoria, observacao) VALUES (?, ?, ?, ?)
        ON CONFLICT(simbolo) DO UPDATE SET nome=excluded.nome, categoria=excluded.categoria, observacao=excluded.observacao""",
        (simbolo.upper().strip(), nome, categoria, observacao))
    conn.commit(); conn.close()


def salvar_configuracao(chave, valor, descricao):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("""INSERT INTO settings (chave, valor, descricao, atualizado_em) VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor, descricao=excluded.descricao, atualizado_em=CURRENT_TIMESTAMP""",
        (chave, valor, descricao))
    conn.commit(); conn.close()
