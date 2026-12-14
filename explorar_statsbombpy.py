"""Explorador interativo do StatsBombPy.

Lista competições/temporadas, encontra IDs de partidas e exporta eventos,
escalações e estatísticas disponíveis. Usa StatsBomb Open Data sem credenciais
ou a API licenciada quando SB_USERNAME/SB_PASSWORD estiverem configuradas.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import pandas as pd
from dotenv import load_dotenv
from statsbombpy import sb

load_dotenv()

EXPORT_DIR = Path("data") / "statsbomb_exploration"


def credenciais() -> dict[str, str] | None:
    """Credenciais da API comercial StatsBomb (não são a chave Groq)."""
    user = os.getenv("SB_USERNAME")
    password = os.getenv("SB_PASSWORD")
    if user and password:
        return {"user": user, "passwd": password}
    return None


def chamar(func, **kwargs):
    """Chama StatsBombPy usando credenciais se ambas estiverem configuradas."""
    creds = credenciais()
    if creds:
        kwargs["creds"] = creds
    return func(**kwargs)


def salvar_dataframe(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"[OK] CSV salvo: {path} ({len(df)} linhas)")


def listar_competicoes() -> pd.DataFrame:
    print("\nConsultando competições e temporadas disponíveis...")
    df = chamar(sb.competitions)
    if not isinstance(df, pd.DataFrame):
        df = pd.DataFrame(df)
    if df.empty:
        raise RuntimeError("A consulta não retornou competições.")
    salvar_dataframe(df, EXPORT_DIR / "competicoes_temporadas.csv")
    colunas = [c for c in ["competition_id", "competition_name", "country_name",
                            "season_id", "season_name", "competition_gender"] if c in df.columns]
    print("\nCOMPETIÇÕES E TEMPORADAS")
    print(df[colunas].to_string(index=False, max_rows=80))
    return df


def listar_partidas(competition_id: int, season_id: int) -> pd.DataFrame:
    print(f"\nConsultando partidas: competition_id={competition_id}, season_id={season_id}...")
    df = chamar(sb.matches, competition_id=int(competition_id), season_id=int(season_id))
    if not isinstance(df, pd.DataFrame):
        df = pd.DataFrame(df)
    if df.empty:
        raise RuntimeError("Não foram encontradas partidas para essa competição/temporada.")
    salvar_dataframe(df, EXPORT_DIR / f"partidas_competicao_{competition_id}_temporada_{season_id}.csv")
    colunas = [c for c in ["match_id", "match_date", "kick_off", "home_team", "home_score",
                            "away_score", "away_team", "competition_stage"] if c in df.columns]
    print("\nPARTIDAS E IDs")
    print(df[colunas].to_string(index=False, max_rows=100))
    return df


def salvar_json(obj: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, default=str)
    print(f"[OK] JSON salvo: {path}")


def explorar_partida(match_id: int, incluir_lineups: bool = True) -> None:
    pasta = EXPORT_DIR / f"match_{int(match_id)}"
    pasta.mkdir(parents=True, exist_ok=True)
    print(f"\nConsultando eventos reais da partida {match_id}...")

    eventos = chamar(sb.events, match_id=int(match_id))
    if isinstance(eventos, pd.DataFrame):
        salvar_dataframe(eventos, pasta / "eventos.csv")
        print("\nColunas disponíveis nos eventos:")
        print(", ".join(map(str, eventos.columns.tolist())))
        colunas_resumo = [c for c in ["minute", "second", "period", "type", "team", "player",
                                      "pass_outcome", "shot_outcome", "foul_committed_card"] if c in eventos.columns]
        if colunas_resumo:
            print("\nAmostra de eventos:")
            print(eventos[colunas_resumo].head(15).to_string(index=False))
        # Exportação compacta das principais colunas, preservando as colunas existentes.
        salvar_dataframe(eventos, pasta / "eventos_completos.csv")
    else:
        salvar_json(eventos, pasta / "eventos.json")

    if incluir_lineups:
        try:
            lineups = chamar(sb.lineups, match_id=int(match_id))
            salvar_json(lineups, pasta / "escalacoes.json")
            if isinstance(lineups, pd.DataFrame):
                salvar_dataframe(lineups, pasta / "escalacoes.csv")
            elif isinstance(lineups, dict):
                frames = []
                for equipe, dados in lineups.items():
                    if isinstance(dados, pd.DataFrame):
                        temp = dados.copy()
                    elif isinstance(dados, list):
                        temp = pd.DataFrame(dados)
                    else:
                        continue
                    temp.insert(0, "team", equipe)
                    frames.append(temp)
                if frames:
                    salvar_dataframe(pd.concat(frames, ignore_index=True), pasta / "escalacoes.csv")
        except Exception as exc:
            print(f"[AVISO] Escalações indisponíveis: {exc}")

    # Estatísticas de jogador por partida podem depender do endpoint/licença disponível.
    try:
        stats = chamar(sb.player_match_stats, match_id=int(match_id))
        salvar_json(stats, pasta / "estatisticas_jogadores_partida.json")
        if isinstance(stats, pd.DataFrame):
            salvar_dataframe(stats, pasta / "estatisticas_jogadores_partida.csv")
        elif isinstance(stats, list):
            salvar_dataframe(pd.DataFrame(stats), pasta / "estatisticas_jogadores_partida.csv")
    except Exception as exc:
        print(f"[INFO] Estatísticas avançadas de jogador não retornadas por este acesso: {exc}")

    print(f"\nExploração concluída. Arquivos em: {pasta.resolve()}")
    print("Use o match_id impresso na listagem de partidas para testar FastAPI e Streamlit.")


def modo_interativo() -> None:
    competicoes = listar_competicoes()
    cols = [c for c in ["competition_id", "competition_name", "country_name",
                        "season_id", "season_name", "competition_gender"] if c in competicoes.columns]
    tabela = competicoes[cols].drop_duplicates().reset_index(drop=True)
    print("\nEscolha uma linha da tabela (índice começando em 0):")
    tabela.insert(0, "indice", tabela.index)
    print(tabela.to_string(index=False, max_rows=100))
    indice = int(input("\nÍndice da competição/temporada: ").strip())
    escolha = tabela.loc[tabela["indice"] == indice]
    if escolha.empty:
        raise ValueError("Índice inválido.")
    competition_id = int(escolha.iloc[0]["competition_id"])
    season_id = int(escolha.iloc[0]["season_id"])
    partidas = listar_partidas(competition_id, season_id)
    if "match_id" not in partidas.columns:
        raise RuntimeError("A listagem não contém a coluna match_id.")
    match_id = int(input("\nDigite o match_id que deseja explorar: ").strip())
    if match_id not in set(pd.to_numeric(partidas["match_id"], errors="coerce").dropna().astype(int)):
        print("[AVISO] O ID digitado não apareceu na listagem selecionada; tentando consultar mesmo assim.")
    explorar_partida(match_id)


def main() -> None:
    parser = argparse.ArgumentParser(description="Explorador StatsBombPy para obter IDs e dados de partidas.")
    parser.add_argument("--competitions", action="store_true", help="Lista e exporta competições/temporadas.")
    parser.add_argument("--matches", nargs=2, metavar=("COMPETITION_ID", "SEASON_ID"),
                        help="Lista partidas de uma competição e temporada.")
    parser.add_argument("--match-id", type=int, help="Exporta eventos e escalações de uma partida.")
    parser.add_argument("--no-lineups", action="store_true", help="Não consulta escalações.")
    args = parser.parse_args()

    print("StatsBombPy Explorer")
    print("Acesso:", "API licenciada (credenciais SB_*)" if credenciais() else "StatsBomb Open Data (público)")
    try:
        if args.match_id:
            explorar_partida(args.match_id, incluir_lineups=not args.no_lineups)
        elif args.matches:
            partidas = listar_partidas(int(args.matches[0]), int(args.matches[1]))
            print("\nCopie um valor da coluna match_id para --match-id.")
        elif args.competitions:
            listar_competicoes()
        else:
            modo_interativo()
    except KeyboardInterrupt:
        print("\nOperação cancelada.")
    except Exception as exc:
        print(f"\nERRO: {exc}")
        print("Verifique a conexão, a instalação de statsbombpy e a disponibilidade dos dados.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
