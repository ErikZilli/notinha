"""Por que um item paga (ou não) imposto: motivo distinto para cada caso, hoje e em 2027."""
from decimal import Decimal

from app.models import MotivoTratamento

EXPORTACAO_CCT = {"410004", "410013", "410027", "550001", "550021"}
# CST de PIS/Cofins sem débito na saída: 04 monofásico (revenda), 05 substituição, 06 alíquota zero,
# 07 isenta, 08 sem incidência, 09 suspensão.
CST_PIS_SEM_DEBITO = {"04", "05", "06", "07", "08", "09"}

_POR_CCT: dict[str, tuple[str, str, str]] = {
    "200003": ("cesta_basica", "cesta básica", "Produto da Cesta Básica Nacional (Anexo I): CBS e IBS zerados."),
    "200014": ("hortifruti", "hortifrúti e ovos", "Hortícolas, frutas e ovos (Anexo XV): CBS e IBS zerados."),
    "200013": ("absorventes", "absorventes", "Absorventes e tampões higiênicos: CBS e IBS zerados."),
    "200032": ("medicamentos", "medicamento", "Medicamento registrado na Anvisa: CBS e IBS reduzidos."),
    "200009": ("medicamentos", "medicamento", "Medicamento registrado na Anvisa: CBS e IBS reduzidos."),
    "200034": ("alimentos_reducao_60", "alimento, redução de 60%", "Alimento do Anexo VII: CBS e IBS com redução de 60%."),
    "200035": ("higiene_limpeza_reducao_60", "higiene e limpeza, redução de 60%",
               "Higiene pessoal e limpeza do Anexo VIII: CBS e IBS com redução de 60%."),
    "200030": ("dispositivos_medicos", "dispositivo médico", "Dispositivo médico: CBS e IBS reduzidos."),
    "200004": ("dispositivos_medicos", "dispositivo médico", "Dispositivo médico: CBS e IBS reduzidos."),
}


def _pct(v: Decimal) -> str:
    return f"{v.normalize():f}".replace(".", ",")


def motivo_2027(cst: str | None, c_class_trib: str | None, cfop: str | None, tratamento: str | None,
                reducao: Decimal | None) -> MotivoTratamento | None:
    if tratamento is None:
        return None
    if (cfop or "").startswith("7") or c_class_trib in EXPORTACAO_CCT:
        return MotivoTratamento(codigo="exportacao_imune", rotulo="exportação, imune",
                                detalhe="Venda para o exterior: imune a CBS e IBS.")
    if tratamento == "seletivo":
        return MotivoTratamento(codigo="seletivo", rotulo="Imposto Seletivo",
                                detalhe="Produto sujeito ao Imposto Seletivo, além de CBS e IBS.")
    if cst == "410":
        return MotivoTratamento(codigo="imune", rotulo="imune", detalhe="Operação imune ou sem incidência de CBS e IBS.")
    if cst == "400":
        return MotivoTratamento(codigo="isento", rotulo="isento", detalhe="Operação isenta de CBS e IBS.")
    if cst == "550":
        return MotivoTratamento(codigo="suspensao", rotulo="suspenso", detalhe="CBS e IBS suspensos nesta operação.")
    if c_class_trib in _POR_CCT:
        codigo, rotulo, detalhe = _POR_CCT[c_class_trib]
        return MotivoTratamento(codigo=codigo, rotulo=rotulo, detalhe=detalhe)
    if tratamento == "reduzida" and reducao is not None:
        r = _pct(reducao)
        return MotivoTratamento(codigo=f"reducao_{r.replace(',', '_')}", rotulo=f"redução de {r}%",
                                detalhe=f"CBS e IBS com redução de {r}% na alíquota.")
    if tratamento == "zero":
        return MotivoTratamento(codigo="aliquota_zero", rotulo="alíquota zero", detalhe="CBS e IBS com alíquota zero.")
    return MotivoTratamento(codigo="padrao", rotulo="alíquota cheia", detalhe="CBS e IBS com alíquota cheia.")


def hoje_sem_debito(cfop: str | None, cst_pis: str | None) -> str | None:
    """Motivo de PIS/Cofins zero hoje pelo que a própria nota diz, ou None."""
    if (cfop or "").startswith("7"):
        return "Exportação: imune a PIS/Cofins hoje."
    if cst_pis in CST_PIS_SEM_DEBITO:
        return f"PIS/Cofins sem débito hoje (CST {cst_pis} na nota)."
    return None
