"""Geradores de dados FICTÍCIOS para testes."""


def gerar_cpf(base: int) -> str:
    """Gera um CPF de teste válido (dígitos verificadores corretos) a partir de um número."""
    numeros = [int(d) for d in f"{base % 10**9:09d}"]
    if len(set(numeros)) == 1:
        numeros[-1] = (numeros[-1] + 1) % 10
    for tamanho in (9, 10):
        soma = sum(n * (tamanho + 1 - i) for i, n in enumerate(numeros))
        numeros.append((soma * 10) % 11 % 10)
    return "".join(map(str, numeros))


def cliente_payload(base: int = 1, **extra) -> dict:
    dados = {
        "nome": f"Maria Fictícia {base}",
        "cpf": gerar_cpf(123456780 + base),
        "telefone": "+5561999990000",
        "endereco_entrega": "Quadra Fictícia 1, Casa 2, Brasília-DF",
    }
    dados.update(extra)
    return dados
