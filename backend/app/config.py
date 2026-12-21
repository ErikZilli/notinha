"""Configuração por variáveis de ambiente. Alíquotas ficam aqui, não no código do motor."""
import os
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _dec_env(nome: str, padrao: str) -> Decimal:
    return Decimal(os.environ.get(nome, padrao))


@dataclass(frozen=True)
class Settings:
    db_path: Path = field(default_factory=lambda: Path(os.environ.get("NFIA_DB_PATH", BACKEND_DIR / "data" / "notas.db")))
    calculadora_url: str = field(default_factory=lambda: os.environ.get("NFIA_CALCULADORA_URL", "http://localhost:8080"))
    provedor_visao: str = field(default_factory=lambda: os.environ.get("NFIA_PROVEDOR_VISAO", "demo"))
    ollama_url: str = field(default_factory=lambda: os.environ.get("NFIA_OLLAMA_URL", "http://localhost:11434"))
    ollama_modelo: str = field(default_factory=lambda: os.environ.get("NFIA_OLLAMA_MODELO", "qwen2.5vl:7b"))
    ollama_modelo_texto: str = field(default_factory=lambda: os.environ.get("NFIA_OLLAMA_MODELO_TEXTO", "qwen3:8b"))
    indice_ncm: Path = field(default_factory=lambda: Path(os.environ.get("NFIA_INDICE_NCM", BACKEND_DIR / "data" / "ncm_indice.json")))
    exemplos_dir: Path = field(default_factory=lambda: Path(os.environ.get("NFIA_EXEMPLOS", BACKEND_DIR / "exemplos" / "publicos")))
    regime_padrao: str = field(default_factory=lambda: os.environ.get("NFIA_REGIME_PADRAO", "lucro_real"))
    # 2027: CBS efetiva 10,4% (referência 10,5% menos 0,1 ponto, Res. Senado 61/2026; LC 214 art. 346).
    cbs_2027: Decimal = field(default_factory=lambda: _dec_env("NFIA_CBS_2027", "10.4"))
    # IBS de teste em 2027 e 2028: 0,05% estadual + 0,05% municipal (LC 214 arts. 343 e 344).
    ibs_uf_2027: Decimal = field(default_factory=lambda: _dec_env("NFIA_IBS_UF_2027", "0.05"))
    ibs_mun_2027: Decimal = field(default_factory=lambda: _dec_env("NFIA_IBS_MUN_2027", "0.05"))
    cors_origens: list[str] = field(
        default_factory=lambda: os.environ.get("NFIA_CORS", "http://localhost:3000").split(",")
    )
    dh_fato_gerador_2027: str = field(
        default_factory=lambda: os.environ.get("NFIA_DH_2027", "2027-03-10T10:00:00-03:00")
    )
