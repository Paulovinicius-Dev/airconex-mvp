import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { api } from "../api";
import { Aviso } from "../components/Aviso";
import { DialogoConfirmacao } from "../components/DialogoConfirmacao";
import { StatusParcela } from "../components/StatusParcela";
import { formatarData, formatarMoeda } from "../formato";
import type { Parcela } from "../types";

const ABAS = [
  { id: "todas", rotulo: "Todas" },
  { id: "atrasadas", rotulo: "Atrasadas" },
  { id: "a_vencer", rotulo: "A vencer" },
  { id: "pagas", rotulo: "Pagas" },
] as const;

type Aba = (typeof ABAS)[number]["id"];
type Ordem = "atraso" | "vencimento";

interface Props {
  abaInicial?: string | null;
  sucessoInicial?: string | null;
}

export function ContasReceber({ abaInicial, sucessoInicial }: Props) {
  const [aba, setAba] = useState<Aba>(ABAS.some((a) => a.id === abaInicial) ? (abaInicial as Aba) : "todas");
  const [parcelas, setParcelas] = useState<Parcela[] | null>(null);
  const [erro, setErro] = useState("");
  const [sucesso, setSucesso] = useState(sucessoInicial === "locacao" ? "Locação registrada" : "");
  const [paraBaixa, setParaBaixa] = useState<Parcela | null>(null);
  const [busca, setBusca] = useState("");
  const [buscaAplicada, setBuscaAplicada] = useState("");
  const [ordem, setOrdem] = useState<Ordem>("atraso");
  const [salvando, setSalvando] = useState(false);
  const abasRef = useRef<(HTMLButtonElement | null)[]>([]);

  const carregar = useCallback(async () => {
    setErro("");
    const params = new URLSearchParams({ filtro: aba, ordem });
    if (buscaAplicada) params.set("busca", buscaAplicada);
    try {
      setParcelas(await api<Parcela[]>(`/parcelas?${params}`));
    } catch (e) {
      setErro((e as Error).message);
    }
  }, [aba, ordem, buscaAplicada]);

  useEffect(() => {
    setParcelas(null);
    carregar();
  }, [carregar]);

  // A busca é aplicada 300 ms depois que a pessoa para de digitar.
  useEffect(() => {
    const id = setTimeout(() => setBuscaAplicada(busca.trim()), 300);
    return () => clearTimeout(id);
  }, [busca]);

  // Padrão WAI-ARIA de abas: setas, Home e End mudam de aba.
  function teclaNasAbas(e: KeyboardEvent<HTMLDivElement>) {
    const atual = ABAS.findIndex((a) => a.id === aba);
    let proximo = atual;
    if (e.key === "ArrowRight") proximo = (atual + 1) % ABAS.length;
    else if (e.key === "ArrowLeft") proximo = (atual - 1 + ABAS.length) % ABAS.length;
    else if (e.key === "Home") proximo = 0;
    else if (e.key === "End") proximo = ABAS.length - 1;
    else return;
    e.preventDefault();
    setAba(ABAS[proximo].id);
    abasRef.current[proximo]?.focus();
  }

  async function confirmarBaixa() {
    if (!paraBaixa) return;
    setSalvando(true);
    setErro("");
    try {
      await api(`/parcelas/${paraBaixa.id}/baixa`, { method: "POST" });
      setSucesso(
        `Baixa de pagamento registrada: ${paraBaixa.cliente_nome}, vencimento ${formatarData(paraBaixa.vencimento)}`,
      );
      setParaBaixa(null);
      await carregar();
    } catch (e) {
      setErro((e as Error).message);
      setParaBaixa(null);
    } finally {
      setSalvando(false);
    }
  }

  return (
    <>
      <h1>Contas a Receber</h1>
      <Aviso tipo="sucesso">{sucesso}</Aviso>
      <Aviso tipo="erro">{erro}</Aviso>

      <div className="barra-filtros">
        <div className="campo">
          <label htmlFor="busca-cliente">Buscar cliente</label>
          <input
            id="busca-cliente"
            type="search"
            maxLength={100}
            placeholder="Digite o nome, ex.: Carlos"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            aria-describedby="resultado-busca"
          />
        </div>
        <div className="campo">
          <label htmlFor="ordem">Ordenar por</label>
          <select id="ordem" value={ordem} onChange={(e) => setOrdem(e.target.value as Ordem)}>
            <option value="atraso">Maior atraso primeiro</option>
            <option value="vencimento">Data de vencimento</option>
          </select>
        </div>
      </div>
      <p id="resultado-busca" className="texto-suave" aria-live="polite">
        {parcelas === null
          ? ""
          : `${parcelas.length} ${parcelas.length === 1 ? "parcela encontrada" : "parcelas encontradas"}` +
            (buscaAplicada ? ` para “${buscaAplicada}”` : "")}
      </p>

      <div role="tablist" aria-label="Filtrar parcelas" className="abas" onKeyDown={teclaNasAbas}>
        {ABAS.map((a, i) => (
          <button
            key={a.id}
            ref={(el) => {
              abasRef.current[i] = el;
            }}
            type="button"
            role="tab"
            id={`aba-${a.id}`}
            aria-selected={aba === a.id}
            aria-controls="painel-parcelas"
            tabIndex={aba === a.id ? 0 : -1}
            className="aba"
            onClick={() => setAba(a.id)}
          >
            {a.rotulo}
          </button>
        ))}
      </div>

      <section id="painel-parcelas" role="tabpanel" aria-labelledby={`aba-${aba}`} className="cartao tabela-rolavel">
        {parcelas === null ? (
          <p aria-busy="true">Carregando…</p>
        ) : (
          <table>
            <caption className="sr-only">Parcelas — {ABAS.find((a) => a.id === aba)?.rotulo}</caption>
            <thead>
              <tr>
                <th scope="col">Cliente</th>
                <th scope="col">Competência</th>
                <th scope="col">Vencimento</th>
                <th scope="col" className="num">Valor</th>
                <th scope="col">Situação</th>
                <th scope="col">Ação</th>
              </tr>
            </thead>
            <tbody>
              {parcelas.length === 0 && (
                <tr><td colSpan={6}>{buscaAplicada ? "Nenhuma parcela encontrada para esta busca." : "Nenhuma parcela nesta aba."}</td></tr>
              )}
              {parcelas.map((p) => (
                <tr key={p.id}>
                  <td>{p.cliente_nome}</td>
                  <td>{formatarData(p.competencia).slice(3)}</td>
                  <td>{formatarData(p.vencimento)}</td>
                  <td className="num">{formatarMoeda(p.valor)}</td>
                  <td><StatusParcela parcela={p} /></td>
                  <td>
                    {p.status === "pendente" ? (
                      <button
                        type="button"
                        className="botao botao-pequeno"
                        onClick={() => setParaBaixa(p)}
                        aria-label={`Baixa de pagamento da parcela de ${p.cliente_nome} com vencimento em ${formatarData(p.vencimento)}`}
                      >
                        Baixa de pagamento
                      </button>
                    ) : p.status === "paga" ? (
                      <span className="texto-suave">Paga em {formatarData(p.data_pagamento)}</span>
                    ) : (
                      <span className="texto-suave">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <DialogoConfirmacao
        aberto={paraBaixa !== null}
        titulo="Confirmar baixa de pagamento"
        rotuloConfirmar="Confirmar baixa de pagamento"
        ocupado={salvando}
        aoConfirmar={confirmarBaixa}
        aoCancelar={() => setParaBaixa(null)}
      >
        {paraBaixa && (
          <p>
            Registrar o pagamento de <strong>{formatarMoeda(paraBaixa.valor)}</strong> de{" "}
            <strong>{paraBaixa.cliente_nome}</strong>, vencimento {formatarData(paraBaixa.vencimento)}, com a data de
            hoje? Esta ação não pode ser desfeita.
          </p>
        )}
      </DialogoConfirmacao>
    </>
  );
}
