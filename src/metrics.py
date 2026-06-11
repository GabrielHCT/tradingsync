import pandas as pd


def converter_data_mista(serie):
    """
    Converte datas vindas do MT5 e MT4.

    MT5 costuma vir assim:
    2026-06-11 02:54:47

    MT4 costuma vir assim:
    2026.06.11 06:00:26
    """

    return pd.to_datetime(
        serie,
        format="mixed",
        errors="coerce",
    )


def preparar_resultado(df):
    if df.empty:
        return df

    df = df.copy()

    for col in ["lucro", "swap", "comissao"]:
        if col not in df.columns:
            df[col] = 0

        df[col] = pd.to_numeric(
            df[col],
            errors="coerce",
        ).fillna(0)

    df["resultado"] = df["lucro"] + df["swap"] + df["comissao"]

    if "data_fechamento" in df.columns:
        df["data_fechamento"] = converter_data_mista(
            df["data_fechamento"]
        )

        df = df.dropna(subset=["data_fechamento"])

    return df


def calcular_metricas(df):
    if df.empty:
        return {
            "lucro_total": 0,
            "qtd_trades": 0,
            "win_rate": 0,
            "profit_factor": 0,
            "payoff": 0,
            "media_trade": 0,
            "expectancia": 0,
            "drawdown": 0,
            "average_win": 0,
            "average_loss": 0,
            "largest_win": 0,
            "largest_loss": 0,
            "max_consecutive_wins": 0,
            "max_consecutive_losses": 0,
            "recovery_factor": 0,
        }

    df = df.copy()

    if "resultado" not in df.columns:
        df = preparar_resultado(df)

    ganhos = df[df["resultado"] > 0]["resultado"]
    perdas = df[df["resultado"] < 0]["resultado"]

    lucro_total = df["resultado"].sum()
    qtd_trades = len(df)

    win_rate = (len(ganhos) / qtd_trades) * 100 if qtd_trades else 0

    total_ganhos = ganhos.sum()
    total_perdas = abs(perdas.sum())

    profit_factor = total_ganhos / total_perdas if total_perdas > 0 else 0

    average_win = ganhos.mean() if len(ganhos) else 0
    average_loss = abs(perdas.mean()) if len(perdas) else 0

    payoff = average_win / average_loss if average_loss > 0 else 0

    media_trade = df["resultado"].mean() if qtd_trades else 0

    taxa_win = win_rate / 100

    expectancia = (taxa_win * average_win) - ((1 - taxa_win) * average_loss)

    if "data_fechamento" in df.columns:
        df["data_fechamento"] = converter_data_mista(df["data_fechamento"])
        ordenado = df.dropna(subset=["data_fechamento"]).sort_values("data_fechamento").copy()
    else:
        ordenado = df.copy()

    curva = ordenado["resultado"].cumsum()
    pico = curva.cummax()
    dd = curva - pico

    drawdown = dd.min() if not dd.empty else 0

    largest_win = ganhos.max() if len(ganhos) else 0
    largest_loss = perdas.min() if len(perdas) else 0

    max_wins = 0
    max_losses = 0
    wins_seq = 0
    losses_seq = 0

    for valor in ordenado["resultado"]:
        if valor > 0:
            wins_seq += 1
            losses_seq = 0

        elif valor < 0:
            losses_seq += 1
            wins_seq = 0

        else:
            wins_seq = 0
            losses_seq = 0

        max_wins = max(max_wins, wins_seq)
        max_losses = max(max_losses, losses_seq)

    recovery_factor = lucro_total / abs(drawdown) if drawdown < 0 else 0

    return {
        "lucro_total": lucro_total,
        "qtd_trades": qtd_trades,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "payoff": payoff,
        "media_trade": media_trade,
        "expectancia": expectancia,
        "drawdown": drawdown,
        "average_win": average_win,
        "average_loss": average_loss,
        "largest_win": largest_win,
        "largest_loss": largest_loss,
        "max_consecutive_wins": max_wins,
        "max_consecutive_losses": max_losses,
        "recovery_factor": recovery_factor,
    }


def preparar_drawdown_snapshots(df_snap):
    if df_snap.empty:
        return df_snap

    df = df_snap.copy()

    df["data_hora"] = converter_data_mista(
        df["data_hora"]
    )

    df = df.dropna(subset=["data_hora"])

    for col in ["balance", "equity"]:
        if col not in df.columns:
            df[col] = 0

        df[col] = pd.to_numeric(
            df[col],
            errors="coerce",
        ).fillna(0)

    curva = (
        df.groupby("data_hora")[["balance", "equity"]]
        .sum()
        .reset_index()
        .sort_values("data_hora")
    )

    curva["pico_equity"] = curva["equity"].cummax()

    curva["drawdown_abs"] = curva["equity"] - curva["pico_equity"]

    curva["drawdown_pct"] = curva.apply(
        lambda r: (r["drawdown_abs"] / r["pico_equity"]) * 100
        if r["pico_equity"]
        else 0,
        axis=1,
    )

    return curva