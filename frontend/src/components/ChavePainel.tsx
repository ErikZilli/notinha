"use client";

import { Icon } from "@/components/Icons";
import type { ChaveInfo, NotaResultado } from "@/lib/api/types";
import { PARTES, UFS, fmtCnpj } from "@/lib/chave";
import { mesCurto, nomeMes } from "@/lib/format";

const COR: Record<string, string> = {
  uf: "var(--lime)",
  aamm: "#8f9bff",
  cnpj: "#ff9ea1",
  modelo: "#7fe0ad",
  serie: "#ffd76a",
  numero: "#c3a6ff",
  emissao: "#8b93a8",
  codigo: "#5d6885",
  dv: "var(--lime)",
};

/** Painel escuro (mesmo nível do palco de leitura): a chave fatiada e o que cada parte diz. */
export function ChavePainel({ info, resultado, idFoto, idXml }: { info: ChaveInfo; resultado: NotaResultado; idFoto: string; idXml: string }) {
  const completa = resultado.status === "processada";
  const [ano, mes] = info.ano_mes.split("-").map(Number);
  const uf = UFS[info.codigo_uf];
  const empresa = resultado.nota.emitente.nome;

  const campos: { rot: string; val: string; cor: string; largo?: boolean }[] = [
    { rot: "UF", val: uf ? `${uf[0]} · ${uf[1]}` : info.codigo_uf, cor: COR.uf },
    { rot: "Emitida em", val: `${mesCurto(mes)}/${ano}`, cor: COR.aamm },
    { rot: "Modelo", val: `${info.modelo} · ${info.tipo_documento}`, cor: COR.modelo },
    { rot: "Série", val: info.serie, cor: COR.serie },
    { rot: "Número", val: info.numero, cor: COR.numero },
    { rot: "Dígito verificador", val: `${info.dv} · ${info.dv_valido ? "válido" : "não confere"}`, cor: COR.dv },
    { rot: "Emitente", val: `${fmtCnpj(info.cnpj)}${empresa ? ` · ${empresa}` : " · empresa não encontrada"}`, cor: COR.cnpj, largo: true },
  ];

  return (
    <section className="kpanel" aria-label="O que a chave revela">
      <div className="kp-head">
        <div>
          <div className="stage-tag kp-tag">
            <span className="live" />O que a chave revela
          </div>
          <h2>
            <em>{info.tipo_documento}</em> {uf ? `${uf[1].startsWith("Rio") || uf[1].startsWith("Espírito") || uf[1].startsWith("Distrito") ? "do" : "de"} ${uf[1]}` : ""}, {nomeMes(mes)} de {ano}
          </h2>
        </div>
        <span className={`kp-st${completa ? " ok" : ""}`}>
          <Icon id={completa ? "i-check" : "i-alert"} size={15} />
          {completa ? "Nota completa no SVRS" : "Só a chave"}
        </span>
      </div>

      <div className="kp-key" aria-label={`Chave ${info.chave}`}>
        {PARTES.map((p) => (
          <div key={p.chave} className="kp-seg" style={{ ["--c" as string]: COR[p.chave] }}>
            <span className="mono">{info.chave.slice(p.ini, p.fim)}</span>
            <small>{p.nome}</small>
          </div>
        ))}
      </div>

      <dl className="kp-grid">
        {campos.map((c) => (
          <div key={c.rot} className={c.largo ? "largo" : undefined} style={{ ["--c" as string]: c.cor }}>
            <dt>{c.rot}</dt>
            <dd>{c.val}</dd>
          </div>
        ))}
      </dl>

      <div className="kp-foot">
        {completa ? (
          <p>
            <Icon id="i-check" size={16} />
            É uma NFC-e do RS: buscamos a nota pública no SVRS. Os itens estão logo abaixo.
          </p>
        ) : (
          <>
            <p>
              A chave diz quem emitiu, quando e o número da nota, mas não traz os itens. Para ver produtos, categorias e impostos, mande a foto do cupom ou o
              XML.
            </p>
            <div className="kp-acts">
              <label htmlFor={idFoto} className="btn btn-lime">
                <Icon id="i-camera" size={17} />
                Enviar foto do cupom
              </label>
              <label htmlFor={idXml} className="btn kp-ghost">
                <Icon id="i-code" size={17} />
                Enviar XML
              </label>
            </div>
          </>
        )}
      </div>
    </section>
  );
}
