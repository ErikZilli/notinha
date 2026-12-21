import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Notinha: suas notas fiscais organizadas",
    short_name: "Notinha",
    description: "Lê cupom fiscal e nota, organiza os gastos e estima o imposto federal hoje x 2027. Projeto de portfólio.",
    lang: "pt-BR",
    start_url: "/ler",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: "#f4f6fb",
    theme_color: "#0a0f1d",
    categories: ["finance", "productivity"],
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icon-maskable-192.png", sizes: "192x192", type: "image/png", purpose: "maskable" },
      { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    shortcuts: [
      { name: "Ler nota", url: "/ler", icons: [{ src: "/icon-192.png", sizes: "192x192" }] },
      { name: "Meus gastos", url: "/gastos", icons: [{ src: "/icon-192.png", sizes: "192x192" }] },
    ],
  };
}
