"""API REST de análise de partidas com validação Pydantic de entrada e saída."""
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.data_service import (
    carregar_eventos, perfil_jogador, eventos_principais, placar, listar_jogadores,
)
from app.llm_service import gerar_com_llm
from app.localization import eventos_para_prompt

app = FastAPI(
    title="Football Data-Driven API",
    description="API didática para análise de partidas com StatsBombPy e LLM.",
    version="1.1.0",
)


class StrictResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MatchRequest(BaseModel):
    match_id: int = Field(default=999999, gt=0, description="ID StatsBomb; 999999 é a partida demonstrativa.")


class PlayerRequest(MatchRequest):
    player_name: str = Field(min_length=2, max_length=100)


class NarrativeRequest(MatchRequest):
    style: Literal["formal", "humoristico", "técnico"] = "formal"


class EventSummary(StrictResponse):
    minuto: int
    periodo: int
    evento: str
    equipe: str
    jogador: str
    resultado: str
    assistencia: bool


class SummaryResponse(StrictResponse):
    match_id: int
    match: str
    source: str
    score: dict[str, int]
    events: list[EventSummary]
    summary: str
    llm_mode: str


class PlayerProfileData(StrictResponse):
    jogador: str
    passes: int
    finalizacoes: int
    desarmes_interceptacoes: int
    gols: int
    assistencias: int
    minutos_jogados: float | None
    observacao_minutos: str
    periodo_analisado: int | None = None


class PlayerProfileResponse(StrictResponse):
    match_id: int
    match: str
    source: str
    profile: PlayerProfileData


class NarrativeResponse(StrictResponse):
    match_id: int
    style: Literal["formal", "humoristico", "técnico"]
    source: str
    narrative: str
    llm_mode: str


class PlayersResponse(StrictResponse):
    match_id: int
    source: str
    players: list[str]


class HomeResponse(StrictResponse):
    message: str
    docs: str
    demo_match_id: int


class HealthResponse(StrictResponse):
    status: Literal["ok"]


@app.get("/", response_model=HomeResponse)
def home():
    return {"message": "Football Data-Driven API online", "docs": "/docs", "demo_match_id": 999999}


@app.get("/health", response_model=HealthResponse)
def health():
    return {"status": "ok"}


@app.post("/match_summary", response_model=SummaryResponse)
def match_summary(request: MatchRequest):
    try:
        df, source, title = carregar_eventos(request.match_id)
        principais = eventos_principais(df)
        score = placar(df)
        linhas = eventos_para_prompt(principais, limite=50)
        assistencias = [evento for evento in linhas if evento["assistencia"]]
        fallback = (
            f"{title}. Placar registado: {score}. Foram identificados {len(principais)} eventos principais "
            f"e {len(assistencias)} passe(s) para golo assinalado(s) pela StatsBomb. Destaques: "
            + ("; ".join(
                f"aos {r['minuto']} minutos: {r['evento']} de {r['jogador']} ({r['equipe']})"
                + (" — assistência" if r["assistencia"] else "")
                for r in linhas[:10]
            ) or "sem eventos principais.")
        )
        prompt = (
            "Produza um resumo factual da partida em português europeu. Use exclusivamente os dados fornecidos. "
            "Inclua o placar, os principais acontecimentos e as assistências identificadas explicitamente pelo campo "
            "assistencia=true. Não atribua assistência a outro jogador nem deduza uma assistência sem esse indicador. "
            "Não invente nomes, placares ou eventos.\n"
            f"Partida: {title}. Placar por equipe: {score}. Eventos: {linhas}"
        )
        summary, mode = gerar_com_llm(prompt, fallback)
        return {
            "match_id": request.match_id, "match": title, "source": source,
            "score": score, "events": linhas, "summary": summary, "llm_mode": mode,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/player_profile", response_model=PlayerProfileResponse)
def player_profile(request: PlayerRequest):
    try:
        df, source, title = carregar_eventos(request.match_id)
        profile = perfil_jogador(df, request.player_name)
        return {"match_id": request.match_id, "match": title, "source": source, "profile": profile}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/narrative", response_model=NarrativeResponse)
def narrative(request: NarrativeRequest):
    try:
        df, source, title = carregar_eventos(request.match_id)
        eventos = eventos_para_prompt(eventos_principais(df), limite=50)
        estilos = {
            "formal": "formal, objetivo e jornalístico",
            "humoristico": "bem-humorado, leve e criativo, sem desrespeitar jogadores",
            "técnico": "técnico, com foco na leitura tática e nos acontecimentos",
        }
        fallback = f"Narração ({request.style}) de {title}: " + "; ".join(
            f"aos {e['minuto']} minutos: {e['evento']} de {e['jogador']} ({e['equipe']})"
            + (" — assistência" if e["assistencia"] else "") for e in eventos[:12]
        )
        prompt = (
            f"Crie uma narração em português europeu no estilo {estilos[request.style]}. "
            "Use somente os eventos abaixo. Quando assistencia=true, identifique o passe como assistência. "
            "Não atribua assistências não assinaladas. Preserve nomes próprios e não invente factos nem placar.\n"
            f"Partida: {title}. Origem: {source}. Eventos: {eventos}"
        )
        text, mode = gerar_com_llm(prompt, fallback)
        return {"match_id": request.match_id, "style": request.style, "source": source,
                "narrative": text, "llm_mode": mode}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/players", response_model=PlayersResponse)
def players(match_id: int = Query(default=999999, gt=0)):
    try:
        df, source, _ = carregar_eventos(match_id)
        return {"match_id": match_id, "source": source, "players": listar_jogadores(df)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
