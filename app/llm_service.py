"""Integração com Groq utilizando LangChain."""

import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

# Localiza e carrega o .env na raiz do projeto
ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=True)


def obter_llm():
    """Inicializa o modelo Groq."""

    chave = os.getenv("GROQ_API_KEY", "").strip()

    if not chave:
        return None, (
            f"GROQ_API_KEY não encontrada. "
            f"Verifique o arquivo: {ENV_PATH}"
        )

    try:
        from langchain_openai import ChatOpenAI

        modelo = os.getenv(
            "GROQ_MODEL",
            "openai/gpt-oss-20b"
        ).strip()

        llm = ChatOpenAI(
            model=modelo,
            api_key=chave,
            base_url="https://api.groq.com/openai/v1",
            temperature=0.2, 
            max_tokens=1400,
            timeout=90,
            max_retries=2,
        )

        return llm, None

    except Exception as exc:
        return None, f"Erro ao inicializar Groq: {exc}"


def status_groq():
    """Verifica se a configuração Groq está disponível."""

    llm, erro = obter_llm()

    if llm is None:
        return False, erro

    return True, (
        f"Conexão configurada. "
        f"Modelo: {os.getenv('GROQ_MODEL', 'openai/gpt-oss-20b')}"
    )



def gerar_com_llm(prompt: str, fallback: str):
    """Executa a chain LangChain e valida se a Groq retornou texto."""

    llm, erro = obter_llm()

    if llm is None:
        return fallback, f"Resposta local — Groq não configurada: {erro}"

    try:
        template = PromptTemplate.from_template(
            "{instrucao}"
        )

        chain = template | llm | StrOutputParser()

        resposta = chain.invoke({
            "instrucao": prompt
        })

        # Verifica se o modelo realmente retornou conteúdo.
        if resposta is None or not str(resposta).strip():
            return (
                fallback,
                "Resposta local — Groq retornou uma resposta vazia."
            )

        return str(resposta).strip(), "Groq + LangChain"

    except Exception as exc:
        return (
            fallback,
            f"Resposta local — erro na geração Groq: "
            f"{type(exc).__name__}: {exc}"
        )
