"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Icon } from "@/components/Icons";
import { ExemplosPublicos } from "@/components/ExemplosPublicos";
import { ChavePainel } from "@/components/ChavePainel";
import { Leitura } from "@/components/Leitura";
import { CHAVE_GIRASSOL, CHAVE_SP } from "@/lib/api/fixtures";
import { dvConfere, mascarar, soDigitos } from "@/lib/chave";
import { prepararFoto } from "@/lib/foto";
import { api, ApiError, type NotaResultado } from "@/lib/api";
import { gravarNotaAtual, useNotaAtual, useSessao } from "@/lib/sessao";

const MAX_BYTES = 5 * 1024 * 1024;

export default function LerNota() {
  const router = useRouter();
  const sessao = useSessao();
  const nota = useNotaAtual();
  const [lendo, setLendo] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [arquivo, setArquivo] = useState<string | null>(null);
  const [arrastando, setArrastando] = useState(false);
  const [qrAberto, setQrAberto] = useState(false);
  const [chaveAberta, setChaveAberta] = useState(false);
  const [chave, setChave] = useState("");
  const [parcial, setParcial] = useState<NotaResultado | null>(null);
  const pediuExemplo = useRef(false);

  const token = sessao?.token;

  // primeira visita: mostra a nota de exemplo sendo lida, como no mockup
  useEffect(() => {
    if (!token || nota !== null || pediuExemplo.current) return;
    pediuExemplo.current = true;
    api
      .lerExemplo(token)
      .then(gravarNotaAtual)
      .catch((e: unknown) => setErro(e instanceof ApiError ? e.message : "Não consegui carregar a nota de exemplo."));
  }, [token, nota]);

  async function ler(nome: string, acao: () => Promise<NotaResultado>) {
    setErro(null);
    setLendo(nome);
    try {
      const r = await acao();
      setArquivo(nome);
      if (r.status === "parcial") {
        setParcial(r);
      } else {
        setParcial(null);
        gravarNotaAtual(r);
      }
    } catch (e) {
      setErro(e instanceof ApiError ? e.message : "Não consegui ler essa nota. Tente de novo.");
    } finally {
      setLendo(null);
    }
  }

  async function lerArquivo(bruto: File | undefined, tipo: "foto" | "xml") {
    if (!bruto || !token) return;
    const ehXml = tipo === "xml" || /\.xml$/i.test(bruto.name) || bruto.type.includes("xml");
    if (!ehXml && !bruto.type.startsWith("image/")) {
      setErro("Envie uma imagem do cupom (JPG ou PNG) ou o XML da nota.");
      return;
    }
    const f = ehXml ? bruto : await prepararFoto(bruto);
    if (f.size > MAX_BYTES) {
      setErro("O arquivo passa de 5 MB. Envie uma foto menor.");
      return;
    }
    void ler(f.name, () => (ehXml ? api.lerXml(token, f) : api.lerFoto(token, f)));
  }

  function enviarQr(ev: FormEvent<HTMLFormElement>) {
    ev.preventDefault();
    const url = String(new FormData(ev.currentTarget).get("url") ?? "").trim();
    if (!url || !token) return;
    void ler("link do QR code", () => api.lerQr(token, url));
  }

  function enviarChave(ev: FormEvent<HTMLFormElement>) {
    ev.preventDefault();
    if (!token || !dvConfere(chave)) return;
    void ler("chave de acesso", () => api.lerChave(token, soDigitos(chave)));
  }
  const digitos = soDigitos(chave).length;
  const chaveOk = digitos === 44 && dvConfere(chave);

  const exemplo = nota?.id === null;
  const nomeArquivo =
    arquivo ?? (exemplo ? (nota?.nota.emitente.nome === "Mercado Girassol" ? "cupom-girassol.jpg" : "nota de exemplo") : nota ? "nota lida" : null);

  return (
    <section className="screen" aria-label="Ler nota">
      <div className="ph">
        <div>
          <div className="kick">Nova nota</div>
          <h1>Tire a foto. A gente organiza.</h1>
          <p>Cupom fiscal, XML da nota ou o link do QR code. Em segundos vira lista, categoria e imposto.</p>
        </div>
      </div>

      <div className="inputs">
        <label
          className={`drop${arrastando ? " over" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setArrastando(true);
          }}
          onDragLeave={() => setArrastando(false)}
          onDrop={(e) => {
            e.preventDefault();
            setArrastando(false);
            lerArquivo(e.dataTransfer.files[0], "foto");
          }}
        >
          <input id="arq-foto" type="file" accept="image/*" aria-label="Foto do cupom" onChange={(e) => lerArquivo(e.target.files?.[0], "foto")} />
          <div className="drop-ic">
            <Icon id="i-camera" />
          </div>
          <div>
            <b className="so-desk">Arraste a foto do cupom</b>
            <b className="so-cel">Escolher foto da galeria</b>
            <span className="so-desk">ou clique para escolher o arquivo</span>
            <span className="so-cel">ou use a câmera logo abaixo</span>
          </div>
          {(lendo || nomeArquivo) && (
            <div className="file">
              <div className="thumb" />
              {lendo ?? nomeArquivo}
              {lendo ? <span className="spin" aria-label="Lendo" /> : <Icon id="i-check" className="ok" size={16} />}
            </div>
          )}
        </label>
        <div className="cam so-cel">
          <input
            id="arq-camera"
            className="sr-only"
            type="file"
            accept="image/*"
            capture="environment"
            onChange={(e) => {
              void lerArquivo(e.target.files?.[0], "foto");
              e.target.value = "";
            }}
          />
          <label htmlFor="arq-camera" className="btn btn-lime cam-btn">
            <Icon id="i-camera" size={19} />
            Tirar foto do cupom agora
          </label>
        </div>
        <div className="alts">
          <label className="alt">
            <input id="arq-xml" type="file" accept=".xml,text/xml,application/xml" aria-label="XML da NF-e" onChange={(e) => lerArquivo(e.target.files?.[0], "xml")} />
            <Icon id="i-code" />
            <b>XML da NF-e</b>
            <span>nota de fornecedor</span>
          </label>
          <button type="button" className="alt" aria-expanded={qrAberto} onClick={() => setQrAberto((v) => !v)}>
            <Icon id="i-qr" />
            <b>Link do QR code</b>
            <span>NFC-e do RS</span>
          </button>
          <button type="button" className="alt" aria-expanded={chaveAberta} onClick={() => setChaveAberta((v) => !v)}>
            <Icon id="i-receipt" />
            <b>Chave de 44 dígitos</b>
            <span>NF-e ou NFC-e</span>
          </button>
        </div>
      </div>

      {qrAberto && (
        <form className="qrform" onSubmit={enviarQr}>
          <label htmlFor="url-qr" className="sr-only">
            Link do QR code da NFC-e
          </label>
          <input id="url-qr" name="url" type="url" required placeholder="Cole o link do QR code (NFC-e do RS)" />
          <button className="btn btn-primary" type="submit" disabled={lendo !== null}>
            Ler link
          </button>
        </form>
      )}

      {chaveAberta && (
        <form className="qrform kform" onSubmit={enviarChave}>
          <label htmlFor="chave" className="sr-only">
            Chave de acesso de 44 dígitos
          </label>
          <textarea
            id="chave"
            className="mono"
            rows={1}
            inputMode="numeric"
            autoComplete="off"
            spellCheck={false}
            value={chave}
            onChange={(e) => setChave(mascarar(e.target.value))}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                e.currentTarget.form?.requestSubmit();
              }
            }}
            placeholder="0000 0000 0000 0000 0000 0000 0000 0000 0000 0000 0000"
            aria-describedby="chave-st"
          />
          <button className="btn btn-primary" type="submit" disabled={!chaveOk || lendo !== null}>
            Consultar chave
          </button>
          <p id="chave-st" className={`kf-st${digitos === 44 ? (chaveOk ? " ok" : " bad") : ""}`} aria-live="polite">
            {digitos < 44 ? `${digitos} de 44 dígitos` : chaveOk ? "Dígito verificador confere" : "Dígito verificador não confere. Confira a chave."}
          </p>
          <div className="kf-ex">
            Testar com:
            <button type="button" onClick={() => setChave(mascarar(CHAVE_GIRASSOL))}>NFC-e do RS (fictícia)</button>
            <button type="button" onClick={() => setChave(mascarar(CHAVE_SP))}>NF-e de SP (fictícia)</button>
          </div>
        </form>
      )}

      {erro && (
        <div className="alert" role="alert">
          <Icon id="i-alert" size={17} />
          {erro}
        </div>
      )}

      {parcial?.chave_info ? (
        <ChavePainel info={parcial.chave_info} resultado={parcial} idFoto="arq-foto" idXml="arq-xml" />
      ) : nota?.chave_info ? (
        <ChavePainel info={nota.chave_info} resultado={nota} idFoto="arq-foto" idXml="arq-xml" />
      ) : null}

      {parcial ? null : nota ? (
        <Leitura key={`${nota.id}-${nota.criado_em}-${nota.impostos?.premissas.regime}`} resultado={nota} onVerResultado={() => router.push("/resultado")} />
      ) : (
        <div className="stage" aria-busy="true" />
      )}

      {token && <ExemplosPublicos token={token} />}
    </section>
  );
}
