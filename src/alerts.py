from datetime import datetime, timedelta
import requests
from src.db import get_conn, read_df
from src.metrics import preparar_drawdown_snapshots


def settings_dict():
    df = read_df("SELECT chave, valor FROM settings")
    if df.empty:
        return {}
    return dict(zip(df["chave"], df["valor"]))


def criar_alerta(user_id: str, tipo: str, mensagem: str):
    conn = get_conn(); cur = conn.cursor()
    # evita spam bruto de alertas idênticos nos últimos 10 minutos
    cur.execute("""
        SELECT COUNT(*) AS total
        FROM alerts
        WHERE user_id = ? AND tipo = ? AND mensagem = ?
        AND datetime(criado_em) >= datetime('now', '-10 minutes')
    """, (user_id, tipo, mensagem))
    if cur.fetchone()["total"] == 0:
        cur.execute("INSERT INTO alerts (user_id, tipo, mensagem, enviado) VALUES (?, ?, ?, 0)", (user_id, tipo, mensagem))
    conn.commit(); conn.close()


def enviar_telegram(mensagem: str) -> bool:
    cfg = settings_dict()
    token = cfg.get("telegram_bot_token", "")
    chat_id = cfg.get("telegram_chat_id", "")
    if not token or not chat_id:
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        r = requests.post(url, json={"chat_id": chat_id, "text": mensagem}, timeout=10)
        return r.ok
    except Exception:
        return False


def processar_alertas_pendentes():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT * FROM alerts WHERE enviado = 0 ORDER BY criado_em ASC LIMIT 30")
    rows = cur.fetchall()
    enviados = 0
    for row in rows:
        ok = enviar_telegram(f"[TradingSync] {row['tipo']}\n{row['mensagem']}")
        if ok:
            cur.execute("UPDATE alerts SET enviado = 1 WHERE id = ?", (row["id"],))
            enviados += 1
    conn.commit(); conn.close()
    return enviados


def checar_alertas_inteligentes():
    cfg = settings_dict()

    try: alerta_dd = abs(float(cfg.get("alerta_drawdown_pct", "10")))
    except Exception: alerta_dd = 10
    try: alerta_profit = float(cfg.get("alerta_profit_aberto_negativo", "0"))
    except Exception: alerta_profit = 0
    try: equity_min = float(cfg.get("alerta_equity_minimo", "0"))
    except Exception: equity_min = 0
    try: sem_coleta_min = int(cfg.get("alerta_sem_coleta_minutos", "10"))
    except Exception: sem_coleta_min = 10

    latest = read_df("""
        SELECT s.*
        FROM snapshots s
        INNER JOIN (
            SELECT account_id, MAX(data_hora) AS max_dt
            FROM snapshots
            GROUP BY account_id
        ) x ON s.account_id = x.account_id AND s.data_hora = x.max_dt
    """)

    for _, row in latest.iterrows():
        if float(row["profit_aberto"]) < alerta_profit:
            criar_alerta(row["user_id"], "Lucro aberto crítico", f"{row['account_id']} profit aberto ${row['profit_aberto']:.2f}")

        if equity_min > 0 and float(row["equity"]) < equity_min:
            criar_alerta(row["user_id"], "Equity abaixo do mínimo", f"{row['account_id']} equity ${row['equity']:.2f}")

    snaps = read_df("SELECT * FROM snapshots ORDER BY data_hora")
    if not snaps.empty:
        for user_id, group in snaps.groupby("user_id"):
            curva = preparar_drawdown_snapshots(group)
            if not curva.empty:
                min_dd = curva["drawdown_pct"].min()
                if min_dd <= -alerta_dd:
                    criar_alerta(user_id, "Drawdown crítico", f"Drawdown atual/histórico atingiu {min_dd:.2f}%")

    status = read_df("SELECT * FROM service_status")
    for _, row in status.iterrows():
        heartbeat = row.get("heartbeat") or row.get("last_run") or ""
        if not heartbeat:
            continue
        try:
            hb = datetime.strptime(heartbeat[:19], "%Y-%m-%d %H:%M:%S")
            if datetime.now() - hb > timedelta(minutes=sem_coleta_min):
                criar_alerta("", "Serviço sem heartbeat", f"{row['service_name']} sem atualizar desde {heartbeat}")
        except Exception:
            pass
