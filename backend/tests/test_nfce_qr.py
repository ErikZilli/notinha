import pytest

from app.parsers.nfce_qr import QrInvalido, chave_valida, parse_qr_nfce

# Chaves fictícias com DV correto (CNPJ 11111111000111, modelo 65).
CHAVE_RS = "43261011111111000111650010000012341000000016"
CHAVE_SC = "42261011111111000111650010000043211000000028"
# Chave pública de homologação (sped-nfe), modelo 55, DV correto.
CHAVE_PUBLICA = "43180906929383000163550010000000261000010301"


def test_chave_valida_confere_digito():
    assert chave_valida(CHAVE_PUBLICA) is True
    assert chave_valida(CHAVE_RS) is True
    assert chave_valida(CHAVE_RS[:-1] + "9") is False
    assert chave_valida("123") is False


def test_qr_versao_2_online_rs():
    url = f"https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p={CHAVE_RS}|2|1|1|ABCDEF0123456789ABCDEF0123456789ABCDEF01"
    qr = parse_qr_nfce(url)
    assert qr.chave == CHAVE_RS
    assert qr.versao == 2
    assert qr.ambiente == 1
    assert qr.uf == "RS"
    assert qr.modelo == "65"
    assert qr.cnpj_emitente == "11111111000111"
    assert qr.ano_mes == "2026-10"
    assert qr.contingencia is False
    assert qr.pode_buscar_no_servidor is True
    assert qr.url == url


def test_qr_versao_2_contingencia():
    url = f"https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p={CHAVE_RS}|2|1|05|25.90|6a5a4a|1|HASH"
    qr = parse_qr_nfce(url)
    assert qr.versao == 2
    assert qr.contingencia is True


def test_qr_versao_3_curta_sc_nao_busca():
    url = f"https://sat.sef.sc.gov.br/nfce/consulta?p={CHAVE_SC}|3|1"
    qr = parse_qr_nfce(url)
    assert qr.versao == 3
    assert qr.uf == "SC"
    assert qr.contingencia is False
    assert qr.pode_buscar_no_servidor is False


def test_qr_versao_3_contingencia():
    url = f"https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p={CHAVE_RS}|3|1|05|25.90|0||ASSINATURA"
    qr = parse_qr_nfce(url)
    assert qr.versao == 3
    assert qr.contingencia is True


def test_qr_com_pipe_codificado_na_url():
    url = f"https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p={CHAVE_RS}%7C3%7C1"
    assert parse_qr_nfce(url).chave == CHAVE_RS


def test_so_a_chave_com_espacos():
    qr = parse_qr_nfce(" ".join(CHAVE_RS[i : i + 4] for i in range(0, 44, 4)))
    assert qr.chave == CHAVE_RS
    assert qr.versao is None
    assert qr.url is None
    assert qr.pode_buscar_no_servidor is False  # sem URL não há o que buscar


def test_url_rs_de_outro_host_nao_busca():
    url = f"https://evil.example.com/Dfe/QrCodeNFce?p={CHAVE_RS}|2|1|1|HASH"
    assert parse_qr_nfce(url).pode_buscar_no_servidor is False


@pytest.mark.parametrize(
    "entrada",
    [
        "",
        "https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce",
        f"https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p={CHAVE_RS[:-1]}9|2|1|1|H",
        "https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p=abc|2|1",
    ],
)
def test_entradas_invalidas(entrada):
    with pytest.raises(QrInvalido):
        parse_qr_nfce(entrada)
