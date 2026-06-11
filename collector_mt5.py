from datetime import datetime, timedelta
from pathlib import Path
import MetaTrader5 as mt5
from src.db import init_db, get_conn
from src.alerts import processar_alertas_pendentes, checar_alertas_inteligentes
from src.service import update_service

try:
    from config.contas import CONTAS_MT5
except Exception:
    CONTAS_MT5 = []


def money(conta, valor):
    return round(float(valor) * float(conta.get("money_multiplier", 1) or 1), 2)


def log(tipo, mensagem):
    Path("logs").mkdir(exist_ok=True)
    texto = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [{tipo}] {mensagem}"
    print(texto)
    with open("logs/collector_mt5.log", "a", encoding="utf-8") as f:
        f.write(texto + "\n")
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO collector_logs (data_hora, tipo, mensagem) VALUES (?, ?, ?)", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), tipo, mensagem))
    conn.commit(); conn.close()


def carregar_contas_mt5():
    if CONTAS_MT5:
        return CONTAS_MT5
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT * FROM accounts WHERE plataforma = 'MT5' AND ativa = 1 ORDER BY user_id, corretora")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return [{
        "user_id": r["user_id"], "account_id": r["account_id"], "corretora": r["corretora"],
        "plataforma": r["plataforma"], "apelido": r["apelido"], "money_multiplier": r["money_multiplier"] or 1,
        "terminal_path": r["terminal_path"], "login": r["login"], "password": r["senha"], "server": r["servidor"],
    } for r in rows]


def identificar_robo(conta, magic, comment=""):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT nome FROM robots WHERE user_id = ? AND magic = ?", (conta["user_id"], str(magic)))
    row = cur.fetchone(); conn.close()
    if row: return row["nome"]
    if str(magic) == "0": return "Manual"
    c = (comment or "").lower()
    if "bd" in c: return "BD-FX"
    if "btc" in c: return "Sergula BTC"
    if "xau" in c or "gold" in c: return "Sergula XAU"
    return "Não identificado"


def deal_type(t): return {0:"BUY",1:"SELL",2:"BALANCE",3:"CREDIT",4:"CHARGE",5:"CORRECTION",6:"BONUS",7:"COMMISSION"}.get(t, str(t))
def pos_type(t): return "BUY" if t == 0 else "SELL" if t == 1 else str(t)


def conectar(conta):
    if not conta.get("terminal_path"):
        log("ERRO", f"Conta sem terminal_path: {conta['account_id']}")
        return False
    kwargs = {"path": conta["terminal_path"]}
    if conta.get("login") and conta.get("password") and conta.get("server"):
        try:
            kwargs["login"] = int(conta["login"]); kwargs["password"] = conta["password"]; kwargs["server"] = conta["server"]
        except Exception:
            pass
    if not mt5.initialize(**kwargs):
        log("ERRO", f"Falha ao conectar {conta['account_id']}: {mt5.last_error()}")
        return False
    return True


def coletar(conta, dias=30):
    if not conectar(conta): return
    info = mt5.account_info()
    if info is None:
        log("ERRO", f"Sem account_info: {conta['account_id']}"); return

    conn = get_conn(); cur = conn.cursor()
    cur.execute("""
        INSERT INTO accounts (account_id, user_id, corretora, plataforma, apelido, moeda, tipo_conta, money_multiplier, terminal_path, login, senha, servidor, ativa)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        ON CONFLICT(account_id) DO UPDATE SET moeda=excluded.moeda, money_multiplier=excluded.money_multiplier, terminal_path=excluded.terminal_path,
        login=excluded.login, servidor=excluded.servidor, ativa=1
    """, (conta["account_id"], conta["user_id"], conta["corretora"], "MT5", conta["apelido"], info.currency,
          "CENT" if float(conta.get("money_multiplier", 1)) == 0.01 else "NORMAL", conta.get("money_multiplier", 1),
          conta.get("terminal_path",""), str(conta.get("login","")), str(conta.get("password","")), str(conta.get("server",""))))

    cur.execute("""
        INSERT INTO snapshots (account_id, user_id, data_hora, balance, equity, profit_aberto, margem, margem_livre)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (conta["account_id"], conta["user_id"], datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
          money(conta, info.balance), money(conta, info.equity), money(conta, info.profit), money(conta, info.margin), money(conta, info.margin_free)))

    cur.execute("DELETE FROM open_positions WHERE account_id = ?", (conta["account_id"],))
    positions = mt5.positions_get()
    if positions:
        for pos in positions:
            cur.execute("""
                INSERT OR REPLACE INTO open_positions (position_id, ticket, account_id, user_id, corretora, plataforma, data_abertura, ativo, tipo,
                lote, preco_abertura, preco_atual, sl, tp, lucro, swap, magic, robo, comentario, atualizado_em)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (str(pos.identifier), str(pos.ticket), conta["account_id"], conta["user_id"], conta["corretora"], "MT5",
                  datetime.fromtimestamp(pos.time).strftime("%Y-%m-%d %H:%M:%S"), pos.symbol, pos_type(pos.type),
                  float(pos.volume), float(pos.price_open), float(pos.price_current), float(pos.sl), float(pos.tp),
                  money(conta, pos.profit), money(conta, pos.swap), str(pos.magic), identificar_robo(conta, str(pos.magic), pos.comment),
                  pos.comment, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    deals = mt5.history_deals_get(datetime.now() - timedelta(days=dias), datetime.now() + timedelta(days=1))
    total = 0
    if deals:
        for deal in deals:
            total += 1
            if deal.type in (0,1):
                cur.execute("""
                    INSERT OR IGNORE INTO trades (ticket, account_id, user_id, corretora, plataforma, data_fechamento, ativo, tipo, lote, preco, lucro, swap, comissao, magic, robo, comentario)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (str(deal.ticket), conta["account_id"], conta["user_id"], conta["corretora"], "MT5",
                      datetime.fromtimestamp(deal.time).strftime("%Y-%m-%d %H:%M:%S"), deal.symbol, deal_type(deal.type),
                      float(deal.volume), float(deal.price), money(conta, deal.profit), money(conta, deal.swap), money(conta, deal.commission),
                      str(deal.magic), identificar_robo(conta, str(deal.magic), deal.comment), deal.comment))
            elif deal.type in (2,3,4,5,6,7):
                cur.execute("""
                    INSERT OR IGNORE INTO balance_operations (ticket, account_id, user_id, corretora, plataforma, data_operacao, tipo, valor, comentario)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (str(deal.ticket), conta["account_id"], conta["user_id"], conta["corretora"], "MT5",
                      datetime.fromtimestamp(deal.time).strftime("%Y-%m-%d %H:%M:%S"), deal_type(deal.type), money(conta, deal.profit), deal.comment))
    conn.commit(); conn.close()
    log("OK", f"{conta['account_id']} atualizado. Deals: {total}. Posições: {len(positions) if positions else 0}")


def main():
    init_db()
    try:
        conn = get_conn(); cur = conn.cursor()
        cur.execute("SELECT valor FROM settings WHERE chave = 'dias_historico_mt5'")
        row = cur.fetchone(); conn.close()
        dias = int(row["valor"]) if row else 30
        contas = carregar_contas_mt5()
        if not contas:
            log("ERRO", "Nenhuma conta MT5 configurada."); update_service("collector_mt5", "ERRO", "Nenhuma conta MT5 configurada"); return
        for i, conta in enumerate(contas):
            try: coletar(conta, dias)
            except Exception as e: log("ERRO", f"{conta.get('account_id','?')}: {e}")
            if i < len(contas) - 1: mt5.shutdown()
        mt5.shutdown()
        checar_alertas_inteligentes(); processar_alertas_pendentes()
        update_service("collector_mt5", "OK")
        log("OK", "Coleta MT5 finalizada")
    except Exception as e:
        update_service("collector_mt5", "ERRO", str(e))
        raise


if __name__ == "__main__":
    main()
