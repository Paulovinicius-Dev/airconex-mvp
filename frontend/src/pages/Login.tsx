import { useState, type FormEvent } from "react";
import { useSessao } from "../auth";
import { Aviso } from "../components/Aviso";

export function Login() {
  const { entrar } = useSessao();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      await entrar(email.trim(), senha);
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não foi possível entrar.");
      setSenha("");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <main id="conteudo" className="login">
      <form className="cartao login-cartao" onSubmit={enviar} noValidate aria-describedby="login-erro">
        <h1>AirConeX</h1>
        <p className="texto-suave">Locação de cilindros de oxigênio medicinal</p>

        <div className="campo">
          <label htmlFor="email">E-mail</label>
          <input
            id="email"
            type="email"
            autoComplete="username"
            required
            maxLength={254}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            aria-invalid={erro ? true : undefined}
          />
        </div>

        <div className="campo">
          <label htmlFor="senha">Senha</label>
          <input
            id="senha"
            type="password"
            autoComplete="current-password"
            required
            maxLength={72}
            value={senha}
            onChange={(e) => setSenha(e.target.value)}
            aria-invalid={erro ? true : undefined}
          />
        </div>

        <div id="login-erro">
          <Aviso tipo="erro">{erro}</Aviso>
        </div>

        <button type="submit" className="botao botao-largo" disabled={enviando || !email || !senha} aria-busy={enviando}>
          {enviando ? "Entrando…" : "Entrar"}
        </button>
        <p className="texto-suave pequeno">Ambiente acadêmico — todos os dados são fictícios.</p>
      </form>
    </main>
  );
}
