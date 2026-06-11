import os
import time
import traceback
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from src.db import init_db
from src.service import update_service
from src.alerts import checar_alertas_inteligentes, processar_alertas_pendentes

import collector_mt5
import collector_mt4


load_dotenv()

INTERVAL = int(os.getenv("SCHEDULER_INTERVAL_SECONDS", "60"))
RUN_MT5 = os.getenv("RUN_MT5", "1") == "1"
RUN_MT4 = os.getenv("RUN_MT4", "1") == "1"


def log(msg):
    Path("logs").mkdir(exist_ok=True)
    text = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(text)
    with open("logs/scheduler.log", "a", encoding="utf-8") as f:
        f.write(text + "\n")


def run_job(name, func):
    try:
        log(f"Rodando {name}...")
        func()
        update_service(name, "OK")
        log(f"{name} OK")
    except Exception as e:
        err = f"{e}\n{traceback.format_exc()}"
        update_service(name, "ERRO", str(e))
        log(f"{name} ERRO: {err}")


def main():
    init_db()
    update_service("scheduler", "OK")
    log("Scheduler iniciado")

    while True:
        update_service("scheduler", "OK")

        if RUN_MT5:
            run_job("collector_mt5", collector_mt5.main)

        if RUN_MT4:
            run_job("collector_mt4", collector_mt4.main)

        try:
            checar_alertas_inteligentes()
            processar_alertas_pendentes()
        except Exception as e:
            log(f"alertas ERRO: {e}")

        log(f"Aguardando {INTERVAL}s...")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
