from decimal import Decimal

from app.db import Banco
from app.models import Item, Nota, NotaProcessada


def test_salvar_e_obter(tmp_path):
    banco = Banco(tmp_path / "sub" / "notas.db")
    nota = Nota(origem="xml", chave="1" * 44, itens=[Item(numero=1, descricao="A", valor_total=Decimal("1.50"))])
    id_ = banco.salvar_nota(NotaProcessada(status="processada", nota=nota), usuario_id=7)
    lido = banco.obter_nota(id_)
    assert lido is not None and lido.id == id_
    assert lido.nota.itens[0].valor_total == Decimal("1.50")
    assert banco.obter_nota(id_, usuario_id=7) is not None
    assert banco.obter_nota(id_, usuario_id=8) is None


def test_obter_inexistente(tmp_path):
    assert Banco(tmp_path / "n.db").obter_nota(42) is None


def test_listar_paginado(tmp_path):
    banco = Banco(tmp_path / "n.db")
    p = NotaProcessada(status="processada", nota=Nota(origem="foto"))
    ids = [banco.salvar_nota(p, usuario_id=1) for _ in range(3)]
    banco.salvar_nota(p, usuario_id=2)
    notas, total = banco.listar_notas(1, limite=2)
    assert total == 3
    assert len(notas) == 2
    assert {n.id for n in notas} <= set(ids)
