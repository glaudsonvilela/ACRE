<p align="center">
  <img src="assets/acre-logo.png" alt="ACRE Logo" width="360" />
</p>

<p align="center">
  <strong>Plataforma Multiagente de Pesquisa Científica e Quantitativa Autônoma</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/PyTorch-Neural%20Engines-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" alt="PyTorch" />
  <img src="https://img.shields.io/badge/Three.js-Campus%20Imersivo-000000?style=for-the-badge&logo=threedotjs&logoColor=white" alt="Three.js" />
  <img src="https://img.shields.io/badge/SQLite-Audit%20%26%20Tape-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite" />
  <img src="https://img.shields.io/badge/NEAT-1.1.0-10B981?style=for-the-badge" alt="NEAT" />
  <img src="https://img.shields.io/badge/Market-Binance%20%7C%20Deribit-F59E0B?style=for-the-badge" alt="Market Data" />
  <img src="https://img.shields.io/badge/Status-Em%20Desenvolvimento-6366F1?style=for-the-badge" alt="Status" />
</p>

---

## Mapa em Funcionamento — Campus Imersivo

<p align="center">
  <img src="assets/acre-campus-map.gif" alt="ACRE Campus Imersivo em funcionamento" width="840" />
</p>

> Visualização interativa em tempo real (Three.js / WebGL) da colônia de agentes científicos **ATHENA**, exibindo movimentação, atividade de pesquisa, créditos, deliberações e telemetria do ecossistema.

---

## Resumo do Projeto

O **ACRE** (*ACRE-ST-040 / ATHENA*) é um laboratório experimental de pesquisa científica e financeira multiagente. Em vez de otimizar um único modelo isolado, o sistema simula uma **sociedade de agentes pesquisadores** que formulam hipóteses, compilam instrumentos financeiros em DSL/AST restrita, testam estratégias em dados históricos e sintéticos, criticam descobertas de pares e evoluem ao longo de gerações.

Todo o pipeline é **auditável e determinístico** (hashes SHA-256 encadeados, logs estruturados, separação estrita entre desenvolvimento e reserva de avaliação) e opera **exclusivamente em modo de pesquisa/simulação** — sem envio de ordens reais nem uso de capital real.

---

## Arquitetura e Módulos Principais

| Módulo | Arquivos-chave | Papel no Sistema |
| :--- | :--- | :--- |
| **ATHENA Runtime** | `acre_st040_athena.py`, `athena_core.py`, `athena_lab_r1.py` | Motor principal da colônia: turnos científicos, créditos digitais, mérito, carreira, genealogia e seleção. |
| **AGORA & PROMETHEUS** | `athena_agora_r7.py`, `athena_prometheus.py`, `acre_st039_oracle.py` | Memória coletiva (*MNEMOSYNE*), oráculo de fatos deduplicados, sessões de revisão e consultas isoladas/mockadas. |
| **HEPHAESTUS** | `athena_hephaestus.py`, `r10_instruments.py` | Compilador seguro de instrumentos e regras de estratégia em AST limitada (sem execução arbitrária). |
| **METIS & MEDUZA** | `metis_neural.py`, `r109_metis_g3_runtime.py`, `meduza.py` | Fundações neurais, ensembles G1/G2/G3 e plasticidade/modulação de decisão (compatível com NEAT). |
| **DAEDALUS** | `daedalus16.py`, `daedalus_r10.py` | Transformer causal próprio (~4M parâmetros) gerador de programas na gramática financeira, sem LLM externa. |
| **CERBEROS** | `r109_cerberos.py`, `cerberos_ops.py` | Mistura adaptativa de especialistas + aprendizado residual entre pares com avaliação prequencial em *shadow*. |
| **ATLAS & SOPHIA Market** | `atlas_market.py`, `sophia_market.py`, `atlas_r10.py` | Coleta *read-only* de endpoints públicos (Binance Spot/Futures e Deribit), *point-in-time tape* em SQLite e broker virtual orientado a eventos. |
| **Campus Imersivo** | `acre_st040_athena_cinematic.html`, `preview_r931.py` | Painel visual local em Three.js/WASM alimentado por `/world` e `/state`. |

---

## Como Clonar e Usar

### 1. Clonar e preparar o ambiente

```bash
git clone https://github.com/glaudsonvilela/ACRE.git
cd ACRE
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Visualizar o Mapa (Campus Imersivo)

O repositório já inclui um quadro gravado (`acre/validation_r931/preview/`) para subir o painel imediatamente:

```bash
python3 acre/preview_r931.py
# Abra no navegador: http://127.0.0.1:8056/
```

### 3. Executar testes unitários

```bash
PYTHONPATH=acre python3 -m unittest tests/test_athena_core.py tests/test_agora_r7.py tests/test_sophia_market.py
```

### 4. Usar os módulos de mercado e simulação

```bash
# Inspecionar base diária instalada (acre/data/btcusdt.csv)
python3 acre/atlas_r10.py inventory

# Broker virtual / probe de opções sobre snapshot local
python3 acre/sophia_market.py --help

# Laboratório DAEDALUS (treino/benchmark local)
python3 acre/daedalus_r10.py --help
```

> **Nota sobre dados e pesos pesados:** para manter o repositório leve e rápido para clonar, execuções longas (`runs/`), datasets brutos (`treinamento/`), backups e checkpoints grandes (`*.pt` exceto `acre/weights/hermes.pt`) são ignorados via `.gitignore`. A documentação histórica completa de cada revisão (R1–R10) está preservada em [`docs/`](docs/).

---

## Estrutura do Repositório

```text
ACRE/
├── acre/            # Núcleo executável Python (ATHENA, METIS, DAEDALUS, CERBEROS, ATLAS/SOPHIA)
│   ├── data/        # Base diária BTC/USDT + manifesto SHA-256
│   ├── economia/    # Módulos fiscais e de mercado interno
│   ├── weights/     # Pesos leves (hermes.pt)
│   ├── validation_r931/preview/      # Quadro de referência para o preview local
│   ├── acre_st040_athena_cinematic.html  # Interface 3D do Campus Imersivo
│   └── *.py         # Módulos principais do motor e laboratório
├── assets/          # Logo oficial e GIF do Campus Imersivo
├── docs/            # Documentação técnica histórica (R1 a R10)
├── manifests/       # Checksums (*SHA256SUMS) e manifests JSON de instalação/formação
├── scripts/         # Lançadores shell (*.sh)
├── tests/           # Suíte de testes unitários e scripts de verificação
├── pyproject.toml   # Configuração do projeto e pythonpath
├── requirements.txt # Dependências Python
└── README.md
```
