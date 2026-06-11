from src.db import get_conn, read_df


def seed_robots():
    conn = get_conn(); cur = conn.cursor()
    robos = [
        ("gabriel", "0", "Manual", "Manual", "", ""),
        ("gabriel", "1001", "BD-FX", "Forex", "", ""),
        ("gabriel", "1002", "Sergula BTC", "Cripto", "BTCUSD", ""),
        ("gabriel", "1003", "Sergula XAU", "Ouro", "XAUUSD", ""),
    ]
    cur.executemany("""INSERT OR IGNORE INTO robots (user_id, magic, nome, categoria, ativo_padrao, observacao)
        VALUES (?, ?, ?, ?, ?, ?)""", robos)
    conn.commit(); conn.close()


def listar_robos(user_id):
    return read_df("SELECT * FROM robots WHERE user_id = ? ORDER BY nome", (user_id,))


def salvar_robo(user_id, magic, nome, categoria, ativo_padrao, observacao):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("""INSERT INTO robots (user_id, magic, nome, categoria, ativo_padrao, observacao)
        VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(user_id, magic) DO UPDATE SET nome=excluded.nome,
        categoria=excluded.categoria, ativo_padrao=excluded.ativo_padrao, observacao=excluded.observacao""",
        (user_id, str(magic), nome, categoria, ativo_padrao, observacao))
    conn.commit(); conn.close()
