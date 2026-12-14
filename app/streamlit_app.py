import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
import pandas as pd
import plotly.express as px
from app.data_service import (
    carregar_eventos, listar_jogadores, perfil_jogador, eventos_principais, placar
)
from app.llm_service import gerar_com_llm, status_groq
from app.localization import eventos_para_exibicao, eventos_para_prompt, traduzir_resultado, traduzir_tipo, filtrar_por_tipo_pt
from app.agent_service import responder_pergunta

st.set_page_config(page_title="Football Data Explorer", page_icon="⚽", layout="wide")
st.title("⚽ Football Data Explorer")
st.caption("Análise de uma partida com StatsBombPy, LangChain e Streamlit")



with st.sidebar:
    st.header("Configuração da partida")
    match_id = st.number_input("ID da partida", min_value=1, value=999999, step=1,
                               help="999999 carrega dados demonstrativos locais. Outros IDs consultam StatsBomb Open Data.")
    st.caption("A partida demonstrativa está identificada como simulada.")
    groq_ok, groq_msg = status_groq()
    if groq_ok:
        st.success(f"Groq: {groq_msg}")
    else:
        st.warning(f"Groq: {groq_msg}")

try:
    events, source, title = carregar_eventos(int(match_id))
except Exception as exc:
    st.error(str(exc))
    st.stop()

st.subheader(title)
st.info(f"Fonte dos dados: {source}")
score = placar(events)
if score:
    cols = st.columns(len(score))
    for col, (team, goals) in zip(cols, score.items()):
        col.metric(team, goals)

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Resumo", "Eventos", "Perfil de jogador", "Comparação", "Agente ReAct"]
)


def selecionar_eventos_narracao(eventos, limite_por_periodo=7):
    """
    Seleciona acontecimentos relevantes, preservando a ordem cronológica
    e separando os períodos da partida.
    """

    if eventos.empty:
        return []

    df = eventos.copy()

    # Prioridade editorial dos acontecimentos.
    prioridades = {
        "Shot": 1,
        "Goal Keeper": 2,
        "Substitution": 3,
        "Foul Committed": 4,
        "Foul Won": 5,
    }

    df["prioridade"] = df["type"].map(prioridades).fillna(99)

    # Ordena primeiro pela relevância e depois pelo momento.
    df = df.sort_values(
        ["period", "prioridade", "minute", "second"]
    )

    # Seleciona um número limitado de acontecimentos por período.
    selecionados = (
        df.groupby("period", group_keys=False)
        .head(limite_por_periodo)
        .sort_values(["period", "minute", "second"])
    )

    nomes_periodos = {
        1: "Primeiro tempo",
        2: "Segundo tempo",
        3: "Primeira parte da prorrogação",
        4: "Segunda parte da prorrogação",
        5: "Disputa de pênaltis",
    }

    resultado = []

    for _, row in selecionados.iterrows():

        periodo = int(row.get("period", 1))

        resultado.append({
            "periodo": nomes_periodos.get(
                periodo, f"Período {periodo}"
            ),
            "minuto": int(row.get("minute", 0)),
            "evento": traduzir_tipo(row.get("type", "")),
            "equipe": str(row.get("team", "")),
            "jogador": str(row.get("player", "")),
            "resultado": traduzir_resultado(
                row.get("outcome", "")
            ),
        })

    return resultado


with tab1:
    principais = eventos_principais(events)
    st.metric("Eventos principais", len(principais))
    if st.button("Gerar sumarização da partida", key="summary"):
        linhas = eventos_para_prompt(principais, limite=35)
        assistencias = [r for r in linhas if r["assistencia"]]
        fallback = f"{title}: {len(principais)} eventos principais e {len(assistencias)} assistência(s) identificada(s). " + "; ".join(
            f"aos {r['minuto']} minutos: {r['evento']} de {r['jogador']} ({r['equipe']})"
            + (" — assistência" if r["assistencia"] else "")
            for r in linhas[:10]
        )
        prompt = (
            "Resuma a partida em português europeu. Use exclusivamente os dados fornecidos. "
            "Inclua as assistências identificadas explicitamente com assistencia=true. "
            "Não deduza nem atribua assistências sem esse indicador. Traduza todos os tipos de evento "
            "e resultados para português. Preserve nomes próprios e não invente informações. "
            f"Dados da partida: {linhas}"
        )
        resumo, modo = gerar_com_llm(prompt, fallback)
        st.session_state["resumo"] = resumo
        st.session_state["resumo_modo"] = modo
    if "resumo" in st.session_state:
        st.write(st.session_state["resumo"])
        st.caption(st.session_state["resumo_modo"])
    estilo = st.selectbox("Estilo da narração", ["formal", "humoristico", "técnico"], key="estilo_narracao")
    if st.button("Gerar narração", key="narrative"):
        eventos_narracao = selecionar_eventos_narracao(principais, limite_por_periodo=7)
        if not eventos_narracao:
            st.warning("Não há eventos suficientes para gerar a narração.")
        else:
            instrucoes_estilo = {
                "formal": "jornalístico, profissional e objetivo",
                "humoristico": "leve, descontraído e com humor moderado",
                "técnico": "analítico, técnico e taticamente fundamentado"
            }
            prompt = f"""
            Você é um narrador profissional de futebol.
            Produza uma narração em português europeu para:
            {title}

            ESTILO:
            {instrucoes_estilo[estilo]}

            INSTRUÇÕES OBRIGATÓRIAS:
            1. Utilize exclusivamente os acontecimentos fornecidos.
            2. Não invente gols, jogadores, resultados ou situações.
            3. Preserve os nomes dos jogadores e das equipes.
            4. Utilize os minutos informados nos dados.
            5. Não descreva cada falta individualmente.
            6. Dê prioridade a gols, finalizações, defesas, cartões e substituições.
            7. Não repita acontecimentos.
            8. Não invente comentários sobre o árbitro, torcida ou ambiente do estádio.
            9. Escreva frases completas e coerentes.
            10. Termine sempre com uma conclusão.

            FORMATO DA RESPOSTA:

            # Narração da partida

            ## Introdução
            Apresente brevemente as equipes e o contexto.

            ## Primeiro tempo
            Resuma os acontecimentos relevantes em um ou dois parágrafos.

            ## Segundo tempo
            Resuma os acontecimentos relevantes em um ou dois parágrafos.

            ## Conclusão
            Apresente o resultado e uma síntese da partida,
            somente se essas informações estiverem disponíveis.

            Utilize somente as seções correspondentes aos
            períodos presentes nos dados.

            Extensão máxima: aproximadamente 250 palavras.
            Não termine nenhuma frase pela metade.

            DADOS REAIS DA PARTIDA:
            {eventos_narracao}
            """

            fallback = (
                "Não foi possível gerar a narração com a Groq. "
                "Consulte os eventos na aba Eventos."
            )
        with st.spinner("Gerando narração..."):
            narracao, modo = gerar_com_llm(prompt, fallback)
            st.session_state["narracao"] = narracao
            st.session_state["narracao_modo"] = modo

if "narracao" in st.session_state:
    st.divider()
    st.subheader("Narração da partida")
    st.markdown(st.session_state["narracao"])
    st.caption(st.session_state["narracao_modo"])

with tab2:
    st.subheader("Explorar eventos")
    tipos = sorted(events["type"].dropna().astype(str).map(traduzir_tipo).unique().tolist())
    selecionados = st.multiselect("Filtrar tipos de evento", tipos, default=tipos)
    filtrados = filtrar_por_tipo_pt(events, selecionados)
    tabela_pt = eventos_para_exibicao(filtrados)
    colunas_pt = [c for c in ["Minuto", "Segundo", "Período", "Evento", "Equipe", "Jogador", "Resultado", "Assistência"] if c in tabela_pt.columns]
    st.dataframe(tabela_pt[colunas_pt].sort_values(["Minuto", "Segundo"]), use_container_width=True, hide_index=True)
    if not filtrados.empty:
        contagem = filtrados["type"].map(traduzir_tipo).value_counts().rename_axis("Evento").reset_index(name="Quantidade")
        fig = px.bar(contagem, x="Evento", y="Quantidade", title="Quantidade por tipo de evento")
        st.plotly_chart(fig, use_container_width=True)

with tab3:
    jogadores = listar_jogadores(events)
    if jogadores:
        jogador = st.selectbox("Selecione um jogador", jogadores)
        perfil = perfil_jogador(events, jogador)
        st.json(perfil)
        if perfil["minutos_jogados"] is not None:
            st.metric("Minutos efetivamente jogados", f"{perfil['minutos_jogados']:.1f}")
        else:
            st.info(perfil["observacao_minutos"])
        metricas = pd.DataFrame({
            "Estatística": ["Passes", "Finalizações", "Desarmes/interceptações", "Gols", "Assistências"],
            "Quantidade": [perfil["passes"], perfil["finalizacoes"], perfil["desarmes_interceptacoes"],
                           perfil["gols"], perfil["assistencias"]]
        })
        st.plotly_chart(px.bar(metricas, x="Estatística", y="Quantidade", title=f"Estatísticas de {jogador}"),
                        use_container_width=True)
    else:
        st.warning("Não há jogadores identificados nos eventos.")

with tab4:
    jogadores = listar_jogadores(events)
    if len(jogadores) >= 2:
        c1, c2 = st.columns(2)
        jogador_a = c1.selectbox("Jogador A", jogadores, key="player_a")
        jogador_b = c2.selectbox("Jogador B", [j for j in jogadores if j != jogador_a], key="player_b")
        if st.button("Comparar jogadores"):
            a, b = perfil_jogador(events, jogador_a), perfil_jogador(events, jogador_b)
            comparacao = pd.DataFrame([
                {"Jogador": jogador_a, "Passes": a["passes"], "Finalizações": a["finalizacoes"],
                 "Desarmes": a["desarmes_interceptacoes"], "Gols": a["gols"], "Assistências": a["assistencias"]},
                {"Jogador": jogador_b, "Passes": b["passes"], "Finalizações": b["finalizacoes"],
                 "Desarmes": b["desarmes_interceptacoes"], "Gols": b["gols"], "Assistências": b["assistencias"]},
            ])
            st.dataframe(comparacao, use_container_width=True, hide_index=True)
            st.plotly_chart(px.bar(comparacao.melt(id_vars="Jogador", var_name="Métrica", value_name="Valor"),
                                   x="Métrica", y="Valor", color="Jogador", barmode="group",
                                   title="Comparação direta"), use_container_width=True)
    else:
        st.warning("São necessários pelo menos dois jogadores.")

with tab5:
    st.write("Faça perguntas sobre os eventos e estatísticas desta partida.")
    st.caption("Com GROQ_API_KEY, a aplicação utiliza um agente ReAct com ferramentas LangChain. Sem chave, há consultas locais limitadas.")
    if "chat" not in st.session_state:
        st.session_state.chat = []
    for item in st.session_state.chat:
        with st.chat_message(item["role"]):
            st.write(item["content"])
    pergunta = st.chat_input("Ex.: Quem teve mais finalizações no primeiro tempo?")
    if pergunta:
        st.session_state.chat.append({"role": "user", "content": pergunta})
        with st.chat_message("user"):
            st.write(pergunta)
        with st.chat_message("assistant"):
            with st.spinner("Analisando os dados..."):
                resposta, modo = responder_pergunta(pergunta, int(match_id))
            st.write(resposta)
            st.caption(modo)
        st.session_state.chat.append({"role": "assistant", "content": resposta})
