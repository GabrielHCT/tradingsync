python - << 'PY'
from src.db import init_db
from src.exports import backup_banco
init_db()
print(backup_banco())
PY
