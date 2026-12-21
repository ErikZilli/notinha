import Link from "next/link";
import { Logo } from "@/components/Icons";

export default function NaoEncontrada() {
  return (
    <main className="nf">
      <Logo />
      <p className="nf-cod">404</p>
      <h1>Essa página não existe</h1>
      <p>O endereço pode ter mudado ou foi digitado errado.</p>
      <Link href="/ler" className="btn btn-primary">
        Voltar para o Notinha
      </Link>
    </main>
  );
}
