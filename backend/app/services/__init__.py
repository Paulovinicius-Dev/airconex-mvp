"""Camada de serviços: regras de negócio independentes de HTTP."""


class ErroNegocio(Exception):
    """Violação de regra de negócio; vira resposta HTTP com mensagem em português."""

    def __init__(self, mensagem: str, status_code: int = 422) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status_code = status_code


def escapar_like(texto: str) -> str:
    r"""Trata %, _ e \ como caracteres comuns em buscas LIKE (sem curingas injetados)."""
    return texto.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
