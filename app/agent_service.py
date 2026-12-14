"""Agente ReAct com ferramentas LangChain para consultas analíticas por período."""
from __future__ import annotations

import os
import re
from dotenv import load_dotenv

load_dotenv()
from langchain_core.tools import tool

from app.data_service import (
    carregar_eventos, perfil_jogador, eventos_principais, listar_jogadores,
    filtrar_periodo,
)
from app.localization import eventos_para_exibicao

PERIODOS = {
    1: "primeiro tempo",
    2: "segundo tempo",
    3: "primeira parte da prorrogação",
    4: "segunda parte da prorrogação",
    5: "disputa por penáltis",
}


def _identificar_periodo(pergunta: str) -> int | None:
    """Interpreta expressões temporais sem usar minute <= 45."""
    q = pergunta.casefold()
    if any(x in q for x in ("primeiro tempo", "1º tempo", "primeira parte", "primeiro período")):
        return 1
    if any(x in q for x in ("segundo tempo", "2º tempo", "segunda parte", "segundo período")):
        return 2
    if any(x in q for x in ("primeira parte da prorrogação", "primeiro tempo da prorrogação")):
        return 3
    if any(x in q for x in ("segunda parte da prorrogação", "segundo tempo da prorrogação")):
        return 4
    if "penálti" in q or "penalti" in q or "disputa de pênaltis" in q or "disputa de penaltis" in q:
        return 5
    return None


def _filtrar_periodo(events, periodo: int | None):
    return filtrar_periodo(events, periodo)


def _normalizar_metrica(metrica: str) -> str | None:
    texto = metrica.casefold().strip()
    if any(x in texto for x in ("assist", "passe para golo", "passe para gol")):
        return "assistencias"
    if any(x in texto for x in ("finaliz", "chute", "remate", "shot")):
        return "finalizacoes"
    if any(x in texto for x in ("desarme", "intercept", "tackle")):
        return "desarmes_interceptacoes"
    if any(x in texto for x in ("golo", "gol", "marcou")):
        return "gols"
    if "passe" in texto or "pass" in texto:
        return "passes"
    if "falta" in texto:
        return "faltas"
    return None


@tool
def consultar_eventos(match_id: int, tipo: str, periodo: int | None = None) -> str:
    """Consulta eventos por tipo e período StatsBomb. Use periodo=1 para primeiro tempo,
    2 para segundo tempo, 3/4 para prorrogação e 5 para penáltis. Deixe None para o jogo todo.
    Tipos aceites incluem golos, assistências, cartões, finalizações, passes e faltas.
    """
    df, origem, _ = carregar_eventos(match_id)
    if periodo is not None:
        df = _filtrar_periodo(df, periodo)
    tipo_norm = tipo.casefold()
    if any(x in tipo_norm for x in ("assist", "passe para golo", "passe para gol")):
        filtrado = df[df.get("is_assist", False).astype(bool)]
    elif any(x in tipo_norm for x in ("gol", "golo")):
        tipos = df["type"].astype(str).str.lower()
        filtrado = df[(tipos == "shot") & df["outcome"].astype(str).str.lower().eq("goal")]
    else:
        termos = {
            "cartão": "card", "cartao": "card", "cartões": "card", "cartoes": "card",
            "finalização": "shot", "finalizacao": "shot", "finalizações": "shot",
            "passe": "pass", "passes": "pass", "falta": "foul", "faltas": "foul",
            "desarme": "tackle|interception", "desarmes": "tackle|interception",
        }
        padrao = next((v for k, v in termos.items() if k in tipo_norm), re.escape(tipo))
        filtrado = df[df["type"].astype(str).str.contains(padrao, case=False, na=False, regex=True)]
    if filtrado.empty:
        return f"Nenhum evento correspondente foi encontrado. Origem: {origem}. Período: {periodo or 'partida completa'}."
    exibicao = eventos_para_exibicao(filtrado)
    colunas = [c for c in ["Minuto", "Período", "Evento", "Equipe", "Jogador", "Resultado", "Assistência"] if c in exibicao.columns]
    return exibicao[colunas].to_string(index=False)


@tool
def comparar_jogadores(match_id: int, jogador_a: str, jogador_b: str, periodo: int | None = None) -> str:
    """Compara dois jogadores. Use periodo=1/2 para primeiro/segundo tempo,
    3/4 para as partes da prorrogação, 5 para penáltis; None compara o jogo todo.
    Minutos jogados no perfil correspondem à partida completa.
    """
    df, _, _ = carregar_eventos(match_id)
    a = perfil_jogador(df, jogador_a, periodo=periodo)
    b = perfil_jogador(df, jogador_b, periodo=periodo)
    return f"Comparação no período {periodo or 'partida completa'}:\nJogador A: {a}\nJogador B: {b}"


@tool
def consultar_estatistica(match_id: int, metrica: str, periodo: int | None = None) -> str:
    """Encontra o jogador com maior valor numa métrica: passes, finalizações, gols,
    assistências ou desarmes. Use periodo=1 para primeiro tempo, 2 para segundo,
    3/4 para prorrogação e 5 para penáltis; None considera a partida completa.
    """
    df, origem, _ = carregar_eventos(match_id)
    dados = _filtrar_periodo(df, periodo)
    jogadores = listar_jogadores(dados)
    chave = _normalizar_metrica(metrica)
    if not jogadores:
        return "Não há jogadores identificados no período solicitado."
    if chave is None:
        return "Métrica não reconhecida. Use passes, finalizações, gols, assistências ou desarmes."

    if chave == "faltas":
        tipos = dados["type"].astype(str).str.lower()
        ranking = [(j, int(((dados["player"] == j) & tipos.eq("foul committed")).sum())) for j in jogadores]
    else:
        ranking = [(j, int(perfil_jogador(dados, j)[chave])) for j in jogadores]
    ranking.sort(key=lambda item: (-item[1], item[0]))
    nome_periodo = PERIODOS.get(periodo, "partida completa")
    return (
        f"Métrica: {chave}. Período: {nome_periodo}. Maior valor: {ranking[0][0]} ({ranking[0][1]}). "
        f"Ranking: {ranking}. Fonte: {origem}."
    )


def obter_agente():
    if not os.getenv("GROQ_API_KEY"):
        return None
    try:
        from langchain_openai import ChatOpenAI
        from langchain.agents import create_agent
        model = ChatOpenAI(
            model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
            api_key=os.environ["GROQ_API_KEY"],
            base_url="https://api.groq.com/openai/v1",
            temperature=0,
        )
        return create_agent(
            model=model,
            tools=[consultar_eventos, comparar_jogadores, consultar_estatistica],
            system_prompt=(
                "Você é um analista de futebol. Use as ferramentas antes de apresentar estatísticas. "
                "Não invente dados. Para perguntas sobre o primeiro tempo, chame a ferramenta com periodo=1; "
                "para o segundo tempo, periodo=2; para primeira e segunda parte da prorrogação, 3 e 4; "
                "para disputa por penáltis, 5. Se a pergunta não especificar período, use None e considere o jogo todo. "
                "Use a coluna period dos dados, nunca deduza o período pelo minuto. "
                "Para perguntas como 'quem teve mais finalizações', utilize consultar_estatistica. "
                "Para comparar atletas, utilize comparar_jogadores. Para listar acontecimentos, use consultar_eventos. "
                "Responda em português europeu, contextualize o resultado, informe o período analisado e não confunda "
                "assistências com passes comuns. Informe quando os dados forem demonstrativos/simulados."
            ),
        )
    except Exception:
        return None


def _resposta_local(pergunta: str, match_id: int) -> str:
    """Fallback determinístico que também respeita os períodos StatsBomb."""
    df, origem, _ = carregar_eventos(match_id)
    periodo = _identificar_periodo(pergunta)
    dados = _filtrar_periodo(df, periodo)
    metrica = _normalizar_metrica(pergunta)
    if metrica:
        jogadores = listar_jogadores(dados)
        if metrica == "faltas":
            tipos = dados["type"].astype(str).str.lower()
            ranking = [(j, int(((dados["player"] == j) & tipos.eq("foul committed")).sum())) for j in jogadores]
        else:
            ranking = [(j, int(perfil_jogador(dados, j)[metrica])) for j in jogadores]
        ranking.sort(key=lambda item: (-item[1], item[0]))
        if not ranking:
            return "Não há dados de jogadores para o período solicitado."
        return (
            f"Maior valor de {metrica}: {ranking[0][0]} ({ranking[0][1]}). "
            f"Período: {PERIODOS.get(periodo, 'partida completa')}. Ranking: {ranking}. Fonte: {origem}."
        )

    q = pergunta.casefold()
    if any(x in q for x in ("golo", "gol", "finalização", "finalizacao", "chute", "remate", "cartão", "cartao", "assist")):
        if "assist" in q:
            res = dados[dados.get("is_assist", False).astype(bool)]
        elif "cart" in q:
            res = dados[dados["detail"].astype(str).str.contains("yellow|red|card", case=False, na=False)]
        elif "final" in q or "chute" in q or "remate" in q:
            res = dados[dados["type"].astype(str).str.lower().eq("shot")]
        else:
            tipos = dados["type"].astype(str).str.lower()
            res = dados[(tipos == "shot") & dados["outcome"].astype(str).str.lower().eq("goal")]
        exibicao = eventos_para_exibicao(res)
        colunas = [c for c in ["Minuto", "Período", "Evento", "Equipe", "Jogador", "Resultado", "Assistência"] if c in exibicao.columns]
        return exibicao[colunas].to_string(index=False) if not res.empty else "Nenhum evento correspondente no período solicitado."

    return (
        "Não consegui identificar uma métrica específica. Experimente perguntar, por exemplo: "
        "'Quem teve mais finalizações no primeiro tempo?', 'Quem deu mais passes no segundo tempo?', "
        "'Quantas assistências foram registradas?' ou 'Quais foram os golos na partida?'."
    )


def responder_pergunta(pergunta: str, match_id: int, historico: list | None = None) -> tuple[str, str]:
    agent = obter_agente()
    if agent is not None:
        try:
            mensagens = (historico or []) + [
                {"role": "user", "content": f"Partida ID {match_id}. Pergunta: {pergunta}"}
            ]
            resultado = agent.invoke({"messages": mensagens})
            return resultado["messages"][-1].content, "Agente ReAct (LangChain + Groq)"
        except Exception as exc:
            resposta = _resposta_local(pergunta, match_id)
            return f"{resposta}\n\nO agente não concluiu a consulta: {type(exc).__name__}: {exc}", "Consulta local (fallback)"
    resposta = _resposta_local(pergunta, match_id)
    return f"{resposta}\n\nAgente LLM indisponível; foi utilizada a consulta local.", "Consulta local (fallback)"
