"""Configuração central (caminhos e variáveis de ambiente)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("LWS_DATA_DIR", ROOT / "data"))
DB_PATH = DATA_DIR / "lws.sqlite3"
FRONTEND_DIST = ROOT / "frontend" / "dist"


def admin_token() -> str:
    """Se ADMIN_TOKEN estiver definido, a API administrativa exige o cabeçalho X-Admin-Token."""
    return os.environ.get("ADMIN_TOKEN", "")


def dictionary_api_enabled() -> bool:
    return os.environ.get("LWS_DICT_API", "on").lower() != "off"
