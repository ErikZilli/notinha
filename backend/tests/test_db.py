from decimal import Decimal

from app.db import RepositorioNotas
from app.models import Item, Nota, NotaProcessada


def test_salvar_e_obter(tmp_path):
    repo = RepositorioNotas(tmp_path / "sub" / "notas.db")
    nota = Nota(origem="xml", chave="1" * 44, itens=[Item(numero=1, descricao="A", valor_total=Decimal("1.50"))])
    id_ = repo.salvar(NotaProcessada(status="processada", nota=nota))
    assert id_ == 1
    lido = repo.obter(id_)
    assert lido is not None
    assert lido.id == 1
    assert lido.criado_em is not None
    assert lido.nota.itens[0].valor_total == Decimal("1.50")
    assert lido.impostos is None


def test_obter_inexistente(tmp_path):
    assert RepositorioNotas(tmp_path / "n.db").obter(42) is None


def test_ids_crescentes(tmp_path):
    repo = RepositorioNotas(tmp_path / "n.db")
    p = NotaProcessada(status="processada", nota=Nota(origem="foto"))
    assert [repo.salvar(p), repo.salvar(p)] == [1, 2]
