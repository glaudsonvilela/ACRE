# ACRE ST040 R4 — HEPHAESTUS

Revisão independente do ST040 R3.1 (Economia & SYNERGY), preservando o patch de navegação Cinematic, arquivos históricos, laboratório financeiro, Oracle, Mnemosyne, Gateway, Prometheus, Câmara de Revisão, aprendizagem e colaboração. O motor não depende de ecologia ou posição visual. Simulação financeira sem execução de ordens reais.

## Instalação e campanha

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition
source .venv/bin/activate
mkdir -p ACRE-ST-040/R4
unzip -n "$(xdg-user-dir DOWNLOAD)/ACRE_ST040_R4_HEPHAESTUS.zip" -d ACRE-ST-040/R4
cd ACRE-ST-040/R4
bash preparar_st040.sh --neat
bash executar_evolucao_st040.sh --forecast-live
```

Painel http://127.0.0.1:8049. A campanha principal usa 100/200 cientistas, máximo de 2400 ciclos, NEAT e até 500 chamadas de IA. O script usa orçamento de 60 minutos por condição/réplica: interrompe a fase de pesquisa aproximadamente aos 48 min, reservando 20% para avaliação e fechamento. Auditoria, processamento de trabalhos pendentes e compactação podem ultrapassar o teto; não é um prazo estrito. `--keep-open` mantém o servidor do painel aberto após a campanha. A chave NVIDIA continua sendo obtida pelo mecanismo anterior; não incluída no pacote. A opção `--forecast-live` é opcional e usa apenas dados públicos spot BTCUSDT da Binance; sem ordens, sem credenciais de corretora. Se o serviço falhar, previsão indisponível. Retire a opção para executar offline quanto ao feed; `--api-calls 0` também desliga Nemotron.

## Instrumentos e criatividade

- DSL de métodos tipada e limitada a 1–4 instruções. Sete operações de transformação de políticas financeiras e nove primitivas de construção de atributos/ajuste matemático. Ações escolhidas por agentes, com NEAT quando disponível, aprendizagem, memória, custo e registro Oracle. Métodos podem ser inventados por composição/mutação, reutilizados e transmitidos com autoria e proveniência; não executam Python arbitrário.
- Bancada matemática sintética com interação, limiar e curvatura no desenvolvimento; os testes de transferência reservados incluem novas instâncias e famílias de oscilação e mistura. Referências linear e ridge quadrática. Sucesso no desenvolvimento exige reduzir MSE em mais de 5% contra linear em duas amostras; a avaliação final exige superar referência forte. Não é descoberta matemática geral nem invenção irrestrita de algoritmos.
- ACI-C experimental = 100 × V × N × U × R, separado por domínio. Validade (V), distância comportamental aproximada (N), utilidade normalizada relativa à referência forte (U), robustez entre famílias (R). Sem avaliação: null. Avaliado sem preencher critérios: 0. Distâncias por sondas e amostragem do arquivo não provam equivalência universal. Arquivo de nichos/qualidade inspirado em QD, não MAP-Elites integral. Finalistas e amostragem aleatória de até três autores por geração (máximo 16 gerações) são reportados separadamente; não representam censo da população. Financeiro conserva reservas anteriores já usadas e acrescenta oito trajetórias sintéticas de avaliação com seed própria. Nenhum acesso da colônia a resultados finais durante aprendizado. Não é validação financeira real.
- Common Garden inicial: até 12 pares parentais/descendentes, escolhas de instrumentos sob mesmas tarefas matemáticas inéditas, com genomas e sem memória ou Q aprendido. Mede escolha hereditária limitada, não toda a cognição. Teste cultural de métodos em pares transgeracionais quando houver. Resultado não retorna à aprendizagem da mesma campanha.
- Recompensa marginal por categoria e indivíduo, multiplicador 1/sqrt(1+n/4) nas contribuições repetidas; seleção leva em conta oportunidade e diversidade. Não há quota de jalecos. Corrige incentivo, mas precisa ser reavaliado em escala longa.
- Cinematic usa a planta e navegação mais recentes. Oficina no setor de criação, novas bancadas de modelagem e observatório, linhas de colaboração visíveis por padrão. HTTP lê o HTML atualizado em cada requisição, sem depender de reiniciar motor.

## Controles

`--conditions` aceita full, solo, no_culture, no_learning, no_merit, no_prometheus, fixed, random, no_genetics, programmatic, no_synergy. Solo e no_culture ainda são equivalentes; não tratar como ablações independentes. Programmatic é referência de busca heurística sem API/NEAT/TD; no_genetics reinicializa herança genética; no_synergy desliga contratação preservando cultura. `--work-budget` e `--simulation-budget` limitam total de turnos e trajetórias de pesquisa; `--api-calls` e `--token-budget` limitam consultas. Tetos iguais não garantem custos realizados iguais. Experimentos matemáticos têm seus próprios contadores e não equivalem a backtests ou FLOPs iguais. Recomenda-se várias sementes pareadas, reservas novas, braços independentes de até uma hora. A campanha principal full não é teste causal de todas as nove perguntas.

## Previsões prospectivas

Registro de snapshot e previsão probabilística de fechamento diário futuro, carimbo de tempo local/provedor e encadeamento hash. Só se pontua depois de fechar o evento. Para liquidar quando a data alvo já passou:

```bash
python athena_forecast.py --settle CAMINHO_DA_CONDICAO/forecast_contracts.json
```

A saída compara Brier com a referência e agrupa datas-alvo. Muitas previsões do mesmo evento não são replicações independentes. Hash local não é carimbo de tempo independente. Fixture verificada; endpoint real não exercitado aqui.

## Validação local

67 testes: 66 aprovados, 1 pulado (NEAT indisponível neste ambiente). Sintaxe Python, JavaScript e shell verificadas. Piloto histórico+sintético sem NEAT nem API: 24 fundadoras, 80 ciclos, 29 vivas, 2114 deliberações, 242 propostas, 26 novidades úteis locais, 2 qualificadas, 7286 simulações de desenvolvimento (inclui 140 referências), 756 reservadas. 123 procedimentos distintos, 149 ensaios (86 financeiros, 63 matemáticos), 18 procedimentos com uso útil, 15 aquisições, 1 reuso útil. ACI-C médio finalistas financeiro=0 e matemática=0. Nenhuma demonstração de generalização criativa positiva. Common Garden (12 pares): delta médio -0,001395; 4 melhores, 5 empates, 3 piores. Cultura: 3 pares, delta médio de ganho forte +0,023022, evidência limitada. Seis braços sintéticos curtos com 160 turnos cada e 1600 trajetórias de teto, reserva fechada; trajetórias efetivas distintas (full 459, solo 653, no_culture 653, no_genetics 455, no_prometheus 459, programmatic 701). Não inferir superioridade causal. Auditorias internas passaram; não reexecutamos todas as simulações. Piloto antecede adição do controle no_synergy e correção cosmética de zero; estes foram testados separadamente.

Interface: 29 cientistas, 8 vínculos, 2D e WASM ativos, sem erros JS no teste em memória. WebGL indisponível (fallback 2D). Não afirmar 3D validado nem desempenho em GPU do usuário. Nenhum NEAT real, Nemotron real ou previsão real liquidada nesta validação. `validacao/r4/` contém evidências. Fontes alteradas do R3.1 e manifesto anterior preservados em migration/r31_source/. Manifesto aninhado ST039 restaurado do ZIP original e verificado.
