<p align="center">
  <img src="assets/acre-logo.png" alt="ACRE Logo" width="360" />
</p>

<p align="center">
  <strong>Colônia ACRE · R121 — Processamento Acelerado, Formação Neural, CERBEROS &amp; Campus Vivo</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Versão-R121-0EA5E9?style=for-the-badge" alt="R121" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/PyTorch-37.88M%20Params-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" alt="PyTorch" />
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

> Visualização interativa em tempo real (Three.js / WebGL) da colônia de **100 agentes autônomos**, exibindo operações por mercado, Trilha Científica, telemetria de GPU/CPU, vínculos do Oráculo/PoK e revisões das redes neurais.

---

## O que há na R121

O **ACRE (R121)** reúne **processamento acelerado (CUDA/CPU)**, **formação financeira neural**, **disciplina individual por custos**, **análise de fluxo com 60 indicadores**, **laboratório histórico em paralelo**, **auditoria CERBEROS** e **aprendizado por resultado líquido** em simulação PAPER 100% auditável.

- **Processamento acelerado & ensemble de 37,88M parâmetros:** `HERMES`, `MEDUZA`, `METIS`, `DAEDALUS` e `CHAOS` (36,5M parâmetros) executam com detecção automática de CUDA (`--dispositivo auto`, fallback seguro para CPU), enquanto o assessor **CERBEROS** (`G1`, `G2` e `G3`, 1,38M parâmetros) e a auditoria permanecem determinísticos em CPU.
- **Formação neural & disciplina individual:** o comando `formar` treina cópias validadas sobre gravações públicas incluídas, preservando os pesos originais. Cada formiga realiza 256 exercícios aritméticos de custos/tarifas (com prova separada de 96 cenários), registra estimativas de cobertura de custos antes de operar e revisa cada operação encerrada.
- **60 indicadores e 8 especializações:** 31 instrumentos técnicos e 29 campos de contexto, derivativos, rede Bitcoin e fluxo de livro, distribuídos entre 8 especializações (Técnica, Execução, Microestrutura, Grandes Fluxos, Derivativos, Fundamentos, Blockchain e Risco).
- **Laboratório histórico paralelo & múltiplos horizontes:** séries fechadas de BTC Spot alimentam testes paralelos fora da carteira (1 min, 2 h, 72 h e 30 dias), além de cadernos independentes (*day*, *swing* e *position*) para as vagas Spot.
- **População fixa & redundância CHRONOS:** todas as 100 formigas permanecem até o fechamento da campanha, sem substituição por inatividade; o transporte COIN-M opera com dois WebSockets públicos simultâneos e verificação estrita de sequência.
- **Integridade criptográfica total:** todo o pacote `ACRE_R121/` é verificado por `SHA256SUMS` na inicialização, com recibos e liquidações auditáveis no Oráculo.

---

## Módulos Principais (`ACRE_R121/`)

| Pasta / Módulo | Função |
| :--- | :--- |
| **`src/`** | Motor principal (`principal.py`, `colonia.py`, `economia.py`, `creditos.py`, `agora.py`, `campanha.py`), formação neural, disciplina individual, horizontes (`horizontes116.py`), CERBEROS, CHRONOS (`r111_chronos.py`), execução PAPER/DEX, painel **Campus Vivo** (`campus.html`, `painel.py`) e suíte de testes (`teste*.py`). |
| **`redes/`** | Ensemble neural completo: `METIS`, `MEDUZA`, `DAEDALUS`, `HERMES`, `CHAOS_G3.pt` e redes de instrumentos CERBEROS, com manifestos de integridade. |
| **`genius/`** | Acervo de literatura científica (84 referências indexadas com LSA em `lsa.npz` e catálogo em `CATALOGO.md`). |
| **`dados/` & `experimento/`** | Fitas gravadas de mercado público e conjuntos de propostas/resultados para formação e replays determinísticos. |
| **`controle_r113/` & `pesos/`** | Pesos de referência/controle (`*.npz`) preservados para comparações e ablações. |
| **`provas/`** | Provas e validações de integridade, Campus e CHRONOS. |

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

### 2. Verificar hardware, integridade (SHA-256) e testes

```bash
cd ACRE_R121
bash executar_r121.sh hardware
bash executar_r121.sh check --cerberos auto
```

### 3. Executar formação neural local e replays comparativos (offline)

```bash
bash executar_r121.sh formar
bash executar_r121.sh comparar --cerberos auto --sem-quadro
```

### 4. Iniciar campanha PAPER com painel Campus Vivo

```bash
bash executar_r121.sh teste --cerberos auto --porta 8062
# Painel local: http://127.0.0.1:8062/
```

> Consulte [`ACRE_R121/LEIA_ME.md`](ACRE_R121/LEIA_ME.md) para detalhes completos de validação, CERBEROS, ablações (`ablacoes`), CHRONOS, catálogo dos 60 indicadores e recuperação de sessões (`recuperar`).

---

## Estrutura do Repositório

```text
ACRE/
├── ACRE_R121/              # Pacote íntegro da edição R121 (validado por SHA256SUMS)
│   ├── controle_r113/      # Referências de controle para comparações
│   ├── dados/              # Fitas gravadas de mercado público
│   ├── experimento/        # Conjuntos experimentais de referência
│   ├── genius/             # Acervo de literatura (84 fontes + índice LSA)
│   ├── pesos/              # Pesos compactos de controle (.npz)
│   ├── provas/             # Validações do Campus e CHRONOS
│   ├── redes/              # Ensemble neural (37,88M parâmetros com CERBEROS)
│   ├── src/                # Código-fonte, Campus Vivo (campus.html) e testes
│   ├── comparar_cerberos.sh# Script de comparação CERBEROS
│   ├── executar_r121.sh    # Lançador oficial da R121
│   ├── LEIA_ME.md          # Manual técnico completo da R121
│   └── SHA256SUMS          # Manifesto criptográfico de integridade
├── assets/                 # Logo oficial ACRE e GIF do Campus Vivo
├── .gitignore
├── requirements.txt
└── README.md
```
