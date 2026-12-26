"""Barrido de pedidos pendientes vencidos: devuelve el stock reservado.

Se ejecuta periódicamente desde un timer de systemd (ver deploy/systemd/).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from database import get_db
from main import _expirar_pedidos_pendientes


def expirar_pedidos_vencidos() -> None:
    db = next(get_db())
    try:
        _expirar_pedidos_pendientes(db)
    finally:
        db.close()


if __name__ == "__main__":
    expirar_pedidos_vencidos()
