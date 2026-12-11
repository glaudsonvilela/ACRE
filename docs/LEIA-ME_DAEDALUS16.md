# ACRE ATHENA R10.1 — DAEDALUS-16M (laboratório de formação)

Adiciona um laboratório de treinamento ao R10-DISCOVERY sem modificar seus arquivos, o Campus Imersivo, o motor ou as redes existentes. Não desbloqueia live. Não requer acesso à API NVIDIA ou GPU. Executa no CPU usando o ambiente PyTorch R6 existente. A arquitetura de cinco camadas e largura 512, oito cabeças e FF 2048 tem exatamente 15.901.696 parâmetros; controle pareado de quatro camadas e largura 288, seis cabeças e FF 1152 tem 4.074.912 parâmetros. Os pesos do antigo 4.054.176 permanecem em validation_r10/daedalus_pilot. A distribuição inclui somente fontes e evidências do ensaio reduzido, não checkpoints. O treinamento completo ocorrerá localmente.

## Instalar

Instale primeiro o ZIP R10.0 na pasta original `/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R10-DISCOVERY`. Feche preview/pilot/treinamento anterior. Dentro do R10:

```
sha256sum --check --quiet R10_SHA256SUMS
unzip -n "$(xdg-user-dir DOWNLOAD)/ACRE_R101_DAEDALUS16_TRAINING.zip"
sha256sum --check DAEDALUS16_SHA256SUMS
bash executar_daedalus16.sh check
```

O instalador não sobrescreve arquivos; se houver colisão incompatível, o manifesto bloqueia a execução. A montagem e 10 GiB livres são exigidos, assim como 5 GiB de RAM disponível para treino/bench. O lançador usa a trava do R10; não execute paralelamente à prévia/campanha. Todo o cache, resultados e checkpoints são confinados ao Sherlock. Nenhuma credencial necessária. `check` testa a arquitetura, os dados, as funções de recompensa e a geração. Não repete os testes completos do motor.

## Treinamento completo (um comando de cada vez)

```
bash executar_daedalus16.sh train --size 16m --examples 32768 --bank 12 --epochs 4 --threads 4 --batch 8
bash executar_daedalus16.sh train --size 4m --examples 32768 --bank 12 --epochs 4 --threads 4 --batch 8
bash executar_daedalus16.sh bench --cases 96 --budget 8 --threads 4
bash executar_daedalus16.sh export
```

Mesmo currículo, sementes, lotes, épocas, avaliador e orçamento de propostas para os controles pareados. O `--examples` conta contextos tentados, não demonstrações positivas. Até 3 demonstrações por contexto. 32.768 contextos de treino + 1.024 de validação, 12 candidatos por contexto, 4 trajetórias por candidato, 4 avaliações da âncora por contexto: 1.757.184 simulações de trajetórias para gerar o currículo (inclui 135.168 avaliações de âncoras). O currículo é construído uma vez e reutilizado pelos dois modelos; a base atual é pequena e janelas históricas podem ser repetidas. Treino CPU intensivo. Nenhum limite de duração imposto. Progresso é impresso por blocos e lotes. `Ctrl+C` interrompe; repetir exatamente o comando retoma blocos/último checkpoint gravados, podendo refazer o bloco/lotes desde o último checkpoint. Os pesos + otimizador AdamW são salvos atomicamente a cada 100 lotes e no fim de cada época. Não altere exemplos/bank/batch no mesmo experimento. Para outro currículo, use `--experiment outro_nome` em train, bench e export. Épocas alvo podem aumentar desde que iguais nos dois controles para a avaliação. Não executar dois treinamentos em paralelo. O `export` inclui relatórios e propostas, não pesos privados, não corpus integral. Resultado padrão `treinamento/daedalus16/daedalus16_full_*.zip`.

## Currículo e recompensa

Cinco modalidades procedurais: combinação de fragmentos, transferência/adaptação de motivos, amostragem divergente, proteção condicional (proxy contrafactual) e composição estrutural de procedimentos (proxy transformacional). Objetivos: drawdown, retorno, funding, preservação do spot e liquidação. A entrada inclui métricas da âncora medidas no desenvolvimento, codificação aproximada da política, outra política doadora e motivo quando disponível. Não é uma linguagem geral: limita-se à DSL HEPHAESTUS existente e no máximo quatro instruções por proposta. Os motivos são blocos candidatos, não conhecimento previamente provado. A analogia/transformação é operacional, não evidência de abstração entre domínios ou invenção de novas primitivas.

Cada candidato é avaliado em dois caminhos de desenvolvimento e dois de transferência interna. Eliminam-se duplicatas funcionais amostradas, políticas sem melhoria local, com perda de BTC/liquidação, ou deterioração de utilidade em transferência maior que .01. As restantes são selecionadas por recompensa ponderada (normalizada de 0 a 1): novidade funcional 30%, utilidade 30%, diversidade em relação às já selecionadas 20%, transferência 15%, eficiência 5%. Novidade e diversidade são distâncias médias de saídas normalizadas em 24 sondas fixas, não prova de equivalência funcional global. Eficiência usa comprimento da proposta como proxy, não custo temporal. Utilidade é o escore existente do R10 e ganho em relação à âncora, não retorno financeiro isolado. Treino supervisionado com NLL ponderada pela recompensa (0,25 + 0,75*recompensa); não é aprendizado por reforço. Temperaturas distintas e geração por amostragem de gramática no benchmark. Não garante diversidade realizada; medimos também a assinatura de exposição da simulação.

## Dados e reserva

Base Binance verificada por hash e leitor rígido: 1.826 dias 2021–2025, spot OHLC, mark OHLC, funding diário. 25% dos contextos de treino históricos (desenvolvimento até 2022, transferência interna 2023, após warm-up); demais sintéticos. Validação NLL usa sementes sintéticas distintas. Benchmark usa novos seeds sintéticos com maior estresse/custo, e 25% casos históricos: 2024 para seleção, 2025 para avaliação da proposta selecionada. Datas históricas reutilizadas em versões anteriores, não reserva independente prospectiva. O histórico pode ter janelas repetidas e não entra no intervalo bootstrap sintético. Dados de 2026 e cotações reais de opções ainda não integrados. Opções são proxies. Nenhuma promessa de resultado financeiro.

## Avaliação e gate

Aleatório, heurístico, 4M pareado, 16M pareado e 4M original (controle diagnóstico, diferente currículo). Cada braço recebe o mesmo número de candidatos com dois caminhos de desenvolvimento por candidato e avalia a mesma âncora. Escolhe apenas candidato viável com melhoria de escore no desenvolvimento, ou conserva a âncora; só então avalia 2 caminhos de reserva. Resultados estratificados, diversidade funcional e comportamental, ganho de utilidade, viabilidade, dominância e latência. Gate exploratório exige 32768 contextos, >=4 épocas pareadas, >=96 casos, >=8 propostas/caso, limite inferior bootstrap pareado de 95% positivo contra cada controle principal no sintético, viabilidade não inferior e diversidade funcional/comportamental não inferior ao 4M pareado. Bootstrap sem ajuste de múltiplos testes; não é confirmação independente. Mesmo aprovado, habilita apenas considerar o piloto privado posterior; nunca live. Não reajustar o modelo com base no benchmark e reutilizá-lo como confirmação. 

## Evidência do ensaio realizado

8 testes unitários aprovados. Treino de diagnóstico real: 128 contextos tentados (32 históricos), 106 demonstrações selecionadas em 63 contextos; 64 contextos sintéticos de validação, 39 demonstrações. 1 época de cada rede. NLL 16M 4,8291→3,4757; 4M pareado 4,9362→3,7387. Benchmark reduzido 12 casos (9 sintéticos, 3 históricos), quatro propostas por caso e braço. 16M: diversidade funcional média 87,50% (4M pareado 85,42%, antigo 60,42%); diversidade comportamental 43,75% (4M pareado 43,75%, antigo 47,92%); ganho médio de utilidade reservada +0,02051 (4M pareado +0,02366). Ambos 2 casos com melhoria reservada, 0 dominâncias. Não aprovado. Não há evidência de superioridade do maior. A retomada de época concluída preservou o hash de cada checkpoint. Não foi executado um teste de interrupção forçada no meio de uma época; o checkpoint intraépoca está implementado. Arquivos em validation_daedalus16 registram resultados, sem pesos. O primeiro ensaio de benchmark individual foi interrompido por limite do executor, depois substituído por geração em lotes e reexecutado com sucesso. A auditoria do R10 original (hashes) foi aprovada, inclusive o HTML idêntico ao Campus Imersivo. Não testado no hardware do usuário.

## Próximos passos (não implementados)

Plasticidade e adaptação privada, herança biparental e acervo cultural do DAEDALUS no motor de 40–50 cientistas; validação de benefício coletivo; ATLAS completo; Prometheus real. A versão maior não foi acoplada às formigas e a campanha R10 continua bloqueada. 50 cópias FP32 de 16M consomem cerca de 2,96 GiB somente para pesos adicionais, sem otimizador, ativações ou redes existentes. Planejar fundação imutável + adaptadores privados ou armazenamento incremental, com benchmark de competência, antes de decidir. Uma soma de parâmetros não equivale a um único modelo grande.
