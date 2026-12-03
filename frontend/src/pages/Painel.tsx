import { useEffect, useState } from "react";
import { api } from "../api";
import { Aviso } from "../components/Aviso";
import { StatusParcela } from "../components/StatusParcela";
import { formatarData, formatarMoeda } from "../formato";
import type { Parcela, Resumo } from "../types";

function plural(n: number | undefined, singular: string, pluralTexto: string): string {
  return n === 1 ? singular : pluralTexto;
}

export function Painel({ irPara }: { irPara: (rota: string) => void }) {
  const [resumo, setResumo] = useState<Resumo | null>(null);
  const [proximas, setProximas] = useState<Parcela[]>([]);
  const [erro, setErro] = useState("");

  useEffect(() => {
    Promise.all([api<Resumo>("/parcelas/resumo"), api<Parcela[]>("/parcelas?filtro=a_vencer&limite=10")])
      .then(([r, p]) => {
        setResumo(r);
        setProximas(p);
      })
      .catch((e: Error) => setErro(e.message));
  }, []);

  return (
    <>
      <div className="titulo-linha">
        <h1>Painel</h1>
        <button type="button" className="botao" onClick={() => irPara("nova-locacao")}>
          <span aria-hidden="true">+</span> Nova locação
        </button>
      </div>

      <Aviso tipo="erro">{erro}</Aviso>

      <section aria-label="Resumo" className="cartoes">
        <a className="cartao indicador indicador-perigo" href="#/contas?aba=atrasadas">
          <span aria-hidden="true" className="indicador-icone">⚠</span>
          <span>
            <strong>{resumo?.parcelas_atrasadas ?? "…"}</strong> {plural(resumo?.parcelas_atrasadas, "parcela atrasada", "parcelas atrasadas")}
            <span className="indicador-sub"> – {resumo ? formatarMoeda(resumo.valor_atrasado) : "…"}</span>
          </span>
        </a>
        <a className="cartao indicador indicador-aviso" href="#/contas?aba=a_vencer">
          <span aria-hidden="true" className="indicador-icone">🕒</span>
          <span>
            <strong>{resumo?.vencem_na_semana ?? "…"}</strong> {plural(resumo?.vencem_na_semana, "vence nesta semana", "vencem nesta semana")}
          </span>
        </a>
        <div className="cartao indicador indicador-sucesso">
          <span aria-hidden="true" className="indicador-icone">✓</span>
          <span>
            <strong>{resumo?.cilindros_com_clientes ?? "…"}</strong> {plural(resumo?.cilindros_com_clientes, "cilindro com cliente", "cilindros com clientes")}
          </span>
        </div>
      </section>

      <section className="cartao tabela-rolavel">
        <table>
          <caption>Próximos vencimentos</caption>
          <thead>
            <tr>
              <th scope="col">Cliente</th>
              <th scope="col">Vencimento</th>
              <th scope="col" className="num">Valor</th>
              <th scope="col">Situação</th>
            </tr>
          </thead>
          <tbody>
            {proximas.length === 0 ? (
              <tr>
                <td colSpan={4}>Nenhuma parcela a vencer.</td>
              </tr>
            ) : (
              proximas.map((p) => (
                <tr key={p.id}>
                  <td>{p.cliente_nome}</td>
                  <td>{formatarData(p.vencimento)}</td>
                  <td className="num">{formatarMoeda(p.valor)}</td>
                  <td><StatusParcela parcela={p} /></td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </section>
    </>
  );
}
