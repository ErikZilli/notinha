/** Força da senha de 0 a 4, sem biblioteca: tamanho, variedade e senhas óbvias. */
const OBVIAS = ["123456", "12345678", "senha", "password", "qwerty", "abc123", "111111", "notinha", "brasil"];

export interface Forca {
  nivel: 0 | 1 | 2 | 3 | 4;
  rotulo: string;
  dica: string;
}

export function forcaSenha(s: string, extras: string[] = []): Forca {
  if (!s) return { nivel: 0, rotulo: "", dica: "Use pelo menos 8 caracteres." };
  const baixa = s.toLowerCase();
  const pessoal = extras.filter((x) => x.length >= 3).some((x) => baixa.includes(x.toLowerCase()));
  if (s.length < 8) return { nivel: 1, rotulo: "Fraca", dica: `Faltam ${8 - s.length} caracteres para o mínimo de 8.` };
  if (OBVIAS.some((o) => baixa.includes(o)) || /^(.)\1+$/.test(s) || pessoal) {
    return { nivel: 1, rotulo: "Fraca", dica: pessoal ? "Evite usar seu nome ou e-mail na senha." : "Essa senha é fácil de adivinhar." };
  }
  const tipos = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(s)).length;
  let pts = (s.length >= 12 ? 2 : 1) + (tipos >= 3 ? 2 : tipos === 2 ? 1 : 0);
  if (s.length >= 16) pts += 1;
  const nivel = Math.min(4, Math.max(2, pts)) as Forca["nivel"];
  const rotulos = { 2: "Média", 3: "Forte", 4: "Muito forte" } as const;
  const dica = nivel >= 4 ? "Ótima senha." : s.length < 12 ? "Com 12 ou mais caracteres fica bem mais forte." : "Misture letras, números e símbolos.";
  return { nivel, rotulo: rotulos[nivel as 2 | 3 | 4], dica };
}
