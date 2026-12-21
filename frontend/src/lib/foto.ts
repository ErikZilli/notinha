/**
 * Foto do celular costuma ter 3 a 8 MB: reduz no navegador antes de enviar
 * (lado maior até 2000 px, JPEG 0,85), o que mantém o cupom legível para a leitura.
 */
const LADO_MAX = 2000;
const LIMITE_SEM_MEXER = 1.5 * 1024 * 1024;

export async function prepararFoto(f: File): Promise<File> {
  if (f.size <= LIMITE_SEM_MEXER || !f.type.startsWith("image/") || typeof createImageBitmap !== "function") return f;
  try {
    const img = await createImageBitmap(f, { imageOrientation: "from-image" });
    const k = Math.min(1, LADO_MAX / Math.max(img.width, img.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(img.width * k);
    canvas.height = Math.round(img.height * k);
    canvas.getContext("2d")?.drawImage(img, 0, 0, canvas.width, canvas.height);
    img.close();
    const blob = await new Promise<Blob | null>((r) => canvas.toBlob(r, "image/jpeg", 0.85));
    if (!blob || blob.size >= f.size) return f;
    return new File([blob], f.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" });
  } catch {
    return f; // formato que o navegador não decodifica (ex.: HEIC no Chrome): manda como está
  }
}
