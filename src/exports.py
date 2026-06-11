from pathlib import Path
from datetime import datetime
import pandas as pd
import shutil

from src.db import DB_PATH
from src.queries import trades, snapshots, open_positions, balance_operations, accounts
from src.metrics import preparar_resultado


EXPORT_DIR = Path("exports")
BACKUP_DIR = Path("backups")


def exportar_usuario_excel(user_id: str) -> Path:
    EXPORT_DIR.mkdir(exist_ok=True)
    path = EXPORT_DIR / f"relatorio_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        preparar_resultado(trades(user_id)).to_excel(writer, index=False, sheet_name="Operacoes")
        snapshots(user_id).to_excel(writer, index=False, sheet_name="Snapshots")
        open_positions(user_id).to_excel(writer, index=False, sheet_name="Posicoes")
        balance_operations(user_id).to_excel(writer, index=False, sheet_name="Depositos_Saques")
        accounts(user_id).to_excel(writer, index=False, sheet_name="Contas")
    return path


def exportar_usuario_csv_zip(user_id: str) -> Path:
    EXPORT_DIR.mkdir(exist_ok=True)
    folder = EXPORT_DIR / f"csv_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    folder.mkdir(exist_ok=True)
    preparar_resultado(trades(user_id)).to_csv(folder / "operacoes.csv", index=False, sep=";")
    snapshots(user_id).to_csv(folder / "snapshots.csv", index=False, sep=";")
    open_positions(user_id).to_csv(folder / "posicoes.csv", index=False, sep=";")
    balance_operations(user_id).to_csv(folder / "depositos_saques.csv", index=False, sep=";")
    accounts(user_id).to_csv(folder / "contas.csv", index=False, sep=";")
    zip_path = shutil.make_archive(str(folder), "zip", folder)
    return Path(zip_path)


def backup_banco() -> Path:
    BACKUP_DIR.mkdir(exist_ok=True)
    path = BACKUP_DIR / f"trading_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    shutil.copy2(DB_PATH, path)
    return path
