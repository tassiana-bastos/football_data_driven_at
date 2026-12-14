"""Camada de acesso, normalização e análise dos dados StatsBomb."""
from __future__ import annotations

import os
from typing import Any

import pandas as pd
from dotenv import load_dotenv

# Credenciais comerciais são opcionais; Open Data não exige usuário/senha.
load_dotenv()
from statsbombpy import sb

DEMO_MATCH_ID = 999999

# Dados fictícios usados apenas para testar a aplicação sem acesso externo.
DEMO_EVENTS = [
    {"minute": 5, "second": 12, "period": 1, "type": "Pass", "team": "Azul FC", "player": "Ana Silva", "outcome": "Complete", "is_assist": False, "minutes_played": None},
    {"minute": 8, "second": 4, "period": 1, "type": "Shot", "team": "Azul FC", "player": "João Costa", "outcome": "Saved", "is_assist": False, "minutes_played": None},
    {"minute": 15, "second": 20, "period": 1, "type": "Pass", "team": "Vermelho FC", "player": "Lucas Reis", "outcome": "Complete", "is_assist": False, "minutes_played": None},
    {"minute": 23, "second": 10, "period": 1, "type": "Duel", "team": "Azul FC", "player": "Marina Alves", "outcome": "Won", "is_assist": False, "minutes_played": None},
    {"minute": 31, "second": 45, "period": 1, "type": "Shot", "team": "Vermelho FC", "player": "Pedro Lima", "outcome": "Goal", "is_assist": False, "minutes_played": None},
    {"minute": 38, "second": 2, "period": 1, "type": "Pass", "team": "Azul FC", "player": "Ana Silva", "outcome": "Complete", "is_assist": False, "minutes_played": None},
    {"minute": 44, "second": 1, "period": 1, "type": "Shot", "team": "Azul FC", "player": "João Costa", "outcome": "Off T", "is_assist": False, "minutes_played": None},
    {"minute": 52, "second": 17, "period": 2, "type": "Pass", "team": "Vermelho FC", "player": "Lucas Reis", "outcome": "Complete", "is_assist": False, "minutes_played": None},
    {"minute": 61, "second": 33, "period": 2, "type": "Foul Committed", "team": "Azul FC", "player": "Marina Alves", "outcome": "", "is_assist": False, "minutes_played": None},
    {"minute": 67, "second": 9, "period": 2, "type": "Shot", "team": "Azul FC", "player": "João Costa", "outcome": "Goal", "is_assist": False, "minutes_played": None},
    {"minute": 74, "second": 15, "period": 2, "type": "Pass", "team": "Azul FC", "player": "Ana Silva", "outcome": "Complete", "is_assist": False, "minutes_played": None},
    {"minute": 82, "second": 40, "period": 2, "type": "Interception", "team": "Vermelho FC", "player": "Lucas Reis", "outcome": "", "is_assist": False, "minutes_played": None},
    {"minute": 88, "second": 5, "period": 2, "type": "Shot", "team": "Vermelho FC", "player": "Pedro Lima", "outcome": "Blocked", "is_assist": False, "minutes_played": None},
]


def _valor_verdadeiro(valor: Any) -> bool:
    if valor is None or pd.isna(valor):
        return False
    if isinstance(valor, str):
        return valor.strip().lower() in {"true", "1", "yes", "sim"}
    return bool(valor)


def _normalizar_statsbomb(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza campos importantes sem descartar os dados de assistência."""
    if df is None or df.empty:
        raise ValueError("A partida não retornou eventos.")

    result = pd.DataFrame(index=df.index)
    for coluna, padrao in [("minute", 0), ("second", 0), ("period", 1)]:
        valores = df[coluna] if coluna in df.columns else pd.Series(padrao, index=df.index)
        result[coluna] = pd.to_numeric(valores, errors="coerce").fillna(padrao).astype(int)

    for coluna, padrao in [("type", "Desconhecido"), ("team", "Não informado"),
                           ("player", "Não informado")]:
        valores = df[coluna] if coluna in df.columns else pd.Series(padrao, index=df.index)
        result[coluna] = valores.fillna(padrao).astype(str)

    # StatsBombPy distribui os resultados por colunas específicas de cada tipo de evento.
    colunas_resultado = [
        "outcome", "shot_outcome", "pass_outcome", "duel_outcome",
        "goalkeeper_outcome", "dribble_outcome", "foul_committed_card",
        "bad_behaviour_card", "interception_outcome", "clearance_outcome",
    ]
    disponiveis = [c for c in colunas_resultado if c in df.columns]
    if disponiveis:
        result["outcome"] = df[disponiveis].fillna("").astype(str).apply(
            lambda row: next((v for v in row if v and v.lower() != "nan"), ""), axis=1
        )
    else:
        result["outcome"] = ""

    # A fonte oficial é pass_goal_assist. Como salvaguarda, também cruzamos
    # pass_assisted_shot_id com o ID de uma finalização cujo resultado foi gol.
    assistencias = pd.Series(False, index=df.index)
    if "pass_goal_assist" in df.columns:
        assistencias = df["pass_goal_assist"].map(_valor_verdadeiro)
    if "pass_assisted_shot_id" in df.columns and "id" in df.columns:
        tipos = df.get("type", pd.Series("", index=df.index)).astype(str)
        resultado_gol = df.get("shot_outcome", pd.Series("", index=df.index)).astype(str).str.lower().eq("goal")
        ids_gols = set(df.loc[tipos.eq("Shot") & resultado_gol, "id"].dropna().astype(str))
        vinculadas = df["pass_assisted_shot_id"].astype(str).isin(ids_gols)
        assistencias = assistencias | vinculadas
    result["is_assist"] = assistencias.astype(bool)

    detalhes = [c for c in ["duel_type", "pass_type", "shot_type", "foul_committed_type",
                            "substitution_replacement", "foul_committed_card", "bad_behaviour_card"]
                if c in df.columns]
    result["detail"] = (
        df[detalhes].fillna("").astype(str).agg(" ".join, axis=1) if detalhes else ""
    )
    result["minutes_played"] = pd.NA
    return result


def _clock_to_seconds(value: Any) -> float | None:
    """Converte relógios StatsBomb (MM:SS ou HH:MM:SS.mmm) em segundos."""
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value) * 60
    text = str(value).strip()
    if not text:
        return None
    try:
        parts = text.split(":")
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    except (TypeError, ValueError):
        return None
    return None


def _calcular_minutos_por_escalacao(lineups: Any, events: pd.DataFrame) -> dict[tuple[str, str], float]:
    """Calcula minutos a partir dos intervalos de participação fornecidos por sb.lineups().

    A StatsBomb disponibiliza posições com campos `from` e `to`. Quando o fim
    está vazio, usa o último instante observado na partida. Não estima minutos
    a partir do primeiro e último evento individual do jogador.
    """
    if events.empty:
        return {}
    fim_partida = float((events["minute"] * 60 + events["second"]).max())
    resultado: dict[tuple[str, str], float] = {}

    if not isinstance(lineups, dict):
        return resultado

    for equipe, elenco in lineups.items():
        if not isinstance(elenco, pd.DataFrame) or elenco.empty:
            continue
        for _, jogador in elenco.iterrows():
            nome = jogador.get("player_name")
            if not nome or pd.isna(nome):
                continue
            intervalos = jogador.get("positions", [])
            if not isinstance(intervalos, (list, tuple)):
                intervalos = []
            total_segundos = 0.0
            encontrou_intervalo = False
            for posicao in intervalos:
                if not isinstance(posicao, dict):
                    continue
                inicio = _clock_to_seconds(posicao.get("from"))
                fim = _clock_to_seconds(posicao.get("to"))
                if inicio is None:
                    continue
                if fim is None:
                    fim = fim_partida
                if fim >= inicio:
                    total_segundos += fim - inicio
                    encontrou_intervalo = True
            if encontrou_intervalo:
                resultado[(str(equipe), str(nome))] = round(total_segundos / 60, 2)
    return resultado


def carregar_eventos(match_id: int) -> tuple[pd.DataFrame, str, str]:
    """Retorna eventos, origem e identificação da partida.

    Use 999999 para a partida demonstrativa local. Outros IDs consultam StatsBomb.
    """
    if int(match_id) == DEMO_MATCH_ID:
        return pd.DataFrame(DEMO_EVENTS), "Dados demonstrativos simulados", "Azul FC x Vermelho FC"
    try:
        raw = sb.events(match_id=int(match_id))
        events = _normalizar_statsbomb(raw)
        teams = sorted(events["team"].dropna().unique().tolist())
        title = " x ".join(teams[:2]) if teams else f"Partida {match_id}"

        # A consulta de escalações é separada: se não estiver disponível, não
        # perdemos os eventos; o perfil informará que os minutos não puderam ser obtidos.
        try:
            lineups = sb.lineups(match_id=int(match_id))
            minutos = _calcular_minutos_por_escalacao(lineups, events)
            if minutos:
                events["minutes_played"] = events.apply(
                    lambda row: minutos.get((str(row["team"]), str(row["player"])), pd.NA), axis=1
                )
        except Exception:
            pass

        origem = "StatsBomb API licenciada" if (os.getenv("SB_USERNAME") and os.getenv("SB_PASSWORD")) else "StatsBomb Open Data"
        return events, origem, title
    except Exception as exc:
        raise RuntimeError(
            f"Não foi possível carregar a partida {match_id} no StatsBomb. "
            f"Verifique o ID e a conexão. Detalhe: {exc}"
        ) from exc


def listar_jogadores(events: pd.DataFrame) -> list[str]:
    if events.empty or "player" not in events:
        return []
    return sorted(p for p in events["player"].dropna().unique().tolist()
                  if p and p != "Não informado")


def filtrar_periodo(events: pd.DataFrame, periodo: int | None = None) -> pd.DataFrame:
    """Filtra pelo número de período StatsBomb: 1/2 tempos, 3/4 prorrogação, 5 penáltis."""
    if periodo is None:
        return events.copy()
    if "period" not in events.columns:
        raise ValueError("Os dados desta partida não possuem a coluna period.")
    return events[pd.to_numeric(events["period"], errors="coerce") == int(periodo)].copy()


def perfil_jogador(events: pd.DataFrame, jogador: str, periodo: int | None = None) -> dict:
    """Calcula métricas do jogador; minutos vêm das posições/escalações StatsBomb."""
    todos_eventos = events[events["player"].astype(str) == jogador].copy()
    if todos_eventos.empty:
        raise ValueError(f"Jogador '{jogador}' não encontrado nesta partida.")
    dados = filtrar_periodo(todos_eventos, periodo)
    tipos = dados["type"].astype(str).str.lower()
    detalhes = dados.get("detail", pd.Series([""] * len(dados), index=dados.index)).astype(str).str.lower()
    passes = int(tipos.eq("pass").sum())
    finalizacoes = int(tipos.eq("shot").sum())
    desarmes = int((tipos.str.contains("interception|tackle", regex=True) |
                    detalhes.str.contains("tackle", regex=False)).sum())
    gols = int((tipos.eq("shot") & dados["outcome"].astype(str).str.lower().eq("goal")).sum())
    assistencias = int(dados.get("is_assist", pd.Series(False, index=dados.index)).fillna(False).astype(bool).sum())

    minutos_disponiveis = todos_eventos.get("minutes_played", pd.Series(dtype="float64")).dropna()
    minutos_jogados = float(minutos_disponiveis.iloc[0]) if not minutos_disponiveis.empty else None
    observacao = (
        "Calculado a partir dos intervalos de participação informados nas escalações StatsBomb."
        if minutos_jogados is not None
        else "Minutos não disponibilizados nas escalações desta partida; não foi usada estimativa baseada nos eventos."
    )
    return {
        "jogador": jogador,
        "passes": passes,
        "finalizacoes": finalizacoes,
        "desarmes_interceptacoes": desarmes,
        "gols": gols,
        "assistencias": assistencias,
        "minutos_jogados": minutos_jogados,
        "observacao_minutos": observacao,
        "periodo_analisado": periodo,
    }


def eventos_principais(events: pd.DataFrame) -> pd.DataFrame:
    """Inclui gols, finalizações, cartões, faltas, substituições e passes-assistência."""
    if events.empty:
        return events.copy()
    tipos = events["type"].astype(str).str.lower()
    detalhes = events.get("detail", pd.Series([""] * len(events), index=events.index)).astype(str).str.lower()
    assistencias = events.get("is_assist", pd.Series(False, index=events.index)).fillna(False).astype(bool)
    mask = (
        tipos.str.contains("goal|shot|card|foul|substitution", regex=True)
        | detalhes.str.contains("yellow|red|card", regex=True)
        | assistencias
    )
    return events[mask].sort_values(["period", "minute", "second"], ascending=True)


def placar(events: pd.DataFrame) -> dict:
    """Conta gols sem duplicar registros auxiliares do tipo Goal."""
    gols = {}
    if events.empty:
        return gols
    tipos = events["type"].astype(str).str.lower()
    shots_com_gol = (tipos == "shot") & events["outcome"].astype(str).str.contains("Goal", case=False)
    marcacoes = events[shots_com_gol] if shots_com_gol.any() else events[tipos == "goal"]
    for team in events["team"].dropna().unique():
        gols[str(team)] = int((marcacoes["team"] == team).sum())
    return gols
