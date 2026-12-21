// Prints do mockup e do app lado a lado: node e2e/prints.mjs (com o dev server rodando na 3000)
// node e2e/prints.mjs app  pula o mockup
import { chromium } from "@playwright/test";
import path from "node:path";

// a 3000 é a instância de teste do Erik: os testes usam outra porta
const PORTA = process.env.PORT ?? 3001;
import { pathToFileURL } from "node:url";

const out = path.resolve("e2e/prints");
const mock = pathToFileURL(path.resolve("../design/mockup.html")).href;
const larguras = [1440, 390];
const browser = await chromium.launch();
// caret "initial": o padrão do Playwright põe caret-color inline nos inputs e, se o print sai antes
// da hidratação, o React acusa diferença entre servidor e cliente
const foto = async (page, nome) => (await page.evaluate(() => window.scrollTo(0, 0)), page.screenshot({ path: `${out}/${nome}.png`, fullPage: true, caret: "initial" }));

for (const w of larguras) {
  const ctx = await browser.newContext({ viewport: { width: w, height: w > 500 ? 900 : 844 }, deviceScaleFactor: 1, locale: "pt-BR", timezoneId: "America/Sao_Paulo" });
  const page = await ctx.newPage();
  // mockup
  for (const tela of process.argv.includes("app") ? [] : ["ler", "resultado", "gastos"]) {
    await page.goto(`${mock}#${tela}`);
    await page.reload();
    await page.waitForTimeout(tela === "ler" ? 6500 : 2000);
    await foto(page, `mockup-${tela}-${w}`);
  }
  // app
  await page.goto(`http://localhost:${PORTA}/entrar`, { waitUntil: "networkidle" });
  await page.getByRole("button", { name: /Testar sem cadastro/ }).waitFor();
  await foto(page, `app-entrar-${w}`);
  await page.getByRole("button", { name: /Testar sem cadastro/ }).click();
  await page.getByRole("heading", { name: /Pronto\./ }).waitFor({ timeout: 20000 });
  await page.waitForTimeout(600);
  await foto(page, `app-ler-${w}`);
  const galeria = page.getByRole("region", { name: /Teste com uma de verdade/ });
  await galeria.getByRole("listitem").first().waitFor();
  await galeria.screenshot({ path: `${out}/app-exemplos-${w}.png` });
  await page.getByRole("button", { name: /Chave de 44 dígitos/ }).click();
  await page.getByRole("button", { name: "NF-e de SP (fictícia)" }).click();
  await page.getByRole("button", { name: "Consultar chave" }).click();
  await page.getByRole("region", { name: "O que a chave revela" }).waitFor();
  await page.waitForTimeout(500);
  await foto(page, `app-chave-parcial-${w}`);
  await page.getByRole("button", { name: "NFC-e do RS (fictícia)" }).click();
  await page.getByRole("button", { name: "Consultar chave" }).click();
  await page.getByRole("heading", { name: /Pronto\./ }).waitFor({ timeout: 20000 });
  await page.waitForTimeout(600);
  await foto(page, `app-chave-completa-${w}`);
  await page.getByRole("button", { name: "Ver resultado" }).click();
  await page.waitForURL(/resultado/);
  await page.waitForTimeout(1500);
  await foto(page, `app-resultado-${w}`);
  await page.goto(`http://localhost:${PORTA}/gastos`);
  await page.getByRole("heading", { name: "Preço do mesmo produto" }).waitFor();
  await page.waitForTimeout(1800);
  await foto(page, `app-gastos-${w}`);
  await page.goto(`http://localhost:${PORTA}/conta`);
  await page.getByRole("note").filter({ hasText: "conta de demonstração" }).waitFor();
  await page.waitForTimeout(400);
  await foto(page, `app-conta-demo-${w}`);
  await page.goto(`http://localhost:${PORTA}/notas`);
  await page.getByRole("button", { name: /^Abrir a nota de / }).first().waitFor();
  await foto(page, `app-notas-${w}`);
  await page.getByRole("group", { name: "Período" }).getByRole("button", { name: "Escolher datas" }).click();
  await page.getByLabel("De", { exact: true }).fill("2026-11-01");
  await page.getByLabel("Até", { exact: true }).fill("2026-11-30");
  await page.getByRole("heading", { name: "11 notas" }).waitFor();
  await foto(page, `app-notas-periodo-${w}`);
  await page.goto(`http://localhost:${PORTA}/gastos`);
  await page.getByRole("button", { name: "Mês anterior" }).click();
  await page.getByRole("heading", { name: "Novembro de 2026", level: 1 }).waitFor();
  await page.waitForTimeout(1500);
  await foto(page, `app-gastos-novembro-${w}`);
  await page.goto(`http://localhost:${PORTA}/nao-existe`);
  await page.getByRole("heading", { name: "Essa página não existe" }).waitFor();
  await foto(page, `app-404-${w}`);
  await page.goto(`http://localhost:${PORTA}/ler`);
  await page.getByRole("button", { name: /Ler o exemplo: Exportação/ }).click();
  await page.waitForURL(/resultado/);
  await page.waitForTimeout(1500);
  await foto(page, `app-resultado-exemplo-${w}`);
  await ctx.close();

  // conta de verdade (cadastro novo), com o medidor de força aparecendo
  const ctx2 = await browser.newContext({ viewport: { width: w, height: w > 500 ? 900 : 844 }, deviceScaleFactor: 1, locale: "pt-BR", timezoneId: "America/Sao_Paulo" });
  const p2 = await ctx2.newPage();
  await p2.goto(`http://localhost:${PORTA}/entrar`, { waitUntil: "networkidle" });
  await p2.getByLabel("Nome").fill("Marina Souza");
  await p2.getByLabel("E-mail").fill(`marina-${Date.now()}@exemplo.com`);
  await p2.getByLabel("Senha").fill("minha-senha-123");
  await p2.locator("main.auth").getByRole("button", { name: "Criar conta", exact: true }).last().click();
  await p2.waitForURL(/\/ler/);
  await p2.goto(`http://localhost:${PORTA}/conta`);
  const c = p2.getByRole("region", { name: "Minha conta" });
  await c.getByLabel("Senha atual", { exact: true }).fill("minha-senha-123");
  await c.getByLabel("Nova senha", { exact: true }).fill("Girassol#Azul");
  await c.getByLabel("Confirmar nova senha").fill("Girassol#Az");
  await p2.waitForTimeout(400);
  await foto(p2, `app-conta-${w}`);
  // corrigir item numa nota da conta
  await p2.goto(`http://localhost:${PORTA}/ler`);
  await p2.locator("#arq-xml").setInputFiles({ name: "nota.xml", mimeType: "text/xml", buffer: Buffer.from("<nfeProc/>") });
  await p2.getByText("nota.xml", { exact: true }).waitFor({ timeout: 20000 });
  await p2.getByRole("heading", { name: /Pronto\./ }).waitFor({ timeout: 20000 });
  if (w < 500) await foto(p2, `app-ler-camera-${w}`);
  await p2.getByRole("button", { name: "Ver resultado" }).click();
  await p2.waitForURL(/resultado/);
  await p2.waitForTimeout(800);
  await p2.getByRole("button", { name: "Corrigir Biscoito recheado (130 g)" }).click();
  const dlg = p2.getByRole("dialog", { name: "Corrigir item" });
  await dlg.getByLabel("Nome").fill("Biscoito de chocolate (130 g)");
  await dlg.getByRole("combobox", { name: "NCM (tabela oficial)" }).fill("biscoito");
  await dlg.getByRole("listbox").waitFor();
  await p2.waitForTimeout(300);
  await p2.screenshot({ path: `${out}/app-corrigir-${w}.png`, caret: "initial" });
  await dlg.getByRole("listbox").getByRole("option").first().click();
  await dlg.getByRole("button", { name: "Salvar correção" }).click();
  await p2.getByRole("status").filter({ hasText: "corrigido" }).waitFor();
  await foto(p2, `app-corrigido-${w}`);
  // desfazer exclusão
  await p2.goto(`http://localhost:${PORTA}/notas`);
  await p2.getByRole("button", { name: /^Excluir a nota de / }).click();
  await p2.getByRole("button", { name: "Desfazer" }).waitFor();
  await p2.screenshot({ path: `${out}/app-desfazer-${w}.png`, caret: "initial" });
  await p2.getByRole("button", { name: "Desfazer" }).click();
  await ctx2.close();
}
await browser.close();
console.log("prints em", out);
