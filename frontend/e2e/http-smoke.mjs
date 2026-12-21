// Conferência contra o backend real: rodar com o app em modo http na 3001 (API na 8001).
// node e2e/http-smoke.mjs
import { chromium } from "@playwright/test";
import path from "node:path";

// a 3000 é a instância de teste do Erik: os testes usam outra porta
const PORTA = process.env.PORT ?? 3001;

const out = path.resolve("e2e/prints");
const b = await chromium.launch();
const log = [];
for (const w of [1440, 390]) {
  const ctx = await b.newContext({ viewport: { width: w, height: w > 500 ? 900 : 844 }, locale: "pt-BR", timezoneId: "America/Sao_Paulo" });
  const p = await ctx.newPage();
  p.on("console", (m) => ["error", "warning"].includes(m.type()) && log.push(`${w} ${m.type()} ${m.text()}`));
  p.on("pageerror", (e) => log.push(`${w} pageerror ${e.message}`));
  const passo = (t) => console.log(`${w} ok: ${t}`);
  await p.goto(`http://localhost:${PORTA}/entrar`, { waitUntil: "networkidle" });
  const e = p.locator("main.auth");
  const email = `http-${Date.now()}@exemplo.com`;
  await e.getByLabel("Nome").fill("Teste Http");
  await e.getByLabel("E-mail").fill(email);
  await e.getByLabel("Senha").fill("senha-forte-77");
  await e.getByRole("button", { name: "Criar conta", exact: true }).last().click();
  await p.waitForURL(/\/ler/);
  passo("cadastro");
  const gal = p.getByRole("region", { name: /Teste com uma de verdade/ });
  await gal.getByRole("listitem").first().waitFor({ timeout: 15000 });
  passo(`galeria com ${await gal.getByRole("listitem").count()} exemplos`);
  await gal.screenshot({ path: `${out}/http-exemplos-${w}.png` });
  await gal.getByRole("button", { name: /Ler o exemplo: Desenvolvimento de software/ }).click();
  await p.waitForURL(/\/resultado/, { timeout: 30000 });
  await p.getByTestId("imposto-hoje").waitFor();
  await p.waitForTimeout(1200);
  await p.screenshot({ path: `${out}/http-resultado-nfse-${w}.png`, fullPage: true });
  passo(`NFS-e aberta: hoje ${await p.getByTestId("imposto-hoje").innerText()}, 2027 ${await p.getByTestId("imposto-2027").innerText()}`);
  await p.getByRole("button", { name: /presumido/i }).click();
  await p.waitForTimeout(1500);
  passo(`presumido: hoje ${await p.getByTestId("imposto-hoje").innerText()}`);
  // exportação: selo do motivo, exemplo público, sem imposto nos dois casos
  await p.goto(`http://localhost:${PORTA}/ler`);
  await gal.getByRole("button", { name: /Ler o exemplo: Exportação de fornos/ }).click();
  await p.waitForURL(/\/resultado/, { timeout: 30000 });
  const r = p.getByRole("region", { name: "Resultado da nota" });
  await r.getByTestId("imposto-hoje").waitFor();
  await p.waitForTimeout(1200);
  passo(`forno: selo origem "${await r.locator(".r-head .chip").innerText()}", selos ${JSON.stringify(await r.locator("table .chip").allInnerTexts())}`);
  passo(`forno: ${await r.locator(".diff").innerText()}`);
  passo(`forno: cabeçalho "${await r.locator(".r-head p").innerText()}"`);
  passo(`forno: categorias ${JSON.stringify((await r.locator(".split-l > div").allInnerTexts()).map((t) => t.replace(/\n/g, " ")))}`);
  passo(`forno: ${await r.locator(".fora-exp").innerText()}`);
  passo(`forno: premissas ${JSON.stringify(await r.locator(".prem li").allInnerTexts())}`);
  await p.screenshot({ path: `${out}/http-forno-${w}.png`, fullPage: true });
  // corrigir item pelo PATCH, com NCM da tabela oficial
  await r.getByRole("button", { name: /^Corrigir / }).first().click();
  const dlg = p.getByRole("dialog", { name: "Corrigir item" });
  await dlg.getByLabel("Nome").fill("Forno industrial TB2001210");
  const cb = dlg.getByRole("combobox", { name: "NCM (tabela oficial)" });
  await cb.fill("8514");
  await dlg.getByRole("listbox").getByRole("option").first().waitFor({ timeout: 10000 });
  passo(`busca NCM 8514: ${await dlg.getByRole("listbox").getByRole("option").count()} opções`);
  await dlg.getByRole("listbox").getByRole("option").first().click();
  await dlg.getByRole("button", { name: "Salvar correção" }).click();
  await r.locator(".corr-ok").waitFor({ timeout: 10000 });
  passo(`corrigir: ${await r.locator(".corr-ok").innerText()}`);
  // nota salva para a conta
  await p.goto(`http://localhost:${PORTA}/notas`);
  const t = p.getByRole("region", { name: "Minhas notas" });
  await t.getByRole("heading", { name: /notas?$/ }).first().waitFor({ timeout: 10000 }).catch(() => undefined);
  passo(`notas: ${await t.locator(".card-t h2, .empty h2").first().innerText()}`);
  await t.getByLabel("Buscar por loja ou produto").fill("desenvolvimento");
  await p.waitForTimeout(1200);
  passo(`busca "desenvolvimento": ${await t.locator(".card-t h2, .empty h2").first().innerText()}`);
  await t.getByLabel("Buscar por loja ou produto").fill("");
  await p.waitForTimeout(1000);
  // período: só dezembro de 2026 (o forno é de 2022 e fica de fora)
  await t.getByRole("group", { name: "Período" }).getByRole("button", { name: "Escolher datas" }).click();
  await t.getByLabel("De", { exact: true }).fill("2022-05-01");
  await t.getByLabel("Até", { exact: true }).fill("2022-05-31");
  await p.waitForTimeout(1200);
  passo(`período mai/2022: ${await t.locator(".card-t h2, .empty h2").first().innerText()}`);
  const [csv] = await Promise.all([p.waitForEvent("download"), t.getByRole("button", { name: "Exportar CSV" }).click()]);
  const texto = Buffer.concat(await (await csv.createReadStream()).toArray()).toString("utf8");
  passo(`CSV ${csv.suggestedFilename()}: ${texto.trim().split(/\r?\n/).length} linhas, 1ª item: ${texto.split(/\r?\n/)[1]?.slice(0, 90)}`);
  await t.getByRole("group", { name: "Período" }).getByRole("button", { name: "Tudo" }).click();
  await p.waitForTimeout(1000);
  // excluir com desfazer: desfaz uma vez, depois deixa o prazo passar
  await t.getByRole("button", { name: /^Excluir a nota/ }).first().click();
  await p.getByRole("button", { name: "Desfazer" }).click();
  passo(`desfazer: ${await t.getByRole("status").first().innerText()}`);
  const antes = await t.locator(".card-t h2").first().innerText();
  await t.getByRole("button", { name: /^Excluir a nota/ }).first().click();
  await p.waitForTimeout(7500);
  await p.reload();
  await p.waitForTimeout(1500);
  passo(`excluir: antes "${antes}", depois do prazo e recarregar "${await t.locator(".card-t h2, .empty h2").first().innerText()}"`);
  // conta
  await p.goto(`http://localhost:${PORTA}/conta`);
  const c = p.getByRole("region", { name: "Minha conta" });
  await c.getByLabel("Nome").waitFor();
  await c.getByLabel("Nome").fill("Teste Http Renomeado");
  await c.getByRole("button", { name: "Salvar dados" }).click();
  await c.getByRole("status").waitFor();
  passo(`nome: ${await c.getByRole("status").innerText()}`);
  await c.getByLabel("E-mail").fill(email.replace("http-", "http2-"));
  await c.getByLabel(/Senha atual \(para confirmar/).fill("errada-000");
  await c.getByRole("button", { name: "Salvar dados" }).click();
  await p.waitForTimeout(800);
  passo(`e-mail com senha errada: ${await c.locator(".alert, .okmsg").first().innerText()}`);
  await c.getByLabel(/Senha atual \(para confirmar/).fill("senha-forte-77");
  await c.getByRole("button", { name: "Salvar dados" }).click();
  await p.waitForTimeout(800);
  passo(`e-mail: ${await c.locator(".alert, .okmsg").first().innerText()}`);
  await c.getByLabel("Senha atual", { exact: true }).fill("senha-forte-77");
  await c.getByLabel("Nova senha", { exact: true }).fill("Girassol#Azul-7391");
  await c.getByLabel("Confirmar nova senha").fill("Girassol#Azul-7391");
  await c.getByRole("button", { name: "Trocar senha" }).click();
  await p.waitForTimeout(1000);
  passo(`senha: ${await c.locator("form").nth(1).locator(".alert, .okmsg").first().innerText()}`);
  // a sessão nova continua valendo depois da troca
  await p.goto(`http://localhost:${PORTA}/gastos`);
  await p.waitForTimeout(1500);
  passo(`depois da troca, url ${new URL(p.url()).pathname}`);
  await p.goto(`http://localhost:${PORTA}/conta`);
  await c.getByLabel("Sua senha, para confirmar").fill("Girassol#Azul-7391");
  await c.getByRole("button", { name: "Excluir conta e notas" }).click();
  await p.waitForURL(/\/entrar/);
  passo(`excluir conta: ${await p.locator("main.auth").getByRole("status").innerText()}`);
  // demo
  await p.locator("main.auth").getByRole("button", { name: /Testar sem cadastro/ }).click();
  await p.waitForURL(/\/ler/);
  await p.goto(`http://localhost:${PORTA}/conta`);
  await c.getByRole("note").waitFor();
  passo(`demo: nome desabilitado = ${await c.getByLabel("Nome").isDisabled()}`);
  await p.screenshot({ path: `${out}/http-conta-demo-${w}.png`, fullPage: true });
  await ctx.close();
}
await b.close();
console.log(log.length ? log.join("\n") : "console limpo");
