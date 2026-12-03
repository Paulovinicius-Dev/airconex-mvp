import { useEffect, useState, type FormEvent, type KeyboardEvent } from "react";
import { api } from "../api";
import { Aviso } from "../components/Aviso";
import { formatarCpf, formatarData, formatarMoeda, hojeIso } from "../formato";
import type { Cilindro, Cliente, Lote, PreviaParcela } from "../types";

type Erros = Partial<Record<"cliente" | "valor" | "dia" | "duracao" | "cilindros" | "lote", string>>;

/** Aceita "250", "250,5" ou "1.250,00" e devolve "250.00"; null se inválido. */
function normalizarValor(texto: string): string | null {
  const limpo = texto.trim().replace(/\./g, "").replace(",", ".");
  if (!/^\d{1,8}(\.\d{1,2})?$/.test(limpo)) return null;
  const numero = Number(limpo);
  return numero > 0 ? numero.toFixed(2) : null;
}

function inteiroEntre(texto: string, min: number, max: number): number | null {
  if (!/^\d+$/.test(texto)) return null;
  const n = Number(texto);
  return n >= min && n <= max ? n : null;
}

export function NovaLocacao({ irPara }: { irPara: (rota: string) => void }) {
  const [busca, setBusca] = useState("");
  const [clientes, setClientes] = useState<Cliente[] | null>(null);
  const [cliente, setCliente] = useState<Cliente | null>(null);
  const [valor, setValor] = useState("");
  const [dia, setDia] = useState("10");
  const [duracao, setDuracao] = useState("6");
  const [dataInicio, setDataInicio] = useState(hojeIso());
  const [cilindros, setCilindros] = useState<Cilindro[]>([]);
  const [selecionados, setSelecionados] = useState<string[]>([]);
  const [lotes, setLotes] = useState<Lote[]>([]);
  const [loteId, setLoteId] = useState("");
  const [previa, setPrevia] = useState<PreviaParcela[]>([]);
  const [erros, setErros] = useState<Erros>({});
  const [erroGeral, setErroGeral] = useState("");
  const [salvando, setSalvando] = useState(false);
  const hoje = hojeIso();

  useEffect(() => {
    Promise.all([api<Cilindro[]>("/cilindros"), api<Lote[]>("/lotes")])
      .then(([c, l]) => {
        setCilindros(c);
        setLotes(l);
        const valido = l.find((lote) => lote.data_validade >= hoje);
        if (valido) setLoteId(valido.id);
      })
      .catch((e: Error) => setErroGeral(e.message));
  }, [hoje]);

  // Prévia das parcelas calculada pelo servidor (mesma regra que será gravada).
  useEffect(() => {
    const v = normalizarValor(valor);
    const d = inteiroEntre(dia, 1, 31);
    const m = inteiroEntre(duracao, 1, 60);
    if (!v || !d || !m) {
      setPrevia([]);
      return;
    }
    const params = new URLSearchParams({ valor_mensal: v, dia_vencimento: String(d), duracao_meses: String(m) });
    if (dataInicio) params.set("data_inicio", dataInicio);
    const id = setTimeout(() => {
      api<PreviaParcela[]>(`/locacoes/previa?${params}`).then(setPrevia).catch(() => setPrevia([]));
    }, 300);
    return () => clearTimeout(id);
  }, [valor, dia, duracao, dataInicio]);

  async function buscarClientes() {
    setErroGeral("");
    try {
      const params = new URLSearchParams({ busca: busca.trim() });
      setClientes(await api<Cliente[]>(`/clientes?${params}`));
    } catch (e) {
      setErroGeral((e as Error).message);
    }
  }

  function enterBusca(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter") {
      e.preventDefault();
      buscarClientes();
    }
  }

  function alternarCilindro(id: string) {
    setSelecionados((atual) => (atual.includes(id) ? atual.filter((x) => x !== id) : [...atual, id]));
  }

  function validar(): Erros {
    const e: Erros = {};
    if (!cliente) e.cliente = "Selecione um cliente.";
    if (!normalizarValor(valor)) e.valor = "Informe um valor mensal maior que zero (ex.: 250,00).";
    if (!inteiroEntre(dia, 1, 31)) e.dia = "O dia de vencimento deve estar entre 1 e 31.";
    if (!inteiroEntre(duracao, 1, 60)) e.duracao = "A duração deve estar entre 1 e 60 meses.";
    if (selecionados.length === 0) e.cilindros = "Escolha pelo menos um cilindro disponível.";
    if (!loteId) e.lote = "Escolha o lote de gás.";
    return e;
  }

  async function salvar(ev: FormEvent) {
    ev.preventDefault();
    setErroGeral("");
    const encontrados = validar();
    setErros(encontrados);
    if (Object.keys(encontrados).length > 0) {
      setErroGeral("Corrija os campos destacados antes de salvar.");
      const primeiro = Object.keys(encontrados)[0];
      document.getElementById(`campo-${primeiro}`)?.focus();
      return;
    }
    setSalvando(true);
    try {
      await api("/locacoes", {
        method: "POST",
        body: {
          cliente_id: cliente!.id,
          valor_mensal: normalizarValor(valor),
          dia_vencimento: Number(dia),
          duracao_meses: Number(duracao),
          data_inicio: dataInicio || undefined,
          itens: selecionados.map((cilindro_id) => ({ cilindro_id, lote_id: loteId })),
        },
      });
      irPara("contas?ok=locacao");
    } catch (e) {
      setErroGeral((e as Error).message);
    } finally {
      setSalvando(false);
    }
  }

  // Disponíveis primeiro, indisponíveis no final (Rodada 1 da validação).
  const cilindrosOrdenados = [...cilindros].sort((a, b) => Number(b.disponivel) - Number(a.disponivel));
  const contratoOk = Boolean(normalizarValor(valor) && inteiroEntre(dia, 1, 31) && inteiroEntre(duracao, 1, 60) && loteId);
  const etapas = [
    { id: "etapa-cliente", rotulo: "Cliente", ok: cliente !== null },
    { id: "etapa-contrato", rotulo: "Contrato", ok: contratoOk },
    { id: "etapa-cilindro", rotulo: "Cilindro", ok: selecionados.length > 0 },
    { id: "etapa-conferir", rotulo: "Conferir", ok: cliente !== null && contratoOk && selecionados.length > 0 },
  ];

  function irParaEtapa(id: string) {
    const secao = document.getElementById(id);
    secao?.scrollIntoView({ block: "start" });
    (secao?.querySelector("input:not([disabled]), select") as HTMLElement | null)?.focus();
  }

  const descricao = (campo: keyof Erros) => (erros[campo] ? `erro-${campo}` : undefined);

  /** Atualiza o campo e apaga o erro dele (o usuário já está corrigindo). */
  function alterar<T>(campo: keyof Erros, setter: (v: T) => void) {
    return (valor: T) => {
      setter(valor);
      if (erros[campo]) {
        setErros((atual) => {
          const copia = { ...atual };
          delete copia[campo];
          return copia;
        });
      }
    };
  }

  return (
    <>
      <h1>Nova locação (contrato)</h1>
      <nav aria-label="Etapas da nova locação">
        <ol className="etapas">
          {etapas.map((etapa, i) => (
            <li key={etapa.id}>
              <button type="button" className={etapa.ok ? "etapa etapa-ok" : "etapa"} onClick={() => irParaEtapa(etapa.id)}>
                <span className="etapa-numero" aria-hidden="true">{etapa.ok ? "✓" : i + 1}</span>
                <span>
                  {i + 1}. {etapa.rotulo}
                  <span className="sr-only">{etapa.ok ? " — concluída" : " — pendente"}</span>
                </span>
              </button>
            </li>
          ))}
        </ol>
      </nav>
      <form onSubmit={salvar} noValidate className="formulario">
        <Aviso tipo="erro">{erroGeral}</Aviso>

        <fieldset className="cartao" id="etapa-cliente">
          <legend>1. Cliente</legend>
          <div className="campo">
            <label htmlFor="campo-cliente">Buscar por nome ou CPF</label>
            <div className="linha-busca">
              <input
                id="campo-cliente"
                type="search"
                maxLength={100}
                value={busca}
                onChange={(e) => setBusca(e.target.value)}
                onKeyDown={enterBusca}
                aria-invalid={erros.cliente ? true : undefined}
                aria-describedby={descricao("cliente")}
              />
              <button type="button" className="botao botao-secundario" onClick={buscarClientes}>
                Buscar
              </button>
            </div>
            {erros.cliente && <p id="erro-cliente" className="erro-campo">{erros.cliente}</p>}
          </div>

          {clientes !== null && (
            <div role="radiogroup" aria-label="Resultados da busca" className="lista-opcoes">
              {clientes.length === 0 && <p>Nenhum cliente encontrado.</p>}
              {clientes.map((c) => (
                <label key={c.id} className="opcao">
                  <input type="radio" name="cliente" checked={cliente?.id === c.id} onChange={() => alterar("cliente", setCliente)(c)} />
                  <span>
                    <strong>{c.nome}</strong> — CPF {formatarCpf(c.cpf)}
                    <span className="texto-suave bloco">{c.endereco_entrega}</span>
                  </span>
                </label>
              ))}
            </div>
          )}
        </fieldset>

        <fieldset className="cartao grade" id="etapa-contrato">
          <legend>2. Contrato</legend>
          <div className="campo">
            <label htmlFor="campo-valor">Valor mensal (R$)</label>
            <input id="campo-valor" inputMode="decimal" maxLength={12} placeholder="250,00" value={valor}
              onChange={(e) => alterar("valor", setValor)(e.target.value)} aria-invalid={erros.valor ? true : undefined}
              aria-describedby={descricao("valor")} />
            {erros.valor && <p id="erro-valor" className="erro-campo">{erros.valor}</p>}
          </div>
          <div className="campo">
            <label htmlFor="campo-dia">Dia de vencimento</label>
            <input id="campo-dia" type="number" min={1} max={31} value={dia} onChange={(e) => alterar("dia", setDia)(e.target.value)}
              aria-invalid={erros.dia ? true : undefined} aria-describedby={descricao("dia")} />
            {erros.dia && <p id="erro-dia" className="erro-campo">{erros.dia}</p>}
          </div>
          <div className="campo">
            <label htmlFor="campo-duracao">Duração (meses)</label>
            <input id="campo-duracao" type="number" min={1} max={60} value={duracao}
              onChange={(e) => alterar("duracao", setDuracao)(e.target.value)} aria-invalid={erros.duracao ? true : undefined}
              aria-describedby={descricao("duracao")} />
            {erros.duracao && <p id="erro-duracao" className="erro-campo">{erros.duracao}</p>}
          </div>
          <div className="campo">
            <label htmlFor="campo-inicio">Data de início</label>
            <input id="campo-inicio" type="date" value={dataInicio} onChange={(e) => setDataInicio(e.target.value)} />
          </div>
          <div className="campo campo-largo">
            <label htmlFor="campo-lote">Lote de gás</label>
            <select id="campo-lote" value={loteId} onChange={(e) => alterar("lote", setLoteId)(e.target.value)}
              aria-invalid={erros.lote ? true : undefined} aria-describedby={descricao("lote")}>
              <option value="">Selecione…</option>
              {lotes.map((l) => {
                const vencido = l.data_validade < hoje;
                return (
                  <option key={l.id} value={l.id} disabled={vencido}>
                    {l.numero_lote} — {l.fabricante} — validade {formatarData(l.data_validade)}
                    {vencido ? " (vencido)" : ""}
                  </option>
                );
              })}
            </select>
            {erros.lote && <p id="erro-lote" className="erro-campo">{erros.lote}</p>}
          </div>
        </fieldset>

        <fieldset className="cartao" id="etapa-cilindro" aria-describedby={descricao("cilindros")}>
          <legend>3. Cilindro</legend>
          <p className="texto-suave">Os cilindros disponíveis aparecem primeiro.</p>
          {erros.cilindros && <p id="erro-cilindros" className="erro-campo">{erros.cilindros}</p>}
          <ul className="lista-opcoes" id="campo-cilindros" tabIndex={-1}>
            {cilindrosOrdenados.map((c) => (
              <li key={c.id}>
                <label className={c.disponivel ? "opcao" : "opcao opcao-indisponivel"}>
                  <input type="checkbox" disabled={!c.disponivel} checked={selecionados.includes(c.id)}
                    onChange={() => alterar("cilindros", alternarCilindro)(c.id)}
                    aria-describedby={c.disponivel ? undefined : `motivo-${c.id}`} />
                  <span>
                    <strong>{c.numero_serie}</strong> — {Number(c.capacidade_m3).toLocaleString("pt-BR")} m³ —
                    teste válido até {formatarData(c.validade_teste)}
                    {!c.disponivel && (
                      <span id={`motivo-${c.id}`} className="selo selo-perigo selo-bloco">
                        <span aria-hidden="true">⛔</span> Indisponível: {c.motivo_indisponivel}
                      </span>
                    )}
                  </span>
                </label>
              </li>
            ))}
          </ul>
        </fieldset>

        <section className="cartao tabela-rolavel" id="etapa-conferir" aria-live="polite">
          <h2>4. Conferir</h2>
          <table>
            <caption>Prévia das parcelas</caption>
            <thead>
              <tr>
                <th scope="col">Nº</th>
                <th scope="col">Vencimento</th>
                <th scope="col" className="num">Valor</th>
              </tr>
            </thead>
            <tbody>
              {previa.length === 0 ? (
                <tr><td colSpan={3}>Preencha valor, dia e duração para ver as parcelas.</td></tr>
              ) : (
                previa.map((p) => (
                  <tr key={p.numero}>
                    <td>{p.numero}</td>
                    <td>{formatarData(p.vencimento)}</td>
                    <td className="num">{formatarMoeda(p.valor)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </section>

        <div className="acoes acoes-fixas">
          <p className="resumo-fixo">
            {cliente ? cliente.nome : "Nenhum cliente"} · {selecionados.length}{" "}
            {selecionados.length === 1 ? "cilindro" : "cilindros"} · {previa.length} parcelas
          </p>
          <button type="button" className="botao botao-secundario" onClick={() => irPara("painel")}>
            Cancelar
          </button>
          <button type="submit" className="botao" disabled={salvando} aria-busy={salvando}>
            {salvando ? "Salvando…" : "Salvar locação"}
          </button>
        </div>
      </form>
    </>
  );
}
