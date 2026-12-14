# Guia: Groq + StatsBombPy com dados reais

## 1. Entenda as duas credenciais

- `GROQ_API_KEY`: autentica o modelo de linguagem na Groq. Não concede acesso a jogos.
- `SB_USERNAME` e `SB_PASSWORD`: credenciais de uma conta StatsBomb com licença comercial. Não são necessárias para o StatsBomb Open Data público.

## 2. Instale as dependências

Na raiz do projeto e com o ambiente virtual ativado:

```powershell
pip install -r requirements.txt
```

## 3. Configure o arquivo .env

Copie `.env.example` para `.env`. Informe sua chave Groq. Se não possuir uma licença StatsBomb, deixe `SB_USERNAME` e `SB_PASSWORD` vazios.

## 4. Descubra competições, temporadas e IDs

```powershell
python explorar_statsbombpy.py
```

O modo interativo lista as competições/temporadas, permite escolher uma linha, lista as partidas dessa seleção e solicita o `match_id`. O script também salva os resultados em `data/statsbomb_exploration/`.

Comandos alternativos:

```powershell
python explorar_statsbombpy.py --competitions
python explorar_statsbombpy.py --matches COMPETITION_ID SEASON_ID
python explorar_statsbombpy.py --match-id MATCH_ID
```

Substitua os identificadores pelos valores exibidos pelo script. Não use o ID demonstrativo `999999` quando quiser testar dados reais.

## 5. Consulte os dados exportados

Para cada partida, o explorador tenta salvar:

- `eventos.csv` e `eventos_completos.csv`: eventos e atributos disponíveis;
- `escalacoes.json` e, quando possível, `escalacoes.csv`;
- `estatisticas_jogadores_partida.json` e CSV, quando o endpoint estiver disponível para seu tipo de acesso.

A disponibilidade de estatísticas avançadas pode depender da versão do pacote e da licença StatsBomb. Os eventos e escalações do Open Data são o caminho de teste padrão.

## 6. Use o ID nas aplicações

### Streamlit

Execute `python run_streamlit.py`, informe o `match_id` encontrado e explore resumo, eventos, jogadores, gráficos e comparação.

### FastAPI

Execute `python run_api.py` e acesse `http://127.0.0.1:8000/docs`. Nos corpos dos endpoints, substitua `999999` pelo ID real. Exemplo de formato:

```json
{
  "match_id": 1234567
}
```

O número acima é apenas um exemplo de formato; use um ID efetivamente retornado pelo seu explorador. Para perfil, inclua também `player_name` exatamente como aparece nos eventos.

## 7. Teste a Groq

Com `.env` preenchido, execute a aplicação. O serviço LLM carrega as variáveis de ambiente e tenta chamar a Groq. A chave não é impressa na interface. Se houver erro de autenticação, modelo indisponível, limite de uso ou falha de rede, a aplicação usa o fallback local e identifica esse modo na resposta.

## 8. Boas práticas

- Nunca publique `.env` ou sua chave Groq no GitHub.
- Não confunda a chave Groq com as credenciais comerciais StatsBomb.
- Confira o `match_id`, a competição e a temporada antes de analisar.
- Cite StatsBomb como fonte em relatórios e trabalhos que utilizem os dados; respeite os termos de uso e a atribuição indicados pelo projeto Open Data.
- Os dados abertos cobrem somente determinadas competições/temporadas; nem toda partida de futebol está disponível.
