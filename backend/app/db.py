"""Persistência em SQLite: usuários, sessões, notas (JSON do resultado) e cache de CNPJ."""
import hashlib
import json
import sqlite3
import unicodedata
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.models import NotaProcessada

_SCHEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    demo INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessoes (
    token_hash TEXT PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    expira_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    criado_em TEXT NOT NULL,
    origem TEXT NOT NULL,
    chave TEXT,
    dados TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS regras_usuario (
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    chave TEXT NOT NULL,
    dados TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    PRIMARY KEY (usuario_id, chave)
);
CREATE TABLE IF NOT EXISTS cache_cnpj (
    cnpj TEXT PRIMARY KEY,
    dados TEXT NOT NULL,
    salvo_em TEXT NOT NULL
);
"""
_COLUNAS_NOVAS_NOTAS = {"usuario_id": "INTEGER", "data_emissao": "TEXT", "busca": "TEXT"}
DURACAO_SESSAO = timedelta(days=30)


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def normalizar_busca(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _texto_busca(registro: NotaProcessada) -> str:
    n = registro.nota
    partes = [n.emitente.nome or ""] + [f"{i.descricao} {i.nome or ''}" for i in n.itens]
    return normalizar_busca(" | ".join(partes))


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Banco:
    def __init__(self, caminho: Path) -> None:
        self._caminho = Path(caminho)
        self._caminho.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._conectar()) as con, con:
            con.executescript(_SCHEMA)
            existentes = {r[1] for r in con.execute("PRAGMA table_info(notas)")}
            for coluna, tipo in _COLUNAS_NOVAS_NOTAS.items():
                if coluna not in existentes:
                    con.execute(f"ALTER TABLE notas ADD COLUMN {coluna} {tipo}")  # nomes fixos, sem input externo
            con.execute("CREATE INDEX IF NOT EXISTS ix_notas_usuario ON notas (usuario_id, data_emissao)")
            for id_, dados in con.execute("SELECT id, dados FROM notas WHERE busca IS NULL").fetchall():
                con.execute("UPDATE notas SET busca = ? WHERE id = ?", (_texto_busca(NotaProcessada.model_validate_json(dados)), id_))

    def _conectar(self) -> sqlite3.Connection:
        con = sqlite3.connect(self._caminho)
        con.execute("PRAGMA foreign_keys = ON")
        return con

    # ---- usuários e sessões ----
    def criar_usuario(self, nome: str, email: str, senha_hash: str, demo: bool = False) -> int:
        with closing(self._conectar()) as con, con:
            cur = con.execute(
                "INSERT INTO usuarios (nome, email, senha_hash, demo, criado_em) VALUES (?, ?, ?, ?, ?)",
                (nome, email, senha_hash, int(demo), _agora().isoformat()),
            )
            return int(cur.lastrowid or 0)

    def usuario_por_email(self, email: str) -> dict[str, Any] | None:
        return self._um("SELECT id, nome, email, senha_hash, demo FROM usuarios WHERE email = ?", (email,))

    def usuario_por_id(self, id_: int) -> dict[str, Any] | None:
        return self._um("SELECT id, nome, email, senha_hash, demo, criado_em FROM usuarios WHERE id = ?", (id_,))

    def criar_sessao(self, usuario_id: int, token: str) -> None:
        with closing(self._conectar()) as con, con:
            con.execute(
                "INSERT INTO sessoes (token_hash, usuario_id, expira_em) VALUES (?, ?, ?)",
                (hash_token(token), usuario_id, (_agora() + DURACAO_SESSAO).isoformat()),
            )

    def usuario_da_sessao(self, token: str) -> dict[str, Any] | None:
        linha = self._um(
            "SELECT u.id, u.nome, u.email, u.senha_hash, u.demo, s.expira_em FROM sessoes s "
            "JOIN usuarios u ON u.id = s.usuario_id WHERE s.token_hash = ?",
            (hash_token(token),),
        )
        if linha is None or datetime.fromisoformat(linha["expira_em"]) < _agora():
            return None
        return linha

    def atualizar_usuario(self, id_: int, nome: str, email: str) -> None:
        with closing(self._conectar()) as con, con:
            con.execute("UPDATE usuarios SET nome = ?, email = ? WHERE id = ?", (nome, email, id_))

    def trocar_senha(self, id_: int, senha_hash: str, token_novo: str) -> None:
        """Troca o hash, derruba todas as sessões e abre uma nova, tudo na mesma transação."""
        with closing(self._conectar()) as con, con:
            con.execute("UPDATE usuarios SET senha_hash = ? WHERE id = ?", (senha_hash, id_))
            con.execute("DELETE FROM sessoes WHERE usuario_id = ?", (id_,))
            con.execute(
                "INSERT INTO sessoes (token_hash, usuario_id, expira_em) VALUES (?, ?, ?)",
                (hash_token(token_novo), id_, (_agora() + DURACAO_SESSAO).isoformat()),
            )

    def apagar_usuario(self, id_: int) -> None:
        """Apaga a conta, as notas e as sessões dela."""
        with closing(self._conectar()) as con, con:
            con.execute("DELETE FROM notas WHERE usuario_id = ?", (id_,))
            con.execute("DELETE FROM regras_usuario WHERE usuario_id = ?", (id_,))
            con.execute("DELETE FROM sessoes WHERE usuario_id = ?", (id_,))
            con.execute("DELETE FROM usuarios WHERE id = ?", (id_,))

    def apagar_sessao(self, token: str) -> None:
        with closing(self._conectar()) as con, con:
            con.execute("DELETE FROM sessoes WHERE token_hash = ?", (hash_token(token),))

    def _um(self, sql: str, params: tuple[Any, ...]) -> dict[str, Any] | None:
        with closing(self._conectar()) as con:
            con.row_factory = sqlite3.Row
            linha = con.execute(sql, params).fetchone()
        return dict(linha) if linha else None

    # ---- notas ----
    def salvar_nota(self, registro: NotaProcessada, usuario_id: int | None = None) -> int:
        agora = _agora()
        dados = registro.model_copy(update={"id": None, "criado_em": agora}).model_dump_json()
        # Guardada em UTC para comparar intervalos como texto.
        data = (registro.nota.data_emissao or agora).astimezone(timezone.utc).isoformat()
        with closing(self._conectar()) as con, con:
            cur = con.execute(
                "INSERT INTO notas (criado_em, origem, chave, dados, usuario_id, data_emissao, busca) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (agora.isoformat(), registro.nota.origem, registro.nota.chave, dados, usuario_id, data, _texto_busca(registro)),
            )
            return int(cur.lastrowid or 0)

    def obter_nota(self, id_: int, usuario_id: int | None = None) -> NotaProcessada | None:
        """Com usuario_id, só devolve a nota se for dele."""
        sql, params = "SELECT id, dados FROM notas WHERE id = ?", (id_,)
        if usuario_id is not None:
            sql, params = sql + " AND usuario_id = ?", (id_, usuario_id)
        with closing(self._conectar()) as con:
            linha = con.execute(sql, params).fetchone()
        return self._registro(linha) if linha else None

    def listar_notas(
        self, usuario_id: int, limite: int = 50, offset: int = 0, busca: str | None = None,
        de: datetime | None = None, ate: datetime | None = None,
    ) -> tuple[list[NotaProcessada], int]:
        """de inclusivo, ate exclusivo (instantes com fuso)."""
        filtro, params = "usuario_id = ?", [usuario_id]
        if de is not None:
            filtro += " AND data_emissao >= ?"
            params.append(de.astimezone(timezone.utc).isoformat())
        if ate is not None:
            filtro += " AND data_emissao < ?"
            params.append(ate.astimezone(timezone.utc).isoformat())
        if busca and busca.strip():
            termo = normalizar_busca(busca.strip()).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            filtro += " AND busca LIKE ? ESCAPE '\\'"
            params.append(f"%{termo}%")
        with closing(self._conectar()) as con:
            total = con.execute(f"SELECT COUNT(*) FROM notas WHERE {filtro}", params).fetchone()[0]  # filtro fixo
            linhas = con.execute(
                f"SELECT id, dados FROM notas WHERE {filtro} ORDER BY data_emissao DESC, id DESC LIMIT ? OFFSET ?",
                (*params, limite, offset),
            ).fetchall()
        return [self._registro(r) for r in linhas], int(total)

    def notas_do_periodo(self, usuario_id: int, inicio: datetime, fim: datetime) -> list[NotaProcessada]:
        with closing(self._conectar()) as con:
            linhas = con.execute(
                "SELECT id, dados FROM notas WHERE usuario_id = ? AND data_emissao >= ? AND data_emissao < ? "
                "ORDER BY data_emissao",
                (usuario_id, inicio.astimezone(timezone.utc).isoformat(), fim.astimezone(timezone.utc).isoformat()),
            ).fetchall()
        return [self._registro(r) for r in linhas]

    def atualizar_nota(self, id_: int, usuario_id: int, registro: NotaProcessada) -> None:
        dados = registro.model_copy(update={"id": None}).model_dump_json()
        with closing(self._conectar()) as con, con:
            con.execute("UPDATE notas SET dados = ?, busca = ? WHERE id = ? AND usuario_id = ?",
                        (dados, _texto_busca(registro), id_, usuario_id))

    # ---- regras aprendidas com as correções do usuário ----
    def salvar_regra(self, usuario_id: int, chave: str, dados: dict[str, Any]) -> None:
        with closing(self._conectar()) as con, con:
            con.execute(
                "INSERT INTO regras_usuario (usuario_id, chave, dados, criado_em) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (usuario_id, chave) DO UPDATE SET dados = excluded.dados, criado_em = excluded.criado_em",
                (usuario_id, chave, json.dumps(dados, ensure_ascii=False), _agora().isoformat()),
            )

    def regras(self, usuario_id: int, chaves: list[str]) -> dict[str, dict[str, Any]]:
        if not chaves:
            return {}
        marcas = ",".join("?" * len(chaves))  # só marcadores; valores vão como parâmetro
        with closing(self._conectar()) as con:
            linhas = con.execute(f"SELECT chave, dados FROM regras_usuario WHERE usuario_id = ? AND chave IN ({marcas})",
                                 (usuario_id, *chaves)).fetchall()
        return {k: json.loads(d) for k, d in linhas}

    def apagar_nota(self, id_: int, usuario_id: int) -> bool:
        with closing(self._conectar()) as con, con:
            return con.execute("DELETE FROM notas WHERE id = ? AND usuario_id = ?", (id_, usuario_id)).rowcount > 0

    def apagar_notas_do_usuario(self, usuario_id: int) -> None:
        with closing(self._conectar()) as con, con:
            con.execute("DELETE FROM notas WHERE usuario_id = ?", (usuario_id,))

    def contar_notas(self, usuario_id: int) -> int:
        with closing(self._conectar()) as con:
            return int(con.execute("SELECT COUNT(*) FROM notas WHERE usuario_id = ?", (usuario_id,)).fetchone()[0])

    @staticmethod
    def _registro(linha: tuple[Any, ...]) -> NotaProcessada:
        return NotaProcessada.model_validate_json(linha[1]).model_copy(update={"id": linha[0]})

    # ---- cache de CNPJ ----
    def cache_cnpj(self, cnpj: str, validade: timedelta) -> dict[str, Any] | None:
        linha = self._um("SELECT dados, salvo_em FROM cache_cnpj WHERE cnpj = ?", (cnpj,))
        if linha is None or datetime.fromisoformat(linha["salvo_em"]) + validade < _agora():
            return None
        return json.loads(linha["dados"])

    def salvar_cache_cnpj(self, cnpj: str, dados: dict[str, Any]) -> None:
        with closing(self._conectar()) as con, con:
            con.execute(
                "INSERT OR REPLACE INTO cache_cnpj (cnpj, dados, salvo_em) VALUES (?, ?, ?)",
                (cnpj, json.dumps(dados, ensure_ascii=False), _agora().isoformat()),
            )
