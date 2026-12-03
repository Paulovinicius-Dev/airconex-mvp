import type { ReactNode } from "react";

type Tipo = "erro" | "sucesso" | "info";

const ICONE: Record<Tipo, string> = { erro: "⚠", sucesso: "✓", info: "ℹ" };

/**
 * Faixa de mensagem. Fica sempre no DOM para que o leitor de tela anuncie
 * as mudanças (aria-live); erros usam role="alert" (assertivo).
 */
export function Aviso({ tipo, children }: { tipo: Tipo; children?: ReactNode }) {
  const vazio = children === null || children === undefined || children === "" || children === false;
  return (
    <div
      role={tipo === "erro" ? "alert" : "status"}
      aria-live={tipo === "erro" ? "assertive" : "polite"}
      className={vazio ? "aviso-vazio" : `aviso aviso-${tipo}`}
    >
      {!vazio && (
        <>
          <span aria-hidden="true">{ICONE[tipo]} </span>
          {children}
        </>
      )}
    </div>
  );
}
