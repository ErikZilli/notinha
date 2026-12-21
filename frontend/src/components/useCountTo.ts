"use client";

import { useEffect, useRef, useState } from "react";

/** Número que anima até `alvo` (ease-out cúbico), como o countTo do mockup. */
export function useCountTo(alvo: number, ms = 350): number {
  const [valor, setValor] = useState(alvo);
  const atual = useRef(alvo);

  useEffect(() => {
    const de = atual.current;
    if (de === alvo) return;
    const t0 = performance.now();
    let raf = 0;
    const passo = (t: number) => {
      const p = Math.min(1, (t - t0) / ms);
      const e = 1 - Math.pow(1 - p, 3);
      atual.current = de + (alvo - de) * e;
      setValor(atual.current);
      if (p < 1) raf = requestAnimationFrame(passo);
    };
    raf = requestAnimationFrame(passo);
    return () => {
      cancelAnimationFrame(raf);
      atual.current = alvo;
      setValor(alvo);
    };
  }, [alvo, ms]);

  return valor;
}
