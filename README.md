# Football Data-Driven App — DR3 AT

Aplicação didática de análise de uma partida de futebol, desenvolvida com Python, StatsBombPy, FastAPI, Pydantic, Streamlit e LangChain.

## Funcionalidades

- Consulta de eventos de partidas via StatsBombPy (StatsBomb Open Data).
- Partida demonstrativa local `999999`, identificada como simulada, para testar a aplicação sem depender da rede.
- Sumarização dos eventos e narração em estilos formal, humorístico e técnico.
- Perfil de jogador com passes, finalizações, desarmes/interceptações, gols, assistências e minutos jogados quando disponíveis nas escalações StatsBomb.
- API FastAPI com validação Pydantic de entradas e saídas em todos os endpoints, incluindo modelos de resposta para sumarização, perfil, narração, jogadores, página inicial e saúde.
- Interface Streamlit com filtros, tabelas, gráficos e comparação entre dois jogadores.
- Agente ReAct com ferramentas LangChain para consultar eventos, estatísticas e comparar jogadores.
- Modo local alternativo quando a chave Groq não estiver configurada.

## Requisitos

- Python 3.8 ou superior.
- VSCode ou outra IDE de sua escolha e extensão Python.
- Conexão à internet para consultar partidas reais no StatsBomb Open Data e para usar Groq.

## Obter IDs e explorar dados reais com StatsBombPy

Consulte também `docs/guia_statsbombpy.md` para o passo a passo completo. O script `explorar_statsbombpy.py` lista competições e temporadas disponíveis, consulta os jogos e seus `match_id`, e exporta eventos e escalações para CSV/JSON.

```powershell
python explorar_statsbombpy.py
```

O modo interativo pede que você escolha uma competição/temporada e depois um `match_id`. Também é possível executar cada etapa separadamente:

```powershell
python explorar_statsbombpy.py --competitions
python explorar_statsbombpy.py --matches  competition_id season_id
python explorar_statsbombpy.py --match-id  match_id
```

Substitua `competition_id`, `season_id` e `match_id` pelos números retornados pelo próprio explorador. Os arquivos serão salvos em `data/statsbomb_exploration/`.

**Atenção às credenciais:** a chave `GROQ_API_KEY` não autentica na StatsBomb. Por padrão, StatsBombPy usa o StatsBomb Open Data público, sem chave. Se você tiver acesso comercial licenciado, configure `SB_USERNAME` e `SB_PASSWORD` no `.env`; o script detecta essas variáveis e tenta usar a API autenticada. O acesso comercial depende da licença e das competições autorizadas.

## Configuração no VSCode (Windows / PowerShell)

Abra a pasta do projeto no VSCode e execute no terminal:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Se o PowerShell bloquear a ativação do ambiente, execute:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Copie `.env.example` para `.env` e preencha `GROQ_API_KEY` se desejar utilizar o LLM e o agente ReAct com Groq. Não publique o arquivo `.env` no GitHub.

## Executar a versão FastAPI

```powershell
python run_api.py
```

Abra `http://127.0.0.1:8000/docs` para testar os endpoints interativamente.

### Endpoints

- `GET /` — boas-vindas.
- `GET /health` — estado da API.
- `GET /players?match_id=999999` — lista jogadores.
- `POST /match_summary` — sumarização da partida.
- `POST /player_profile` — perfil detalhado de jogador.
- `POST /narrative` — narração personalizada.

Exemplo de corpo para `POST /match_summary`:

```json
{"match_id": 999999}
```

Exemplo para `POST /player_profile`:

```json
{"match_id": 999999, "player_name": "João Costa"}
```

Exemplo para `POST /narrative`:

```json
{"match_id": 999999, "style": "formal"}
```

## Executar a versão Streamlit

Em outro terminal, com o ambiente virtual ativado:

```powershell
python run_streamlit.py
```

A aplicação abrirá no navegador. Informe `999999` para carregar a partida demonstrativa. Para dados reais, informe um ID de partida disponível no StatsBomb Open Data.

## Perguntas de exemplo para o agente

- Quem teve mais passes na partida?
- Qual jogador teve mais finalizações no primeiro tempo?
- Quem deu mais passes no segundo tempo?
- Quem registrou mais assistências na partida?
- Quais foram os gols?
- Compare João Costa e Pedro Lima no segundo tempo.

O agente usa ferramentas Python para consultar os dados. Sem chave Groq, o fallback local responde a um conjunto limitado de perguntas e informa que não utilizou o LLM.

## Observações metodológicas

- A partida `999999` contém dados fictícios criados exclusivamente para demonstração e teste local.
- Para partidas reais, a aplicação consulta os eventos disponibilizados pelo StatsBombPy.
- As assistências são identificadas pelo indicador `pass_goal_assist` da StatsBomb e, quando possível, pelo vínculo `pass_assisted_shot_id` com uma finalização convertida em golo.
- Os minutos jogados são calculados pelos intervalos `from`/`to` da lista de posições fornecida por `sb.lineups()`. Se a fonte não disponibilizar esses intervalos, a aplicação informa que os minutos não estão disponíveis; não estima o tempo a partir dos eventos individuais.
- As consultas temporais do agente usam a coluna `period` da StatsBomb: 1 (primeiro tempo), 2 (segundo tempo), 3 e 4 (prorrogação) e 5 (disputa por penáltis). Não se usa `minute <= 45` para identificar o primeiro tempo.
- Os campos disponíveis podem variar entre partidas e versões dos dados. Por isso, os dados são normalizados antes da análise.
- Respostas de LLM são geração de linguagem e devem ser conferidas com os eventos originais.
- A versão FastAPI e a versão Streamlit são executáveis separadamente, mas compartilham a camada de dados e as funções de análise.

## Estrutura

```text
football_data_driven_at/
├── app/
│   ├── __init__.py
│   ├── agent_service.py
│   ├── api.py
│   ├── data_service.py
│   ├── llm_service.py
│   └── streamlit_app.py
├── docs/
│   ├── guia_statsbombpy.md
├── .env.example
├── explorar_statsbombpy.py
├── .gitignore
├── README.md
├── requirements.txt
├── run_api.py
├── run_streamlit.py
└── testar_groq.py
```

## Publicação no GitHub

Crie um repositório vazio e, na pasta do projeto, execute:

```powershell
git init
git add .
git commit -m "chore: estrutura inicial do projeto"
git add app/data_service.py app/llm_service.py
git commit -m "feat: integração StatsBomb e serviços de análise"
git add app/api.py run_api.py
git commit -m "feat: API FastAPI com validação Pydantic"
git add app/agent_service.py app/streamlit_app.py run_streamlit.py
git commit -m "feat: interface Streamlit e agente ReAct"
git add README.md requirements.txt docs
git commit -m "docs: documentação"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/SEU_REPOSITORIO.git
git push -u origin main
```

Substitua a URL pelo endereço do seu repositório. O histórico deve refletir os commits realizados durante o desenvolvimento; não é adequado fabricar datas ou commits retroativos.


## Diagnóstico Groq e tradução dos eventos

O arquivo `.env` deve ficar na raiz do projeto. Execute `python testar_groq.py` para validar a leitura da variável e realizar uma chamada real sem imprimir a chave.

O módulo `app/localization.py` traduz os tipos de eventos e resultados mais comuns da StatsBomb para português. Os valores originais continuam preservados na camada de dados; a tradução é aplicada na interface e na preparação dos prompts enviados ao LLM.

Se o diagnóstico encontrar a chave, mas a chamada falhar, verifique se o modelo definido em `GROQ_MODEL` continua disponível na sua conta Groq e se a chave está ativa.
