# PyCriptoCoinBot

Bot de monitoramento e análise técnica de criptomoedas pelo Telegram, desenvolvido em Python. Oferece menu interativo, comandos organizados por finalidade, consulta ao catálogo dinâmico de pares Spot ativos da Binance, acompanhamento de ativos, relatórios multitemporais e alertas personalizados de preço e mudanças confirmadas na classificação do mercado.

> **Aviso:** o PyCriptoCoinBot é uma ferramenta informativa e educacional. Indicadores e classificações não garantem resultados futuros e não constituem recomendação de compra ou venda. O backtesting histórico oferece uma avaliação retrospectiva da classificação, mas não comprova desempenho futuro.

## Funcionalidades

- Menu principal interativo com botões e solicitação direta de dados para as ações mais comuns.
- Gerenciamento de moedas acompanhadas e alertas de preço por botões inline.
- Comandos do Telegram organizados por finalidade e apresentados com descrições.
- Análise pontual de qualquer par Spot sem adicioná-lo à lista de acompanhamento.
- Consulta de preço e estatísticas de 24 horas.
- Catálogo dinâmico com pares Spot ativos da Binance, atualizado em cache por uma hora.
- Pesquisa por ticker, nome conhecido ou símbolo completo do par.
- Cadastro de pares de negociação para monitoramento.
- Relatórios técnicos com seis timeframes.
- Interpretação geral de indicadores por ativo.
- Classificação de mercado em sete estados.
- Notificações quando uma mudança de classificação é confirmada em candles de 1 hora distintos.
- Alertas personalizados de preço acima ou abaixo de uma meta.
- Persistência local em SQLite e cache das análises por timeframe, com limpeza diária de entradas antigas.\n- Backtesting histórico das classificações com dados públicos da Binance Spot, métricas por horizonte e exportação CSV/JSON.

## Comandos do Telegram

O comando `/start` abre o menu principal. Os botões de adicionar, analisar, cotar e pesquisar solicitam diretamente o nome ou ticker; digite `cancelar` ou use `/cancelar` para interromper. O usuário também pode digitar `/menu` a qualquer momento para retornar à navegação.

| Comando | Descrição |
|---|---|
| `/start` | Inicia o bot e abre o menu principal. |
| `/menu` | Abre novamente o menu interativo. |
| `/cancelar` | Interrompe uma ação iniciada pelo menu. |
| `/ajuda` | Apresenta os comandos organizados por finalidade. |
| `/adicionar bitcoin` | Adiciona o Bitcoin à lista e apresenta a análise inicial. |
| `/ativos` | Lista as criptomoedas acompanhadas e permite removê-las por botão. |
| `/remover bitcoin` | Remove uma criptomoeda da lista. |
| `/analisar ethereum` | Gera uma análise pontual sem adicionar o ativo à lista. |
| `/mercado` | Resume a classificação das criptomoedas acompanhadas. |
| `/cotacao BTCUSDT` | Consulta preço e estatísticas do par BTC/USDT. |
| `/buscar link` | Pesquisa pares Spot disponíveis para LINK. |
| `/alerta BTCUSDT abaixo 50000` | Cria um alerta abaixo de 50.000 USDT. |
| `/alerta ETHBTC acima 0.05` | Cria um alerta acima de 0,05 BTC. |
| `/alertas` | Lista os alertas e permite criar, remover ou reativar pelos botões. |
| `/configuracoes` | Explica as notificações e preferências disponíveis. |

O gerenciamento dos alertas é feito pelos botões apresentados em `/alertas`.

O catálogo é obtido dinamicamente de `GET /api/v3/exchangeInfo`. São aceitos somente pares com status `TRADING` e `isSpotTradingAllowed=true`. Use `/buscar TICKER` para encontrar os pares disponíveis. Ao informar somente o ticker, o bot escolhe o par preferencial (USDT, USDC e outras cotações por ordem de prioridade); informe o símbolo completo, como `ETHBTC`, para selecionar outro par. Preço, volume e metas de alertas são apresentados na moeda de cotação do par.

A análise pontual por `/analisar` não adiciona o ativo à lista. Já `/adicionar` inicia o acompanhamento e apresenta a análise técnica inicial. O agendamento de relatórios diários será incorporado em uma etapa posterior.

## Análise técnica

O relatório consulta seis períodos:

| Timeframe | Papel |
|---|---|
| 1d | Principal — 40% da pontuação |
| 4h | Principal — 35% |
| 1h | Principal — 20% |
| 15m | Complementar — 5% |
| 5m | Contexto auxiliar; não altera a pontuação principal |
| 1m | Contexto auxiliar; não altera a pontuação principal |

A pontuação principal combina estrutura das EMAs (40%), momentum do MACD (30%), RSI (20%) e variação (10%). O volume é uma confirmação adicional, não um componente independente da pontuação.

As sete classificações possíveis são:

1. Forte tendência de alta
2. Tendência de alta
3. Recuperação inicial
4. Mercado lateralizado
5. Correção
6. Tendência de baixa
7. Forte tendência de baixa

A primeira avaliação de um ativo estabelece a referência inicial. Mudanças posteriores precisam ser observadas em dois candles de 1 hora distintos antes de gerar notificação. Dados insuficientes são tratados como indisponibilidade, não como uma classificação de mercado.

## Backtesting histórico da classificação

O comando `pycriptocoin-backtest` avalia como as classificações do motor se comportaram diante dos retornos observados depois de cada sinal. A primeira implementação é um diagnóstico preditivo: não cria ordens, não simula carteira e não calcula lucro ou prejuízo de uma estratégia.

Execute no PowerShell, na raiz do projeto:

```powershell
uv run pycriptocoin-backtest --symbol BTCUSDT --start 2025-01-01 --end 2025-12-31
```

As datas inicial e final são inclusivas e interpretadas em UTC. O comando consulta os candles históricos de `1d`, `4h`, `1h` e `15m`; usa cada fechamento de 1 hora como instante de avaliação; e calcula os indicadores somente com candles cujo fechamento já ocorreu naquele instante. O histórico anterior ao período solicitado é baixado como aquecimento dos indicadores, respeitando `TECHNICAL_CANDLE_LIMIT`.

Para cada classificação válida, o relatório mede a variação entre o fechamento de 1 hora do sinal e os fechamentos exatamente 1, 4 e 24 horas depois. Os resultados incluem média, mediana, proporção de retornos positivos e negativos e taxa de acerto direcional.

A taxa de acerto direcional considera somente as classes claramente direcionais: forte tendência de alta, tendência de alta, tendência de baixa e forte tendência de baixa. Recuperação inicial, correção e mercado lateralizado aparecem nas estatísticas por classificação, mas ficam fora dessa taxa para não atribuir a elas uma direção simplificada.

Por padrão, são gerados dois arquivos em `backtests/results/`:

- CSV com cada avaliação, classificação, pontuação e retornos futuros.
- JSON com o resumo, as métricas e a metodologia utilizada.

A pasta de resultados é ignorada pelo Git. O backtesting usa os endpoints públicos de dados de mercado da Binance e não exige token do Telegram nem chave de API da Binance. Ele não considera taxas, spread, slippage, latência ou preço de execução. As avaliações ocorrem a cada hora e seus horizontes se sobrepõem; portanto, as observações não são estatisticamente independentes. Use os resultados como diagnóstico da classificação, não como estimativa de rentabilidade.

## Tecnologias

- Python 3.15 ou superior
- python-telegram-bot
- Binance Spot public market data
- HTTPX
- SQLite
- python-dotenv
- uv
- pytest

O bot utiliza endpoints públicos da Binance e não precisa de uma chave de API da Binance para consultar catálogo, preços e candles. O catálogo Spot é atualizado sob demanda e mantido em cache em memória por uma hora para reduzir chamadas à API. O token do Telegram é obrigatório para executar o bot e deve permanecer secreto. O comando de backtesting não precisa desse token.

## Instalação no Windows (PowerShell)

### 1. Clonar o repositório

```powershell
git clone https://github.com/rafael-torraca/pycriptocoin-bot.git
cd pycriptocoin-bot
```

### 2. Instalar dependências

```powershell
uv sync
```

### 3. Configurar o ambiente

Copie o arquivo de exemplo:

```powershell
Copy-Item .env.example .env
```

Edite `.env` e informe o token recebido do [@BotFather](https://t.me/BotFather). Não compartilhe esse arquivo e não o envie ao GitHub.

### 4. Executar o bot

```powershell
uv run python -m pycriptocoin_bot
```

Também é possível utilizar o comando instalado pelo projeto:

```powershell
uv run pycriptocoin-bot
```

## Configurações

As variáveis atualmente utilizadas são:

| Variável | Padrão | Finalidade |
|---|---:|---|
| `TELEGRAM_BOT_TOKEN` | — | Token do bot. Obrigatório para executar o bot; não é necessário para o backtesting. |
| `BINANCE_BASE_URL` | `https://data-api.binance.vision` | Base da API pública da Binance. |
| `MONITOR_INTERVAL_SECONDS` | `60` | Intervalo do monitor automático. |
| `DATABASE_PATH` | `data/crypto_alert.db` | Caminho do banco SQLite. |
| `DATABASE_BACKUP_DIR` | `backups` | Diretório dos backups SQLite com data e hora no nome. |
| `DATABASE_BACKUP_RETENTION_DAYS` | `14` | Quantidade de dias para manter backups automáticos. |
| `LOG_LEVEL` | `INFO` | Nível dos registros: DEBUG, INFO, WARNING, ERROR ou CRITICAL. |
| `LOG_FILE_PATH` | `logs/pycriptocoin-bot.log` | Caminho do arquivo de log com rotação automática. |
| `SMART_RSI_PERIOD` | `14` | Período usado no cálculo do RSI. |
| `TECHNICAL_EMA_SHORT_PERIOD` | `9` | Período da EMA curta. |
| `TECHNICAL_EMA_MEDIUM_PERIOD` | `21` | Período da EMA intermediária. |
| `TECHNICAL_EMA_LONG_PERIOD` | `200` | Período da EMA longa. |
| `TECHNICAL_MACD_FAST_PERIOD` | `12` | Período rápido do MACD. |
| `TECHNICAL_MACD_SLOW_PERIOD` | `26` | Período lento do MACD. |
| `TECHNICAL_MACD_SIGNAL_PERIOD` | `9` | Período da linha de sinal do MACD. |
| `TECHNICAL_CANDLE_LIMIT` | `500` | Limite de candles solicitados por timeframe. |

As variáveis definidas no ambiente do sistema têm prioridade sobre as variáveis do arquivo `.env`.

## Testes

Execute a suíte completa:

```powershell
uv run python -m pytest -v
```

Os testes utilizam bancos SQLite temporários e mocks para não depender de chamadas reais à Binance ou do token do Telegram. O GitHub Actions executa a suíte automaticamente em Python 3.15 para pushes nas branches principais e de preparação para produção e em pull requests.

## Estrutura do projeto

A aplicação segue uma arquitetura de monólito modular orientada a funcionalidades. `features/` concentra regras de negócio; `interfaces/telegram/` contém apenas adaptadores e apresentação do Telegram; `infrastructure/` integra serviços externos e persistência; `core/` reúne configurações transversais. Os indicadores matemáticos e as pontuações ficam em arquivos separados para facilitar auditoria e extensão.


```text
pycriptocoin-bot/
├── src/
│   └── pycriptocoin_bot/
│       ├── __main__.py
│       ├── core/
│       │   ├── config.py
│       │   └── logging_config.py
│       ├── features/
│       │   ├── backtesting/
│       │   │   ├── models.py
│       │   │   └── service.py
│       │   ├── alerts/
│       │   │   ├── classification_monitor.py
│       │   │   └── price_alerts.py
│       │   ├── analysis/
│       │   │   ├── indicators/
│       │   │   │   ├── rsi.py
│       │   │   │   ├── ema.py
│       │   │   │   ├── macd.py
│       │   │   │   ├── volume.py
│       │   │   │   ├── price_change.py
│       │   │   │   └── service.py
│       │   │   ├── scoring/
│       │   │   │   ├── structure.py
│       │   │   │   ├── momentum.py
│       │   │   │   ├── rsi.py
│       │   │   │   ├── price_change.py
│       │   │   │   ├── config.py
│       │   │   │   ├── common.py
│       │   │   │   └── service.py
│       │   │   ├── models.py
│       │   │   ├── multi_timeframe.py
│       │   │   ├── classification.py
│       │   │   ├── interpretation.py
│       │   │   └── service.py
│       │   ├── cryptocurrencies/
│       │   │   └── service.py
│       │   ├── quotes/
│       │   │   └── service.py
│       │   └── market_monitor/
│       │       └── service.py
│       ├── interfaces/
│       │   ├── cli/
│       │   │   └── backtesting.py
│       │   └── telegram/
│       │       ├── handlers/
│       │       │   ├── general.py
│       │       │   ├── cryptocurrencies.py
│       │       │   ├── quotes.py
│       │       │   ├── alerts.py
│       │       │   ├── analysis.py
│       │       │   ├── market.py
│       │       │   └── errors.py
│       │       ├── menu.py
│       │       ├── market_access.py
│       │       ├── presentation.py
│       │       └── reports.py
│       └── infrastructure/
│           ├── binance/
│           │   ├── catalog.py
│           │   ├── http.py
│           │   ├── prices.py
│           │   └── candles.py
│           └── persistence/
│               ├── connection.py
│               ├── models.py
│               ├── analysis_cache.py
│               ├── classification_states.py
│               ├── backup.py
│               └── backup_cli.py
├── deploy/
│   └── systemd/
├── tests/
├── .env.example
├── pyproject.toml
└── uv.lock
```

## Banco de dados e atualização

O SQLite armazena ativos monitorados, alertas de preço, cache e estados de classificação. O monitor remove diariamente entradas de cache com mais de 24 horas; esse prazo é superior ao maior TTL usado nas análises. O projeto não deve apagar nem substituir o banco para atualizar o código. Faça backup antes de alterações estruturais. O módulo `pycriptocoin_bot.infrastructure.persistence.backup` disponibiliza a função `backup_database(database_path, backup_path)`, que usa a API de backup do SQLite e verifica a integridade do arquivo gerado.

O comando `uv run python -m pycriptocoin_bot.infrastructure.persistence.backup_cli` cria um backup com nome único, valida a integridade e remove apenas os backups antigos que seguem o padrão `crypto_alert_*.db`. A retenção padrão é de 14 dias e pode ser ajustada por `DATABASE_BACKUP_RETENTION_DAYS`. Configure `DATABASE_BACKUP_DIR` para um diretório persistente fora da área temporária da aplicação. O agendamento diário é feito pelo `systemd` quando usado o modelo de implantação incluído em `deploy/systemd/`.

A limpeza do código não executa `DROP TABLE`: tabelas antigas que já existam em bancos criados por versões anteriores permanecem no arquivo, embora deixem de ser utilizadas pelo aplicativo.

## Execução contínua em uma VM Linux com systemd

O repositório inclui unidades `systemd` de referência para manter o bot em execução e criar backups diários. Elas usam um usuário de sistema sem privilégios administrativos e diretórios persistentes separados para banco, logs e backups.

O exemplo pressupõe que o projeto esteja instalado em `/opt/pycriptocoin-bot` e que o usuário de serviço se chame `pycriptocoin`.

1. Crie o usuário e os diretórios persistentes:

```bash
sudo useradd --system --home-dir /var/lib/pycriptocoin-bot --shell /usr/sbin/nologin pycriptocoin
sudo install -d -o pycriptocoin -g pycriptocoin /opt/pycriptocoin-bot
sudo install -d -o pycriptocoin -g pycriptocoin /var/lib/pycriptocoin-bot
sudo install -d -o pycriptocoin -g pycriptocoin /var/log/pycriptocoin-bot
sudo install -d -o pycriptocoin -g pycriptocoin /var/backups/pycriptocoin-bot
```

2. Disponibilize o código em `/opt/pycriptocoin-bot`, instale o `uv` e, dentro dessa pasta, instale as dependências de produção:

```bash
sudo -u pycriptocoin uv sync --locked --no-dev
```

O projeto requer Python 3.15 ou superior. O `uv` pode instalar a versão indicada pelo arquivo `.python-version` durante a sincronização.

3. Crie o arquivo `/opt/pycriptocoin-bot/.env` com o token do Telegram e as configurações necessárias. Restrinja a leitura ao usuário de serviço:

```bash
sudo chown pycriptocoin:pycriptocoin /opt/pycriptocoin-bot/.env
sudo chmod 600 /opt/pycriptocoin-bot/.env
```

4. Instale as unidades do repositório:

```bash
sudo install -m 0644 deploy/systemd/pycriptocoin-bot.service /etc/systemd/system/
sudo install -m 0644 deploy/systemd/pycriptocoin-backup.service /etc/systemd/system/
sudo install -m 0644 deploy/systemd/pycriptocoin-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
```

5. Ative o bot e o agendamento diário de backup:

```bash
sudo systemctl enable --now pycriptocoin-bot.service
sudo systemctl enable --now pycriptocoin-backup.timer
```

Verifique o serviço e os logs:

```bash
sudo systemctl status pycriptocoin-bot.service
sudo journalctl -u pycriptocoin-bot.service -f
sudo systemctl list-timers pycriptocoin-backup.timer
```

O timer executa o backup diariamente às 03:00 no fuso horário configurado no servidor, com um atraso aleatório de até 15 minutos. A opção `Persistent=true` permite executar uma ocorrência perdida quando o servidor voltar a ficar disponível. É possível testar o backup manualmente com:

```bash
sudo systemctl start pycriptocoin-backup.service
sudo journalctl -u pycriptocoin-backup.service -n 50
```

As unidades usam `/var/lib/pycriptocoin-bot`, `/var/log/pycriptocoin-bot` e `/var/backups/pycriptocoin-bot` como locais persistentes. Ajuste os caminhos das unidades se escolher outros diretórios. Os backups desse exemplo ficam no mesmo servidor que o banco: eles ajudam contra corrupção e exclusões acidentais, mas não protegem contra perda da VM ou do disco. Para recuperação de desastre, será necessário copiar os backups para outro local, como armazenamento de objetos. Não armazene o banco ou os backups apenas no diretório temporário do sistema ou dentro de um container efêmero.

O arquivo do banco local e seus arquivos auxiliares são ignorados pelo Git. Não versione bancos que contenham dados de usuários.

## Limitações e próximos passos

- A classificação é baseada em regras e indicadores, não é uma previsão garantida.
- O backtesting disponível mede a qualidade histórica das classificações, mas ainda não simula operações nem seus custos.\n- Os resultados históricos não garantem que as classificações mantenham o mesmo comportamento no futuro.
- Disponibilidade, atraso e limites da API pública da Binance podem afetar consultas.
- O bot monitora e notifica; não envia ordens nem administra carteiras.
- O processo precisa permanecer em execução e conectado ao Telegram e à Binance.

O próximo passo de pesquisa e desenvolvimento é implementar backtesting começando pelo Bitcoin, antes de modificar os pesos ou os limites da classificação.

## Segurança

- Nunca publique o token do Telegram, senhas ou credenciais.
- Não envie `.env`, bancos SQLite locais ou logs privados ao GitHub.
- Para consultas públicas à Binance, não configure chaves com permissão de negociação ou saque.
- Faça backup do banco SQLite antes de atualizações.

## Licença

O repositório ainda não especifica uma licença. Adicione um arquivo `LICENSE` quando decidir os termos de uso, distribuição e contribuição.
