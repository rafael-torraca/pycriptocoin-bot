# PyCriptoCoinBot

Bot de monitoramento e análise técnica de criptomoedas pelo Telegram, desenvolvido em Python. O projeto consulta dados públicos do mercado Spot da Binance, acompanha uma lista de ativos, gera relatórios técnicos em múltiplos períodos e envia alertas personalizados de preço e mudanças de classificação do mercado.

> **Aviso:** o PyCriptoCoinBot é uma ferramenta informativa e educacional. Suas classificações e indicadores não garantem resultados futuros e não constituem recomendação de compra ou venda. A metodologia de classificação ainda precisa passar por backtesting histórico antes de ser considerada validada.

## Funcionalidades

- **Consulta de preços:** consulta preço atual, variação percentual e absoluta em 24 horas, máxima, mínima e volume negociado.
- **Monitoramento de ativos:** permite cadastrar criptomoedas para acompanhamento automático.
- **Alertas personalizados de preço:** avisa quando um ativo atinge um preço acima ou abaixo do valor definido.
- **Classificação multitemporal:** combina indicadores de diferentes períodos para classificar o cenário do mercado.
- **Interpretação técnica geral:** reúne EMAs, MACD, RSI, volume, variação dos candles e cruzamentos em uma única interpretação por ativo.
- **Notificações de mudança de classificação:** acompanha mudanças de estado e exige confirmações em candles de 1 hora distintos antes de notificar.
- **Persistência local:** utiliza SQLite para armazenar ativos monitorados, alertas, estados e dados auxiliares.
- **Relatórios no Telegram:** apresenta indicadores organizados por período, com formatação e divisão automática de mensagens longas.

## Ativos

O catálogo inclui, entre outros ativos disponíveis no projeto:

- Bitcoin (BTCUSDT)
- Ethereum (ETHUSDT)
- Solana (SOLUSDT)
- BNB (BNBUSDT)
- Cardano (ADAUSDT)
- XRP (XRPUSDT)
- Dogecoin (DOGEUSDT)

Os símbolos consultados utilizam USDT como moeda de cotação. A disponibilidade de cada par depende do mercado Spot da Binance.

## Comandos do Telegram

### Ajuda e informações

| Comando | Descrição |
|---|---|
| `/start` | Apresenta o bot e suas funcionalidades. |
| `/ajuda` | Exibe a lista de comandos disponíveis. |

### Consulta de preços

| Comando | Descrição |
|---|---|
| `/preco bitcoin` | Consulta o preço e as estatísticas de 24 horas do Bitcoin. |
| `/preco ethereum` | Consulta o preço e as estatísticas de 24 horas do Ethereum. |
| `/preco solana` | Consulta o preço e as estatísticas de 24 horas da Solana. |

### Alertas de preço

| Comando | Descrição |
|---|---|
| `/alertas` | Lista os alertas de preço cadastrados. |
| `/alerta bitcoin abaixo 50000` | Avisa quando o Bitcoin atingir um preço abaixo de 50.000 USDT. |
| `/alerta bitcoin acima 60000` | Avisa quando o Bitcoin atingir um preço acima de 60.000 USDT. |
| `/remover_alerta 1` | Exclui o alerta identificado pelo número informado. |
| `/reativar_alerta 1` | Reativa um alerta que já foi disparado. |

### Monitoramento de criptomoedas

| Comando | Descrição |
|---|---|
| `/cadastrar bitcoin` | Adiciona o Bitcoin à lista de monitoramento e gera um relatório técnico. |
| `/listar` | Exibe as criptomoedas cadastradas para monitoramento. |
| `/remover bitcoin` | Remove o Bitcoin da lista de monitoramento. |
| `/mercado` | Apresenta um resumo das condições de mercado dos ativos acompanhados. |

Os exemplos usam Bitcoin, mas os comandos aceitam outros ativos suportados pelo catálogo.

## Como funciona a análise técnica

O bot consulta seis períodos gráficos:

| Período | Uso na análise |
|---|---|
| 1 dia (`1d`) | Período principal — 40% da pontuação. |
| 4 horas (`4h`) | Período principal — 35% da pontuação. |
| 1 hora (`1h`) | Período principal — 20% da pontuação. |
| 15 minutos (`15m`) | Período complementar — 5% da pontuação. |
| 5 minutos (`5m`) | Contexto auxiliar; não altera a pontuação principal. |
| 1 minuto (`1m`) | Contexto auxiliar; não altera a pontuação principal. |

Os pesos da pontuação principal totalizam 100%. Os períodos de 1m e 5m são exibidos para fornecer contexto de curtíssimo prazo, mas não participam do cálculo principal.

### Indicadores utilizados

| Indicador | Configuração / finalidade |
|---|---|
| EMA 9 | Média móvel exponencial curta, usada na leitura de direção e momentum. |
| EMA 21 | Média móvel exponencial intermediária, comparada à EMA 9. |
| EMA 200 | Referência de tendência de prazo mais longo e posição do preço. |
| RSI | Índice de força relativa de 14 períodos; referências tradicionais de sobrevenda em 30 e sobrecompra em 70. |
| MACD | Configuração 12/26/9; avalia momentum, linha de sinal, histograma e posição em relação à linha zero. |
| Volume relativo | Compara o volume do candle atual com a referência dos 20 candles anteriores. |
| Variação | Calcula a variação acumulada dos últimos cinco candles de cada período. |
| Cruzamento das EMAs | Identifica cruzamentos recentes entre as médias curta e intermediária. |

O volume é tratado como informação de atividade/ confirmação e não revela, isoladamente, se a pressão é compradora ou vendedora. Cruzamentos das EMAs também são informações complementares, não sinais suficientes por si sós.

### Classificações de mercado

O classificador pode retornar uma das sete condições:

1. Forte tendência de alta
2. Tendência de alta
3. Recuperação inicial
4. Mercado lateralizado
5. Correção
6. Tendência de baixa
7. Forte tendência de baixa

Quando os dados necessários não estão disponíveis, o sistema informa que a classificação está indisponível, em vez de tratar a falta de dados como uma condição de mercado.

### Confirmação de mudanças

O monitoramento de classificação utiliza candles de 1 hora como referência de avaliação. Uma nova classificação candidata precisa ser observada em dois candles de 1 hora distintos antes de gerar uma notificação. A primeira avaliação estabelece o estado inicial e não é tratada como uma mudança a notificar.

Essa confirmação reduz notificações causadas por oscilações momentâneas, mas não elimina falsos sinais nem garante a precisão da classificação.

## Tecnologias

- **Python** — linguagem principal.
- **python-telegram-bot** — integração com a plataforma Telegram.
- **Binance Spot public market data** — fonte dos dados públicos de mercado.
- **SQLite** — armazenamento local.
- **uv** — gerenciamento do ambiente e execução do projeto.
- **pytest** — testes automatizados.

O projeto utiliza o endpoint público de dados de mercado da Binance (`https://data-api.binance.vision`) e não precisa de uma chave de API da Binance para consultar preços e candles públicos. O token do bot do Telegram continua sendo necessário e deve ser mantido em segredo.

## Requisitos

- Windows 11, Linux ou outro sistema compatível com Python.
- Versão do Python compatível com a configuração definida em `pyproject.toml`.
- [uv](https://docs.astral.sh/uv/) instalado.
- Um bot criado no Telegram por meio do [@BotFather](https://t.me/BotFather).
- Acesso à internet para consultar a Binance e comunicar-se com o Telegram.

## Instalação no Windows (PowerShell)

### 1. Clone o repositório

Depois de publicar este projeto no GitHub, use a URL do seu repositório:

```powershell
git clone https://github.com/SEU_USUARIO/pycriptocoin-bot.git
cd pycriptocoin-bot
```

Substitua `SEU_USUARIO` pela sua conta do GitHub.

### 2. Instale as dependências

Na pasta raiz do projeto, execute:

```powershell
uv sync
```

O `uv` criará ou atualizará o ambiente virtual e instalará as dependências declaradas no projeto.

### 3. Configure o bot do Telegram

1. Abra o Telegram e converse com o [@BotFather](https://t.me/BotFather).
2. Crie um bot e copie o token fornecido.
3. Configure o token e as demais opções exigidas pelo projeto conforme os nomes definidos em `src/pycriptocoin_bot/core/config.py` e no arquivo de exemplo de ambiente, caso exista.
4. Não compartilhe o token e não o publique no GitHub.

Mantenha configurações locais e credenciais em um arquivo `.env` ou no mecanismo de configuração adotado pelo projeto. Esse arquivo não deve ser versionado. Confira se `.env`, bancos de dados locais e outros arquivos com dados privados estão incluídos no `.gitignore`.

### 4. Execute o bot

Na raiz do repositório:

```powershell
uv run python -m pycriptocoin_bot
```

Com o processo em execução, abra a conversa com seu bot no Telegram e envie `/start` ou `/ajuda`.

## Execução dos testes

Para executar toda a suíte de testes:

```powershell
uv run python -m pytest -v
```

Na última execução registrada durante o desenvolvimento desta versão, **205 testes passaram**. Execute os testes novamente após alterações no código para verificar o comportamento da sua cópia do projeto.

## Configurações dos indicadores

Os parâmetros técnicos confirmados na configuração atual incluem:

| Variável | Valor | Descrição |
|---|---:|---|
| `SMART_RSI_PERIOD` | `14` | Período utilizado no RSI. |
| `SMART_RSI_OVERBOUGHT` | `70` | Referência de sobrecompra do RSI. |
| `SMART_RSI_OVERSOLD` | `30` | Referência de sobrevenda do RSI. |
| `SMART_VOLUME_MULTIPLIER` | `2.0` | Multiplicador de referência para confirmação de volume. |
| `TECHNICAL_EMA_SHORT_PERIOD` | `9` | Período da EMA curta. |
| `TECHNICAL_EMA_MEDIUM_PERIOD` | `21` | Período da EMA intermediária. |
| `TECHNICAL_EMA_LONG_PERIOD` | `200` | Período da EMA longa. |
| `TECHNICAL_MACD_FAST_PERIOD` | `12` | Período rápido do MACD. |
| `TECHNICAL_MACD_SLOW_PERIOD` | `26` | Período lento do MACD. |
| `TECHNICAL_MACD_SIGNAL_PERIOD` | `9` | Período da linha de sinal do MACD. |
| `TECHNICAL_CANDLE_LIMIT` | `500` | Limite de candles solicitado para a análise. |

Os nomes e valores efetivamente carregados devem ser conferidos em `core/config.py` e na configuração local da instalação.

## Estrutura do projeto

Visão geral dos principais módulos:

```text
pycriptocoin-bot/
├── src/
│   └── pycriptocoin_bot/
│       ├── __main__.py
│       ├── core/
│       │   └── config.py
│       ├── bot/
│       │   ├── handlers.py
│       │   ├── market_handlers.py
│       │   ├── analysis_handlers.py
│       │   └── error_handlers.py
│       ├── market/
│       │   ├── prices.py
│       │   ├── candles.py
│       │   ├── indicators.py
│       │   ├── multi_timeframe.py
│       │   ├── classification.py
│       │   └── interpretation.py
│       ├── alerts/
│       │   ├── price_alerts.py
│       │   ├── trend_signals.py
│       │   ├── trend_monitor.py
│       │   └── classification_monitor.py
│       └── database/
│           ├── connection.py
│           ├── models.py
│           ├── analysis_cache.py
│           └── classification_states.py
├── tests/
├── pyproject.toml
└── README.md
```

Cada área tem uma responsabilidade principal:

- `bot/`: comandos, handlers e respostas do Telegram.
- `core/`: configurações gerais do aplicativo.
- `market/`: consulta de preços e candles, cálculo dos indicadores, classificação e interpretação.
- `alerts/`: processamento de alertas e monitoramento de sinais/mudanças.
- `database/`: persistência SQLite, cache e estados de classificação.
- `tests/`: testes automatizados dos componentes.

A estrutura acima é uma visão dos módulos principais; arquivos auxiliares podem ser adicionados conforme a evolução do projeto.

## Armazenamento de dados

O projeto utiliza SQLite para manter os dados localmente. O banco pode conter a lista de ativos monitorados, alertas de preço, estados de classificação e dados auxiliares de análise.

**Não apague nem substitua o banco de dados para atualizar o código**, a menos que tenha certeza de que deseja descartar os registros. Faça cópias de segurança antes de mudanças estruturais no banco.

## Limitações e próximos passos

- A classificação técnica é baseada em regras e indicadores; não é uma previsão garantida do preço.
- Os critérios atuais ainda precisam ser avaliados por backtesting com dados históricos, evitando o uso de informações que não estariam disponíveis no momento de cada sinal.
- O projeto consulta dados públicos da Binance Spot; disponibilidade, atraso, limites e condições da API podem afetar as consultas.
- O bot monitora e notifica; não envia ordens de compra ou venda e não administra carteiras ou fundos.
- O funcionamento contínuo depende de o processo do bot permanecer em execução e de haver conectividade com Telegram e Binance.

### Próximas etapas planejadas

- Implementar backtesting histórico começando pelo Bitcoin.
- Avaliar os resultados por horizonte temporal e por classificação de mercado.
- Medir a frequência de resultados positivos e negativos, retornos médios e medianos e diferenças entre sinais imediatos e sinais confirmados.
- Ajustar os critérios somente depois de analisar os resultados históricos.

## Segurança

- Nunca publique o token do Telegram, senhas ou credenciais.
- Não inclua `.env`, arquivos SQLite locais, logs privados ou dados pessoais em commits.
- Use somente os dados públicos necessários da Binance; não configure permissões de saque ou negociação em chaves de API para este projeto.
- Faça backup do banco SQLite antes de atualizações ou testes que possam alterar seus dados.

## Contribuição

Sugestões, relatos de bugs e melhorias são bem-vindos. Antes de enviar uma alteração:

1. Descreva o problema ou a melhoria proposta.
2. Mantenha as responsabilidades dos módulos separadas.
3. Adicione ou atualize testes para o comportamento alterado.
4. Execute `uv run python -m pytest -v`.
5. Documente mudanças em comandos, configurações ou comportamento do bot.

## Licença

Nenhuma licença foi especificada neste README. Antes de permitir reutilização, distribuição ou contribuição sob termos definidos, adicione ao repositório um arquivo `LICENSE` com a licença escolhida.

---

Desenvolvido em Python para estudo, monitoramento e análise técnica de criptomoedas.
