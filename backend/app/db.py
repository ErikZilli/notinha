"""Persistência simples em SQLite (uma linha por nota, JSON do resultado)."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from app.models import NotaProcessada

_SCHEMA = """
CREATE TABLE IF NOT EXISTS notas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    criado_em TEXT NOT NULL,
    origem TEXT NOT NULL,
    chave TEXT,
    dados TEXT NOT NULL
)
"""


class RepositorioNotas:
    def __init__(self, caminho: Path) -> None:
        self._caminho = Path(caminho)
        self._caminho.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._conectar()) as con, con:
            con.execute(_SCHEMA)

    def _conectar(self) -> sqlite3.Connection:
        return sqlite3.connect(self._caminho)

    def salvar(self, registro: NotaProcessada) -> int:
        agora = datetime.now(timezone.utc)
        dados = registro.model_copy(update={"id": None, "criado_em": agora}).model_dump_json()
        with closing(self._conectar()) as con, con:
            cur = con.execute(
                "INSERT INTO notas (criado_em, origem, chave, dados) VALUES (?, ?, ?, ?)",
                (agora.isoformat(), registro.nota.origem, registro.nota.chave, dados),
            )
            return int(cur.lastrowid or 0)

    def obter(self, id_: int) -> NotaProcessada | None:
        with closing(self._conectar()) as con:
            linha = con.execute("SELECT id, dados FROM notas WHERE id = ?", (id_,)).fetchone()
        if linha is None:
            return None
        return NotaProcessada.model_validate_json(linha[1]).model_copy(update={"id": linha[0]})
