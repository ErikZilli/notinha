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
    ("ARROZ BRANCO TIPO 1 5KG", "Arroz branco tipo 1 (5 kg)", "1", "UN", "27.90", "27.90"),
    ("REFRIGERANTE COLA 2L", "Refrigerante de cola (2 L)", "2", "UN", "9.49", "18.98"),
    ("BANANA CATURRA KG", "Banana caturra", "1.165", "KG", "4.99", "5.81"),
    ("FEIJAO PRETO 1KG", "Feijão preto (1 kg)", "1", "UN", "8.99", "8.99"),
    ("CERVEJA LATA 350ML", "Cerveja em lata (350 ml)", "6", "UN", "3.79", "22.74"),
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
                municipio_ibge="4314902", endereco="RUA DOS TESTES (100, CENTRO, Porto Alegre, RS)",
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


# Produtos das notas de exemplo da conta demo: (descrição do cupom, nome, unidade, qtd, preço há 2 meses, mês passado, este mês)
_PRODUTOS_CONTA_DEMO = [
    ("ARROZ BRANCO TIPO 1 5KG", "Arroz branco tipo 1 (5 kg)", "UN", "1", "25.90", "26.90", "27.90"),
    ("FEIJAO PRETO 1KG", "Feijão preto (1 kg)", "UN", "2", "8.49", "8.99", "8.99"),
    ("LEITE UHT INTEGRAL 1L", "Leite integral (1 L)", "UN", "6", "4.59", "4.79", "4.99"),
    ("PAO FRANCES KG", "Pão francês", "KG", "0.6", "14.90", "15.90", "15.90"),
    ("BANANA CATURRA KG", "Banana caturra", "KG", "1.2", "4.49", "4.79", "4.99"),
    ("REFRIGERANTE COLA 2L", "Refrigerante de cola (2 L)", "UN", "2", "8.99", "9.29", "9.49"),
    ("CERVEJA LATA 350ML", "Cerveja em lata (350 ml)", "UN", "6", "3.59", "3.69", "3.79"),
    ("SABONETE 90G", "Sabonete (90 g)", "UN", "3", "2.49", "2.49", "2.69"),
    ("DETERGENTE LIQUIDO 500ML", "Detergente líquido (500 ml)", "UN", "2", "2.29", "2.39", "2.49"),
]
_CATALOGO += [
    ("LEITE", ("04012010", "200003", "200", "alimentos", "Leite: cesta básica nacional (Anexo I), redução de 100%")),
    ("PAO FRANCES", ("19059090", "200003", "200", "padaria", "Pão francês: cesta básica nacional (Anexo I), redução de 100%")),
    ("SABONETE", ("34011190", "200035", "200", "higiene", "Higiene pessoal (Anexo VIII), redução de 60%")),
    ("DETERGENTE", ("34025000", "000001", "000", "limpeza", "Detergente: alíquota padrão")),
]
# (meses atrás, dia, índices dos produtos)
_NOTAS_CONTA_DEMO = [
    (2, 8, [0, 1, 2, 3, 4, 5, 7]),
    (1, 6, [0, 1, 2, 3, 4, 5, 6, 8]),
    (0, 2, [0, 2, 3, 4, 5, 7, 8]),
    (0, 1, [1, 6, 2]),
]
_LOJAS_DEMO = ["MERCADO EXEMPLO FICTICIO LTDA", "SUPERMERCADO MODELO FICTICIO SA"]


def _menos_meses(ano: int, mes: int, n: int) -> tuple[int, int]:
    total = ano * 12 + (mes - 1) - n
    return total // 12, total % 12 + 1


def notas_conta_demo(hoje: datetime) -> list[Nota]:
    """Notas fictícias com datas relativas a hoje, para a tela de gastos sempre ter mês atual e anterior."""
    notas = []
    for i, (atras, dia, indices) in enumerate(_NOTAS_CONTA_DEMO):
        ano, mes = _menos_meses(hoje.year, hoje.month, atras)
        dia_real = min(dia, hoje.day) if atras == 0 else dia
        data = hoje.replace(year=ano, month=mes, day=dia_real, hour=10 + i, minute=15, second=0, microsecond=0)
        coluna = 6 - atras  # 4, 5 ou 6 na tupla do produto
        itens = []
        for n, idx in enumerate(indices, start=1):
            d, nome, u, q, *precos = _PRODUTOS_CONTA_DEMO[idx]
            preco = Decimal(precos[coluna - 4])
            qtd = Decimal(q)
            itens.append(Item(
                numero=n, descricao=d, nome=nome, quantidade=qtd, unidade=u, valor_unitario=preco,
                valor_total=(preco * qtd).quantize(Decimal("0.01")), classificacao=_classificar(d),
            ))
        loja = _LOJAS_DEMO[i % 2]
        notas.append(Nota(
            origem="foto", modelo="65", uf="RS",
            emitente=Emitente(cnpj="11111111000111" if i % 2 == 0 else "22222222000122", nome=loja, uf="RS",
                              municipio_ibge="4314902"),
            data_emissao=data,
            itens=itens,
            total=sum((it.valor_total for it in itens), Decimal("0")),
            avisos=["Nota fictícia da conta de demonstração."],
        ))
    return notas
