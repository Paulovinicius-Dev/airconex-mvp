import { useEffect, useRef, useState } from "react";
import { SessaoProvider, useSessao } from "./auth";
import { ContasReceber } from "./pages/ContasReceber";
import { Login } from "./pages/Login";
import { NovaLocacao } from "./pages/NovaLocacao";
import { Painel } from "./pages/Painel";

const TITULOS: Record<string, string> = {
  painel: "Painel",
  "nova-locacao": "Novo contrato (locação)",
  contas: "Contas a Receber",
};

function lerRota(): { pagina: string; params: URLSearchParams } {
  const [caminho, consulta] = window.location.hash.replace(/^#\/?/, "").split("?");
  return { pagina: TITULOS[caminho] ? caminho : "painel", params: new URLSearchParams(consulta ?? "") };
}

function useRota() {
  const [rota, setRota] = useState(lerRota);
  useEffect(() => {
    const atualizar = () => setRota(lerRota());
    window.addEventListener("hashchange", atualizar);
    return () => window.removeEventListener("hashchange", atualizar);
  }, []);
  const irPara = (destino: string) => {
    window.location.hash = `#/${destino}`;
  };
  return { ...rota, irPara };
}

function Aplicacao() {
  const { usuario, carregando, sair } = useSessao();
  const { pagina, params, irPara } = useRota();
  const mainRef = useRef<HTMLElement>(null);

  // A cada troca de tela: atualiza o título e leva o foco ao conteúdo (anuncia a nova página).
  useEffect(() => {
    document.title = `${TITULOS[pagina]} — AirConeX`;
    mainRef.current?.focus();
  }, [pagina, usuario]);

  if (carregando) return <p className="carregando" aria-busy="true">Carregando…</p>;
  if (!usuario) return <Login />;

  return (
    <>
      <a href="#conteudo" className="pular" onClick={(e) => { e.preventDefault(); mainRef.current?.focus(); }}>
        Pular para o conteúdo
      </a>
      <header className="topo">
        <span className="marca">AirConeX</span>
        <nav aria-label="Principal">
          <ul>
            {Object.entries(TITULOS).map(([id, titulo]) => (
              <li key={id}>
                <a href={`#/${id}`} aria-current={pagina === id ? "page" : undefined}>{titulo}</a>
              </li>
            ))}
          </ul>
        </nav>
        <div className="usuario">
          <span>{usuario.nome} <span className="texto-suave">({usuario.perfil})</span></span>
          <button type="button" className="botao botao-secundario botao-pequeno" onClick={sair}>Sair</button>
        </div>
      </header>
      <main id="conteudo" ref={mainRef} tabIndex={-1} className="conteudo">
        {pagina === "painel" && <Painel irPara={irPara} />}
        {pagina === "nova-locacao" && <NovaLocacao irPara={irPara} />}
        {pagina === "contas" && (
          <ContasReceber key={params.toString()} abaInicial={params.get("aba")} sucessoInicial={params.get("ok")} />
        )}
      </main>
      <footer className="rodape">Projeto acadêmico (UDF) — todos os dados são fictícios.</footer>
    </>
  );
}

export default function App() {
  return (
    <SessaoProvider>
      <Aplicacao />
    </SessaoProvider>
  );
}
