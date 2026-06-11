from src.db import read_df


def latest_snapshots(user_id):
    return read_df("""
        SELECT s.*
        FROM snapshots s
        INNER JOIN (
            SELECT account_id, MAX(data_hora) AS max_dt
            FROM snapshots
            WHERE user_id = ?
            GROUP BY account_id
        ) x ON s.account_id = x.account_id AND s.data_hora = x.max_dt
        WHERE s.user_id = ?
    """, (user_id, user_id))


def snapshots(user_id):
    return read_df("SELECT * FROM snapshots WHERE user_id = ? ORDER BY data_hora", (user_id,))


def trades(user_id):
    return read_df("SELECT * FROM trades WHERE user_id = ? ORDER BY data_fechamento DESC", (user_id,))


def accounts(user_id):
    return read_df("SELECT * FROM accounts WHERE user_id = ? ORDER BY corretora, plataforma", (user_id,))


def open_positions(user_id):
    return read_df("SELECT * FROM open_positions WHERE user_id = ? ORDER BY atualizado_em DESC, lucro DESC", (user_id,))


def balance_operations(user_id):
    return read_df("SELECT * FROM balance_operations WHERE user_id = ? ORDER BY data_operacao DESC", (user_id,))


def settings_dict():
    df = read_df("SELECT chave, valor FROM settings")
    if df.empty:
        return {}
    return dict(zip(df["chave"], df["valor"]))


def public_user_by_slug(slug):
    return read_df("SELECT user_id, nome, username, public_slug FROM users WHERE publico = 1 AND public_slug = ? AND ativo = 1", (slug,))


def ranking_usuarios():
    return read_df("""
        WITH latest AS (
            SELECT s.*
            FROM snapshots s
            INNER JOIN (
                SELECT account_id, MAX(data_hora) AS max_dt
                FROM snapshots
                GROUP BY account_id
            ) x ON s.account_id = x.account_id AND s.data_hora = x.max_dt
        ),
        trade_result AS (
            SELECT user_id, SUM(lucro + swap + comissao) AS lucro_fechado, COUNT(*) AS trades
            FROM trades
            GROUP BY user_id
        )
        SELECT
            u.user_id, u.nome,
            COALESCE(SUM(l.equity), 0) AS equity,
            COALESCE(SUM(l.balance), 0) AS balance,
            COALESCE(SUM(l.profit_aberto), 0) AS profit_aberto,
            COALESCE(t.lucro_fechado, 0) AS lucro_fechado,
            COALESCE(t.trades, 0) AS trades
        FROM users u
        LEFT JOIN latest l ON u.user_id = l.user_id
        LEFT JOIN trade_result t ON u.user_id = t.user_id
        WHERE u.ativo = 1
        GROUP BY u.user_id, u.nome, t.lucro_fechado, t.trades
        ORDER BY lucro_fechado DESC
    """)


def service_status():
    return read_df("SELECT * FROM service_status ORDER BY service_name")
