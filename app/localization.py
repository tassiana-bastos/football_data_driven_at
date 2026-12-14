"""Tradução de rótulos StatsBomb para português, preservando dados originais."""
from __future__ import annotations
import pandas as pd

TIPOS_EVENTO_PT = {
    "Pass": "Passe", "Ball Receipt*": "Recepção de bola", "Carry": "Condução de bola",
    "Pressure": "Pressão", "Duel": "Disputa de bola", "Block": "Bloqueio",
    "Offside": "Impedimento", "Clearance": "Corte / afastamento", "Interception": "Interceptação",
    "Dribble": "Drible", "Shot": "Finalização", "Goal Keeper": "Ação do goleiro",
    "Goal": "Gol", "Foul Committed": "Falta cometida", "Foul Won": "Falta sofrida",
    "Bad Behaviour": "Conduta antidesportiva", "Injury Stoppage": "Parada por lesão",
    "Referee Ball-Drop": "Bola ao chão do árbitro", "Substitution": "Substituição",
    "Tactical Shift": "Alteração tática", "Half Start": "Início do tempo", "Half End": "Fim do tempo",
    "Player Off": "Jogador sai", "Player On": "Jogador entra", "50/50": "Disputa dividida",
    "Miscontrol": "Domínio incorreto", "Dispossessed": "Desarmado / perdeu a posse",
    "Shield": "Proteção da bola", "Ball Recovery": "Recuperação da bola", "Dribbled Past": "Driblado",
    "Error": "Erro", "Own Goal Against": "Gol contra", "Own Goal For": "Gol contra a favor",
    "Starting XI": "Escalação inicial",
}

RESULTADOS_PT = {
    "Complete": "Completo", "Incomplete": "Incompleto", "Out": "Para fora",
    "Blocked": "Bloqueado", "Saved": "Defendido pelo goleiro", "Goal": "Gol",
    "Off T": "Para fora", "Wayward": "Desviado", "Post": "Na trave",
    "Saved To Post": "Defendido e foi à trave", "Success": "Sucesso", "Won": "Vencida",
    "Lost": "Perdida", "Success In Play": "Sucesso em jogo", "Success Out": "Sucesso para fora",
    "In Play": "Em jogo", "Claim": "Defendida / agarrada", "Punch": "Socada",
    "Clear": "Afastada", "Collected": "Recolhida", "Touched Out": "Desviada para fora",
    "Pass Offside": "Passe em impedimento", "Offside": "Impedimento",
}


def traduzir_tipo(valor) -> str:
    if valor is None or pd.isna(valor):
        return ""
    texto = str(valor)
    return TIPOS_EVENTO_PT.get(texto, texto)


def traduzir_resultado(valor) -> str:
    if valor is None or pd.isna(valor):
        return ""
    texto = str(valor)
    return RESULTADOS_PT.get(texto, texto)


def eventos_para_exibicao(eventos: pd.DataFrame) -> pd.DataFrame:
    """Cria colunas amigáveis em português, sem alterar os valores originais."""
    if eventos.empty:
        return eventos.copy()
    df = eventos.copy()
    df["evento_pt"] = df["type"].map(traduzir_tipo)
    df["resultado_pt"] = df["outcome"].map(traduzir_resultado) if "outcome" in df.columns else ""
    df["assistencia_pt"] = (
        df.get("is_assist", pd.Series(False, index=df.index)).fillna(False).astype(bool)
        .map({True: "Sim", False: "Não"})
    )
    colunas = {
        "minute": "Minuto", "second": "Segundo", "period": "Período",
        "evento_pt": "Evento", "team": "Equipe", "player": "Jogador",
        "resultado_pt": "Resultado", "assistencia_pt": "Assistência",
    }
    return df.rename(columns=colunas)


def eventos_para_prompt(eventos: pd.DataFrame, limite: int = 40) -> list[dict]:
    """Prepara eventos em português e identifica explicitamente os passes para gol."""
    if eventos.empty:
        return []
    registros = []
    for _, row in eventos.head(limite).iterrows():
        registros.append({
            "minuto": int(row.get("minute", 0)),
            "periodo": int(row.get("period", 1)),
            "evento": traduzir_tipo(row.get("type", "")),
            "equipe": str(row.get("team", "")),
            "jogador": str(row.get("player", "")),
            "resultado": traduzir_resultado(row.get("outcome", "")),
            "assistencia": bool(row.get("is_assist", False)),
        })
    return registros


def filtrar_por_tipo_pt(eventos: pd.DataFrame, tipos_pt: list[str]) -> pd.DataFrame:
    selecionados = set(tipos_pt)
    return eventos[eventos["type"].map(traduzir_tipo).isin(selecionados)].copy()
