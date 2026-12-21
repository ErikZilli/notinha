import { expect, test } from "./console";

test("exemplo público: um clique lê a nota e abre o Resultado", async ({ page }) => {
  await page.goto("/entrar");
  await page.locator("main.auth").getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page).toHaveURL(/\/ler$/);

  const galeria = page.getByRole("region", { name: /Teste com uma de verdade/ });
  await expect(galeria.getByRole("listitem")).toHaveCount(3);
  const cartao = galeria.getByRole("listitem").filter({ hasText: "Alimentos naturais para revenda" });
  await expect(cartao).toContainText("NF-e");
  await expect(cartao).toContainText("akretion/nfelib");
  await expect(cartao).toContainText("cesta básica");
  await expect(cartao.getByRole("link", { name: /akretion\/nfelib/ })).toHaveAttribute("target", "_blank");

  await cartao.getByRole("button", { name: /Ler o exemplo/ }).click();
  await expect(page).toHaveURL(/\/resultado$/);
  const tela = page.getByRole("region", { name: /Resultado/ });
  await expect(tela.getByText("Alimentos Ltda.").first()).toBeVisible();
  await expect(tela.getByRole("cell", { name: /Quinoa 100g \(2x50g\)/ }).first()).toBeVisible();

  // trocar o regime recalcula o mesmo exemplo público, sem voltar para o cupom fictício
  const hoje = await tela.getByTestId("imposto-hoje").innerText();
  await tela.getByRole("button", { name: /presumido/i }).click();
  await expect(tela.getByTestId("imposto-hoje")).not.toHaveText(hoje);
  await expect(tela.getByText("Alimentos Ltda.").first()).toBeVisible();
});
