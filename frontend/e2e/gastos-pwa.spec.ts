import type { Page } from "@playwright/test";
import { expect, test } from "./console";

async function entrarDemo(page: Page) {
  await page.goto("/entrar");
  await page.locator("main.auth").getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page).toHaveURL(/\/ler$/);
}

test("gastos: navega por mês e exporta CSV", async ({ page }) => {
  await entrarDemo(page);
  await page.goto("/gastos");
  const tela = page.getByRole("region", { name: "Meus gastos" });
  await expect(tela.getByRole("heading", { name: "Dezembro de 2026", level: 1 })).toBeVisible();
  const mes = tela.getByRole("group", { name: "Mês" });
  await expect(mes.getByRole("button", { name: "Próximo mês" })).toBeDisabled();

  const [download] = await Promise.all([page.waitForEvent("download"), tela.getByRole("button", { name: "Exportar CSV" }).click()]);
  expect(download.suggestedFilename()).toBe("notinha-gastos-2026-12.csv");
  const csv = Buffer.concat(await (await download.createReadStream()).toArray()).toString("utf8");
  expect(csv.charCodeAt(0)).toBe(0xfeff);
  expect(csv).toContain("resumo;total_ate_o_dia;1284,37;até o dia 21");
  expect(csv).toContain("categoria;Hortifruti;198,43;variação -6,30%");

  await mes.getByRole("button", { name: "Mês anterior" }).click();
  await expect(tela.getByRole("heading", { name: "Novembro de 2026", level: 1 })).toBeVisible();
  await expect(tela.getByText("em 11 notas lidas")).toBeVisible();
  await expect(mes.getByRole("button", { name: "Próximo mês" })).toBeEnabled();
  await mes.getByRole("button", { name: "Mês anterior" }).click();
  await mes.getByRole("button", { name: "Mês anterior" }).click();
  await expect(tela.getByRole("heading", { name: "Nenhuma nota em setembro de 2026" })).toBeVisible();
  await expect(tela.getByRole("button", { name: "Exportar CSV" })).toBeDisabled();
});

test("PWA: manifesto, ícones e página offline", async ({ page, request }) => {
  await page.goto("/entrar");
  await expect(page.locator('link[rel="manifest"]')).toHaveAttribute("href", /manifest/);
  const href = await page.locator('link[rel="manifest"]').getAttribute("href");
  const m = await (await request.get(href!)).json();
  expect(m).toMatchObject({ short_name: "Notinha", start_url: "/ler", display: "standalone", lang: "pt-BR" });
  expect(m.icons.map((i: { purpose: string; sizes: string }) => `${i.purpose} ${i.sizes}`)).toEqual(["any 192x192", "any 512x512", "maskable 192x192", "maskable 512x512"]);
  for (const i of m.icons) expect((await request.get(i.src)).headers()["content-type"]).toBe("image/png");
  const sw = await request.get("/sw.js");
  expect(sw.headers()["cache-control"]).toContain("no-cache");
  expect(await (await request.get("/offline.html")).text()).toContain("Sem conexão");
});

test("Ler nota: câmera direta só no celular", async ({ page, isMobile }) => {
  await entrarDemo(page);
  const botao = page.getByText("Tirar foto do cupom agora");
  if (!isMobile) {
    await expect(botao).toBeHidden();
    return;
  }
  await expect(botao).toBeVisible();
  await expect(page.locator("#arq-camera")).toHaveAttribute("capture", "environment");
  await expect(page.locator("#arq-camera")).toHaveAttribute("accept", "image/*");
  // a demo é só leitura: a foto da câmera recebe o mesmo aviso
  await page.locator("#arq-camera").setInputFiles({ name: "camera.jpg", mimeType: "image/jpeg", buffer: Buffer.from([0xff, 0xd8, 0xff]) });
  await expect(page.getByRole("alert").filter({ hasText: "só leitura" })).toBeVisible();
});
