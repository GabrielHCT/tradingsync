from fastapi import FastAPI, Header, HTTPException
from src.db import init_db, read_df
from src.queries import settings_dict

app = FastAPI(title="TradingSync API")


def check_token(x_api_token: str | None):
    cfg = settings_dict()
    if cfg.get("api_enabled", "1") != "1":
        raise HTTPException(status_code=403, detail="API disabled")
    token = cfg.get("api_token", "")
    if token and x_api_token != token:
        raise HTTPException(status_code=401, detail="Invalid token")


@app.on_event("startup")
def startup():
    init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/ranking")
def ranking(x_api_token: str | None = Header(default=None)):
    check_token(x_api_token)
    df = read_df("""
        SELECT u.user_id, u.nome, COALESCE(SUM(t.lucro + t.swap + t.comissao), 0) AS lucro_fechado, COUNT(t.id) AS trades
        FROM users u
        LEFT JOIN trades t ON u.user_id = t.user_id
        WHERE u.ativo = 1
        GROUP BY u.user_id, u.nome
        ORDER BY lucro_fechado DESC
    """)
    return df.to_dict(orient="records")


@app.get("/api/users/{user_id}/summary")
def user_summary(user_id: str, x_api_token: str | None = Header(default=None)):
    check_token(x_api_token)
    df = read_df("""
        WITH latest AS (
            SELECT s.*
            FROM snapshots s
            INNER JOIN (
                SELECT account_id, MAX(data_hora) AS max_dt
                FROM snapshots
                WHERE user_id = ?
                GROUP BY account_id
            ) x ON s.account_id = x.account_id AND s.data_hora = x.max_dt
        ),
        tr AS (
            SELECT user_id, SUM(lucro + swap + comissao) AS lucro_fechado, COUNT(*) AS trades
            FROM trades
            WHERE user_id = ?
            GROUP BY user_id
        )
        SELECT COALESCE(SUM(l.equity),0) AS equity, COALESCE(SUM(l.balance),0) AS balance,
               COALESCE(SUM(l.profit_aberto),0) AS profit_aberto,
               COALESCE(MAX(tr.lucro_fechado),0) AS lucro_fechado,
               COALESCE(MAX(tr.trades),0) AS trades
        FROM latest l
        LEFT JOIN tr ON tr.user_id = l.user_id
    """, (user_id, user_id))
    return df.to_dict(orient="records")[0] if not df.empty else {}


@app.get("/api/users/{user_id}/trades")
def user_trades(user_id: str, limit: int = 100, x_api_token: str | None = Header(default=None)):
    check_token(x_api_token)
    df = read_df("SELECT * FROM trades WHERE user_id = ? ORDER BY data_fechamento DESC LIMIT ?", (user_id, limit))
    return df.to_dict(orient="records")


@app.get("/api/users/{user_id}/positions")
def user_positions(user_id: str, x_api_token: str | None = Header(default=None)):
    check_token(x_api_token)
    df = read_df("SELECT * FROM open_positions WHERE user_id = ? ORDER BY lucro DESC", (user_id,))
    return df.to_dict(orient="records")


@app.get("/api/service-status")
def service_status(x_api_token: str | None = Header(default=None)):
    check_token(x_api_token)
    df = read_df("SELECT * FROM service_status ORDER BY service_name")
    return df.to_dict(orient="records")
