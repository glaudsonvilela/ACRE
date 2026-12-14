<p align="center">
  <img src="assets/acre-logo.png" alt="ACRE Logo" width="360" />
</p>

<p align="center">
  <strong>Colônia ACRE · R113 — Missão Mercado em Simulação PAPER, Economia &amp; Nemotron</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Versão-R113-0EA5E9?style=for-the-badge" alt="R113" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/PyTorch-36.5M%20Params-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" alt="PyTorch" />
  <img src="https://img.shields.io/badge/Three.js-Campus%20Vivo-000000?style=for-the-badge&logo=threedotjs&logoColor=white" alt="Three.js" />
  <img src="https://img.shields.io/badge/LLM-Nemotron%20120B-76B900?style=for-the-badge&logo=nvidia&logoColor=white" alt="NVIDIA Nemotron" />
  <img src="https://img.shields.io/badge/Mercados-Spot%20%7C%20USD--M%20%7C%20COIN--M%20%7C%20DEX-F59E0B?style=for-the-badge" alt="Markets" />
  <img src="https://img.shields.io/badge/Modo-PAPER%20Auditável-10B981?style=for-the-badge" alt="PAPER Mode" />
</p>

---

## Mapa em Funcionamento — Campus Vivo

<p align="center">
  <img src="assets/acre-campus-map.gif" alt="ACRE Campus Vivo em funcionamento" width="840" />
</p>

> Visualização interativa em tempo real (Three.js / WebGL) da colônia de **100 agentes autônomos**, exibindo operações por mercado, vínculos do Oráculo/PoK, colaborações e telemetria das redes neurais.

---

## Nova Missão (R113)

O **ACRE (R113)** evoluiu para uma **missão focada em mercados financeiros reais em simulação PAPER**, combinando incentivos econômicos rigorosos, **5 redes neurais pré-treinadas** (36,5M parâmetros em CPU), acervo científico **GENIUS** e consultas controladas ao **NVIDIA Nemotron (`nvidia/nemotron-3.5-super-vl-120b-a12b`)**.

- **Economia orientada a lucro líquido realizado:** pesquisar, revisar e obter contraprovas gera reputação científica, mas **não transfere créditos**. Créditos da tesouraria (em milionésimos inteiros) só são pagos quando uma operação realizada, auditada por duas colegas, eleva a carteira PAPER acima do seu **máximo histórico anterior** (*high-watermark*).
- **Defesa e colaboração auditadas:** abstenções úteis ou perdas menores frente a um controle simultâneo podem reembolsar parte do custo do turno; ajudantes só recebem fatia do prêmio se melhorarem de fato a alternativa da contratante.
- **Três mercados + DEX local:** execução PAPER em **Spot (USDT)**, **USD-M Futures (USDT)**, **COIN-M Futures (BTC)** e validação em fork local **Anvil (DEX)**, sem envio de ordens reais nem uso de capital real.
- **Integridade criptográfica total:** todo o pacote `ACRE_R113/` é verificado por `SHA256SUMS` na inicialização, com liquidações (`settlement`) e recibos auditáveis no Oráculo.

---

## Módulos Principais (`ACRE_R113/`)

| Pasta / Módulo | Função |
| :--- | :--- |
| **`src/`** | Motor principal (`principal.py`, `colonia.py`, `economia.py`, `creditos.py`, `agora.py`, `campanha.py`), relógio e funding (`r111_chronos.py`, `funding.py`), execução PAPER/DEX (`r111_paper.py`, `r111_dex.py`, `r1115_execution.py`), painel **Campus Vivo** (`campus.html`, `painel.py`) e **103 testes** (`teste*.py`). |
| **`redes/`** | Ensemble neural completo (**36,5M parâmetros**): `METIS`, `MEDUZA`, `DAEDALUS`, `HERMES` e `CHAOS_G3.pt`, com manifestos de integridade. |
| **`genius/`** | Acervo de literatura científica (84 referências indexadas com LSA em `lsa.npz` e catálogo em `CATALOGO.md`). |
| **`dados/` & `experimento/`** | Fitas gravadas de mercado público e conjuntos de propostas/resultados para replays determinísticos comparativos. |
| **`pesos/`** | Pesos compactos de controle (`*.npz`). |
| **`evidencias/` & `provas/`** | Relatórios auditados dos replays (12/12 e 13/12), validações do Campus e CHRONOS. |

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

### 2. Verificar integridade (SHA-256) e rodar os 103 testes

```bash
cd ACRE_R113
bash executar_r113.sh check
# Saída esperada: R113_CHECK_OK
```

### 3. Rodar replays comparativos locais (sem API externa)

Compara os braços `g84_controle` (R112 GENIUS), `so_economia`, `so_nemotron` e `conjunto` (R113) sobre as fitas gravadas:

```bash
bash executar_r113.sh comparar --sem-quadro
bash executar_r113.sh comparar --referencia --bracos g84_controle,conjunto --sem-quadro
```

### 4. Iniciar campanha PAPER de 60 minutos (com painel Campus Vivo)

```bash
bash executar_r113.sh teste --porta 8062
# Painel local: http://127.0.0.1:8062/
```

> Consulte [`ACRE_R113/LEIA_ME.md`](ACRE_R113/LEIA_ME.md) para detalhes completos das regras econômicas, recuperação de sessões (`recuperar`), tabela de resultados dos replays e pré-requisitos de campanha ao vivo.

---

## Estrutura do Repositório

```text
ACRE/
├── ACRE_R113/              # Pacote íntegro da missão R113 (validado por SHA256SUMS)
│   ├── dados/              # Fita gravada de mercado público
│   ├── evidencias/         # Resumos auditados e logs dos replays
│   ├── experimento/        # Conjuntos experimentais de referência
│   ├── genius/             # Acervo de literatura (84 fontes + índice LSA)
│   ├── pesos/              # Pesos de controle (.npz)
│   ├── provas/             # Validações do Campus e CHRONOS
│   ├── redes/              # 5 redes neurais (METIS, MEDUZA, DAEDALUS, HERMES, CHAOS G3)
│   ├── src/                # Código-fonte, Campus Vivo (campus.html) e 103 testes
│   ├── executar_r113.sh    # Lançador oficial
│   ├── LEIA_ME.md          # Manual técnico da edição R113
│   └── SHA256SUMS          # Manifesto criptográfico de integridade
├── assets/                 # Logo oficial ACRE e GIF do Campus Vivo
├── .gitignore
├── requirements.txt
└── README.md
```
