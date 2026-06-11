import csv
from pathlib import Path
from datetime import datetime

from src.db import init_db, get_conn
from src.alerts import processar_alertas_pendentes, checar_alertas_inteligentes
from src.service import update_service


# Pasta fallback/manual.
# Se quiser, você ainda pode jogar CSVs aqui também.
MT4_EXPORT_DIR = Path("mt4_exports")


def log(tipo, mensagem):
    Path("logs").mkdir(exist_ok=True)

    texto = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [{tipo}] {mensagem}"

    print(texto)

    with open("logs/collector_mt4.log", "a", encoding="utf-8") as f:
        f.write(texto + "\n")

    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        "INSERT INTO collector_logs (data_hora, tipo, mensagem) VALUES (?, ?, ?)",
        (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            tipo,
            mensagem,
        ),
    )

    conn.commit()
    conn.close()


def to_float(v, default=0.0):
    try:
        if v is None:
            return default

        txt = str(v).strip()

        if txt == "":
            return default

        return float(txt.replace(",", "."))

    except Exception:
        return default


def get_account(account_id):
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        "SELECT * FROM accounts WHERE account_id = ?",
        (account_id,),
    )

    row = cur.fetchone()

    conn.close()

    return dict(row) if row else None


def money(account, value):
    multiplier = float((account or {}).get("money_multiplier", 1) or 1)
    return round(to_float(value) * multiplier, 2)


def robo(user_id, magic, comment):
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        "SELECT nome FROM robots WHERE user_id = ? AND magic = ?",
        (
            user_id,
            str(magic),
        ),
    )

    row = cur.fetchone()

    conn.close()

    if row:
        return row["nome"]

    if str(magic) == "0":
        return "Manual"

    c = (comment or "").lower()

    if "btc" in c:
        return "Sergula BTC"

    if "xau" in c or "gold" in c:
        return "Sergula XAU"

    if "bd" in c:
        return "BD-FX"

    if "bender" in c:
        return "BenderFX"

    return "Não identificado"


def encontrar_pastas_mt4():
    """
    Procura automaticamente pastas MQL4/Files dentro do MetaTrader.

    Funciona em:
    - PC de desenvolvimento
    - VPS Windows
    - Usuário henri
    - Usuário Administrator
    - Qualquer pasta hash do MetaTrader

    Exemplo encontrado:
    C:\\Users\\SEU_USUARIO\\AppData\\Roaming\\MetaQuotes\\Terminal\\HASH\\MQL4\\Files
    """

    pastas = []

    # 1) Pasta manual/fallback do próprio projeto
    MT4_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    pastas.append(MT4_EXPORT_DIR)

    # 2) Busca automática no AppData do usuário atual
    base_terminal = (
        Path.home()
        / "AppData"
        / "Roaming"
        / "MetaQuotes"
        / "Terminal"
    )

    if base_terminal.exists():
        for terminal_dir in base_terminal.iterdir():
            files_dir = terminal_dir / "MQL4" / "Files"

            if files_dir.exists():
                pastas.append(files_dir)

    # Remove duplicadas
    unicas = []
    vistos = set()

    for pasta in pastas:
        try:
            chave = str(pasta.resolve()).lower()
        except Exception:
            chave = str(pasta).lower()

        if chave not in vistos:
            vistos.add(chave)
            unicas.append(pasta)

    return unicas


def encontrar_csvs_mt4():
    arquivos = []

    pastas = encontrar_pastas_mt4()

    for pasta in pastas:
        try:
            encontrados = sorted(pasta.glob("TradingSync_*.csv"))
            arquivos.extend(encontrados)

            if encontrados:
                log(
                    "INFO",
                    f"CSV(s) encontrados em {pasta}: {len(encontrados)}",
                )

        except Exception as e:
            log(
                "ERRO",
                f"Falha ao buscar CSV em {pasta}: {e}",
            )

    # Remove duplicados
    unicos = []
    vistos = set()

    for arquivo in arquivos:
        try:
            chave = str(arquivo.resolve()).lower()
        except Exception:
            chave = str(arquivo).lower()

        if chave not in vistos:
            vistos.add(chave)
            unicos.append(arquivo)

    return unicos


def importar(path):
    """
    Importa o CSV exportado pelo EA do MT4.

    Importante:
    - NÃO move o arquivo.
    - NÃO renomeia para .imported.
    - NÃO apaga o CSV.
    - Pode rodar a cada minuto tranquilamente.
    - Operações fechadas usam INSERT OR IGNORE, então não duplica trades.
    - Snapshots são inseridos a cada coleta para formar curva de patrimônio.
    - Posições abertas são limpas e recriadas por conta.
    """

    log("INFO", f"Importando MT4: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")

        cleared = set()
        total = 0
        conta_nao_cadastrada = set()

        for row in reader:
            total += 1

            account_id = row.get("account_id", "").strip()

            if not account_id:
                continue

            account = get_account(account_id)

            if not account:
                if account_id not in conta_nao_cadastrada:
                    log(
                        "ERRO",
                        f"Conta não cadastrada no Admin: {account_id}. Cadastre em Admin > Contas.",
                    )
                    conta_nao_cadastrada.add(account_id)

                continue

            conn = get_conn()
            cur = conn.cursor()

            tipo_reg = (row.get("tipo_registro") or "").upper().strip()

            if tipo_reg == "CONTA":
                cur.execute(
                    """
                    INSERT INTO snapshots (
                        account_id,
                        user_id,
                        data_hora,
                        balance,
                        equity,
                        profit_aberto,
                        margem,
                        margem_livre
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["account_id"],
                        row["user_id"],
                        row.get("data_hora")
                        or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        money(account, row.get("balance", 0)),
                        money(account, row.get("equity", 0)),
                        money(account, row.get("profit_aberto", 0)),
                        money(account, row.get("margem", 0)),
                        money(account, row.get("margem_livre", 0)),
                    ),
                )

            elif tipo_reg == "POSICAO":
                # Limpa posições abertas apenas uma vez por conta a cada importação.
                if row["account_id"] not in cleared:
                    cur.execute(
                        "DELETE FROM open_positions WHERE account_id = ?",
                        (row["account_id"],),
                    )

                    cleared.add(row["account_id"])

                magic = row.get("magic", "0")

                cur.execute(
                    """
                    INSERT OR REPLACE INTO open_positions (
                        position_id,
                        ticket,
                        account_id,
                        user_id,
                        corretora,
                        plataforma,
                        data_abertura,
                        ativo,
                        tipo,
                        lote,
                        preco_abertura,
                        preco_atual,
                        sl,
                        tp,
                        lucro,
                        swap,
                        magic,
                        robo,
                        comentario,
                        atualizado_em
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("position_id") or row.get("ticket"),
                        row.get("ticket"),
                        row["account_id"],
                        row["user_id"],
                        row.get("corretora", account.get("corretora", "")),
                        "MT4",
                        row.get("data_abertura", ""),
                        row.get("ativo", ""),
                        row.get("tipo", ""),
                        to_float(row.get("lote", 0)),
                        to_float(row.get("preco_abertura", 0)),
                        to_float(row.get("preco_atual", 0)),
                        to_float(row.get("sl", 0)),
                        to_float(row.get("tp", 0)),
                        money(account, row.get("lucro", 0)),
                        money(account, row.get("swap", 0)),
                        str(magic),
                        robo(
                            row["user_id"],
                            magic,
                            row.get("comentario", ""),
                        ),
                        row.get("comentario", ""),
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )

            elif tipo_reg == "OPERACAO":
                magic = row.get("magic", "0")

                cur.execute(
                    """
                    INSERT OR IGNORE INTO trades (
                        ticket,
                        account_id,
                        user_id,
                        corretora,
                        plataforma,
                        data_fechamento,
                        ativo,
                        tipo,
                        lote,
                        preco,
                        lucro,
                        swap,
                        comissao,
                        magic,
                        robo,
                        comentario
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("ticket"),
                        row["account_id"],
                        row["user_id"],
                        row.get("corretora", account.get("corretora", "")),
                        "MT4",
                        row.get("data_fechamento", ""),
                        row.get("ativo", ""),
                        row.get("tipo", ""),
                        to_float(row.get("lote", 0)),
                        to_float(row.get("preco", 0)),
                        money(account, row.get("lucro", 0)),
                        money(account, row.get("swap", 0)),
                        money(account, row.get("comissao", 0)),
                        str(magic),
                        robo(
                            row["user_id"],
                            magic,
                            row.get("comentario", ""),
                        ),
                        row.get("comentario", ""),
                    ),
                )

            elif tipo_reg == "BALANCE":
                cur.execute(
                    """
                    INSERT OR IGNORE INTO balance_operations (
                        ticket,
                        account_id,
                        user_id,
                        corretora,
                        plataforma,
                        data_operacao,
                        tipo,
                        valor,
                        comentario
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("ticket"),
                        row["account_id"],
                        row["user_id"],
                        row.get("corretora", account.get("corretora", "")),
                        "MT4",
                        row.get("data_operacao")
                        or row.get("data_fechamento", ""),
                        row.get("tipo", "BALANCE"),
                        money(
                            account,
                            row.get(
                                "valor",
                                row.get("lucro", 0),
                            ),
                        ),
                        row.get("comentario", ""),
                    ),
                )

            conn.commit()
            conn.close()

    log("OK", f"{path.name} importado. Linhas lidas: {total}")


def main():
    init_db()

    try:
        arquivos = encontrar_csvs_mt4()

        if not arquivos:
            pastas = encontrar_pastas_mt4()

            log("INFO", "Nenhum CSV MT4 para importar.")

            for pasta in pastas:
                log("INFO", f"Pasta verificada: {pasta}")

        for path in arquivos:
            try:
                importar(path)

            except Exception as e:
                log("ERRO", f"{path.name}: {e}")

        checar_alertas_inteligentes()
        processar_alertas_pendentes()

        update_service("collector_mt4", "OK")

        log("OK", "Coleta MT4 finalizada")

    except Exception as e:
        update_service("collector_mt4", "ERRO", str(e))
        raise


if __name__ == "__main__":
    main()
