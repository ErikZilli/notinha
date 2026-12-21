"""Provedor demo: nota fictícia já processada, sem IA e sem custo (site público)."""
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal

from app.models import Classificacao, Emitente, Item, Nota
from app.visao.base import OpcaoClassificacao

# palavra-chave -> (NCM, cClassTrib, CST IBS/CBS, categoria, motivo). Pares conferidos na calculadora oficial.
_CATALOGO: list[tuple[str, tuple[str, str, str, str, str]]] = [
    ("ARROZ", ("10063021", "200003", "200", "alimentos", "Arroz: cesta básica nacional (Anexo I), redução de 100%")),
    ("FEIJAO", ("07133319", "200003", "200", "alimentos", "Feijão: cesta básica nacional (Anexo I), redução de 100%")),
    ("BANANA", ("08039000", "200014", "200", "hortifruti", "Fruta fresca (Anexo XV), redução de 100%")),
    ("REFRIGERANTE", ("22021000", "000001", "000", "bebidas", "Bebida açucarada: alíquota cheia, sujeita ao IS")),
    ("CERVEJA", ("22030000", "000001", "000", "bebidas", "Cerveja: alíquota cheia, sujeita ao IS")),
]

_ITENS_DEMO = [
    ("ARROZ BRANCO TIPO 1 5KG", "Arroz branco tipo 1, 5 kg", "1", "UN", "27.90", "27.90"),
    ("REFRIGERANTE COLA 2L", "Refrigerante de cola, 2 L", "2", "UN", "9.49", "18.98"),
    ("BANANA CATURRA KG", "Banana caturra", "1.165", "KG", "4.99", "5.81"),
    ("FEIJAO PRETO 1KG", "Feijão preto, 1 kg", "1", "UN", "8.99", "8.99"),
    ("CERVEJA LATA 350ML", "Cerveja em lata, 350 ml", "6", "UN", "3.79", "22.74"),
]


def _classificar(descricao: str) -> Classificacao | None:
    texto = descricao.upper()
    for chave, (ncm, ct, cst, categoria, motivo) in _CATALOGO:
        if chave in texto:
            return Classificacao(
                ncm=ncm, c_class_trib=ct, cst_ibscbs=cst, confianca=0.6, motivo=motivo, categoria=categoria  # type: ignore[arg-type]
            )
    return None


class ProvedorDemo:
    nome = "demo"

    async def ler_cupom(self, imagem: bytes, tipo_mime: str) -> Nota:
        if not imagem:
            raise ValueError("imagem vazia")
        itens = [
            Item(
                numero=n, descricao=d, nome=nome, quantidade=Decimal(q), unidade=u,
                valor_unitario=Decimal(vu), valor_total=Decimal(vt), classificacao=_classificar(d),
            )
            for n, (d, nome, q, u, vu, vt) in enumerate(_ITENS_DEMO, start=1)
        ]
        return Nota(
            origem="foto",
            modelo="65",
            uf="RS",
            emitente=Emitente(
                cnpj="11111111000111", nome="MERCADO EXEMPLO FICTICIO LTDA", uf="RS",
                municipio_ibge="4314902", endereco="RUA DOS TESTES, 100, CENTRO, Porto Alegre, RS",
            ),
            data_emissao=datetime.fromisoformat("2026-10-15T10:05:30-03:00"),
            itens=itens,
            total=sum((i.valor_total for i in itens), Decimal("0")),
            avisos=["Modo demo: nota fictícia de exemplo, a foto enviada não foi lida."],
        )

    async def classificar_itens(
        self, itens: Sequence[Item], opcoes: Sequence[OpcaoClassificacao] = ()
    ) -> list[Classificacao | None]:
        return [_classificar(i.descricao) for i in itens]
