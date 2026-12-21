import shutil
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.conftest import FIXTURES
from tests.fakes import CalcFalsa

EXEMPLOS_REAIS = Path(__file__).resolve().parent.parent / "exemplos" / "publicos"


@pytest.fixture
def pasta(tmp_path):
    """Cópia mínima: 1 NF-e e 1 NFS-e das fixtures nos caminhos do catálogo, mais uma foto."""
    p = tmp_path / "publicos"
    (p / "nfe").mkdir(parents=True)
    (p / "nfse").mkdir()
    (p / "cupom").mkdir()
    shutil.copy(FIXTURES / "nfe/nfe_com_ibscbs_receita.xml", p / "nfe/nfe-sp-alimentos-6itens.xml")
    shutil.copy(FIXTURES / "nfse/nfse_com_ibscbs_receita.xml", p / "nfse/nfse-sc-2026-ibscbs.xml")
    (p / "cupom/manual-danfe-nfce-exemplo1-sem-consumidor.png").write_bytes(b"\x89PNG falso")
    return p


def _client(tmp_path, pasta, provedor="demo"):
    return TestClient(create_app(Settings(db_path=tmp_path / "t.db", exemplos_dir=pasta, provedor_visao=provedor),
                                 calculadora=CalcFalsa()))


def _token(c, demo=False):
    if demo:
        return {"Authorization": "Bearer " + c.post("/auth/demo").json()["token"]}
    r = c.post("/auth/cadastro", json={"nome": "Ana", "email": "ana@exemplo.com", "senha": "senha-forte-1"})
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_lista_so_o_que_existe_e_sem_foto_no_demo(tmp_path, pasta):
    with _client(tmp_path, pasta) as c:
        lista = c.get("/exemplos", headers=_token(c)).json()
    assert [e["id"] for e in lista] == ["nfe-sp-alimentos", "nfse-sc-software"]
    nfe = lista[0]
    assert nfe["tipo"] == "NF-e" and nfe["formato"] == "xml"
    assert nfe["titulo"] and nfe["destaque"] and nfe["fonte"] and nfe["fonte_url"].startswith("https://")
    assert nfe["qtd_itens"] >= 1 and Decimal(nfe["total"]) > 0 and nfe["emitente"]


def test_exige_login(tmp_path, pasta):
    with _client(tmp_path, pasta) as c:
        assert c.get("/exemplos").status_code == 401


def test_ler_grava_para_usuario_e_nao_para_demo(tmp_path, pasta):
    with _client(tmp_path, pasta) as c:
        h = _token(c)
        r = c.post("/exemplos/nfse-sc-software/ler?regime=lucro_presumido", headers=h)
        assert r.status_code == 200, r.text
        corpo = r.json()
        assert corpo["id"] is not None and corpo["nota"]["modelo"] == "nfse"
        assert corpo["impostos"]["premissas"]["regime"] == "lucro_presumido"
        assert any("Exemplo público" in a for a in corpo["nota"]["avisos"])
        assert c.get(f"/notas/{corpo['id']}", headers=h).status_code == 200
        hd = _token(c, demo=True)
        antes = c.get("/notas", headers=hd).headers["X-Total-Count"]
        r = c.post("/exemplos/nfe-sp-alimentos/ler", headers=hd)
        assert r.status_code == 200 and r.json()["id"] is None
        assert c.get("/notas", headers=hd).headers["X-Total-Count"] == antes


def test_ler_inexistente_404(tmp_path, pasta):
    with _client(tmp_path, pasta) as c:
        h = _token(c)
        assert c.post("/exemplos/nao-existe/ler", headers=h).status_code == 404
        assert c.post("/exemplos/cupom-manual-danfe/ler", headers=h).status_code == 404  # foto sem IA


@pytest.mark.skipif(not EXEMPLOS_REAIS.exists(), reason="exemplos do Farol ausentes")
def test_todos_os_exemplos_reais_abrem(tmp_path):
    with _client(tmp_path, EXEMPLOS_REAIS) as c:
        h = _token(c)
        lista = c.get("/exemplos", headers=h).json()
        assert len(lista) == 8
        for e in lista:
            r = c.post(f"/exemplos/{e['id']}/ler", headers=h)
            assert r.status_code == 200, (e["id"], r.text)
