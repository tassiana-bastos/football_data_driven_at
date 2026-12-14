"""Teste rápido da configuração Groq sem revelar a API key."""
from app.llm_service import obter_llm, ENV_PATH

def main():
    print(f"Arquivo .env esperado: {ENV_PATH}")
    llm, erro = obter_llm()
    if llm is None:
        print("CONFIGURAÇÃO NÃO OK")
        print(erro)
        return
    print("Chave encontrada e cliente inicializado. Testando chamada real...")
    try:
        resposta = llm.invoke("Responda somente: conexão Groq funcionando.")
        print("TESTE OK")
        print(resposta.content)
    except Exception as exc:
        print("A chave foi encontrada, mas a chamada à Groq falhou.")
        print(f"{type(exc).__name__}: {exc}")

if __name__ == "__main__":
    main()
