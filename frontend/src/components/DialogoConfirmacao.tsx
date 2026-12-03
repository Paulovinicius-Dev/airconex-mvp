import { useEffect, useRef, type ReactNode } from "react";

interface Props {
  aberto: boolean;
  titulo: string;
  children: ReactNode;
  rotuloConfirmar: string;
  ocupado?: boolean;
  aoConfirmar: () => void;
  aoCancelar: () => void;
}

/**
 * Janela de confirmação com <dialog> nativo: prende o foco dentro dela,
 * fecha com Esc e devolve o foco ao elemento que a abriu.
 */
export function DialogoConfirmacao({ aberto, titulo, children, rotuloConfirmar, ocupado, aoConfirmar, aoCancelar }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const cancelarRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const dialogo = ref.current;
    if (!dialogo) return;
    if (aberto && !dialogo.open) {
      dialogo.showModal();
      cancelarRef.current?.focus();
    } else if (!aberto && dialogo.open) {
      dialogo.close();
    }
  }, [aberto]);

  return (
    <dialog
      ref={ref}
      className="dialogo"
      aria-labelledby="dialogo-titulo"
      aria-describedby="dialogo-corpo"
      onCancel={(e) => {
        e.preventDefault();
        aoCancelar();
      }}
    >
      <h2 id="dialogo-titulo">{titulo}</h2>
      <div id="dialogo-corpo">{children}</div>
      <div className="acoes">
        <button ref={cancelarRef} type="button" className="botao botao-secundario" onClick={aoCancelar}>
          Cancelar
        </button>
        <button type="button" className="botao" onClick={aoConfirmar} disabled={ocupado} aria-busy={ocupado}>
          {ocupado ? "Salvando…" : rotuloConfirmar}
        </button>
      </div>
    </dialog>
  );
}
