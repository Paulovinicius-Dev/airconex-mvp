import type { Parcela } from "../types";

/** Status sempre com texto + ícone + cor (não depende só da cor). */
export function StatusParcela({ parcela }: { parcela: Parcela }) {
  if (parcela.status === "paga") {
    return <span className="selo selo-sucesso"><span aria-hidden="true">✓</span> Paga</span>;
  }
  if (parcela.status === "cancelada") {
    return <span className="selo selo-neutro"><span aria-hidden="true">✕</span> Cancelada</span>;
  }
  if (parcela.dias_atraso > 0) {
    const dias = parcela.dias_atraso === 1 ? "1 dia" : `${parcela.dias_atraso} dias`;
    return <span className="selo selo-perigo"><span aria-hidden="true">⚠</span> Atrasada há {dias}</span>;
  }
  return <span className="selo selo-info"><span aria-hidden="true">🕒</span> A vencer</span>;
}
