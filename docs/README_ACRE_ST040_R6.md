# ACRE ST040 R6 — METIS Neural Intelligence

Primeira integração neural treinável do R5 GENIUS. O ATHENA continua uma simulação de pesquisa científica, sem ordens financeiras reais. O METIS não é um LLM: aprende representações quantitativas e decisões instrumentais a partir de entradas estruturadas e evidência verificada. Mantém NEAT, Darwin, HEPHAESTUS, GENIUS, Mnemosyne, Oracle, SYNERGY, Câmara de Revisão, Gateway, ACI-C e Cinematic.

## 1. Instalação exclusivamente no SSD Sherlock

O destino obrigatório é `/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R6`. Não reutiliza o ambiente virtual do Ubuntu. O guardião exige um mountpoint distinto de `/`, confina os caminhos resolvidos ao R6, rejeita desvios para outro volume e verifica espaço. A capacidade/identidade física do disco deve ser confirmada pelo proprietário com `findmnt` e `lsblk`. O pacote não monta, formata ou altera discos. Executar os lançadores oficiais, não mover as fontes para o volume de sistema.

```bash
(
  set -e
  SSD=/mnt/sherlock-ssd
  mountpoint -q "$SSD"
  test "$(stat -c %d "$SSD")" != "$(stat -c %d /)"
  findmnt -n -o SOURCE,FSTYPE,SIZE,AVAIL,TARGET --target "$SSD"
  cd "$SSD/ChainArtex-Cognition/ACRE-ST-040"
  test "$(pwd -P)" = "$SSD/ChainArtex-Cognition/ACRE-ST-040"
  test "$(stat -c %d .)" = "$(stat -c %d "$SSD")"
  mkdir R6
  cd R6
  unzip "$(xdg-user-dir DOWNLOAD)/ACRE_ST040_R6_METIS.zip"
  bash preparar_st040.sh
)
```

Se R6 já existir, não sobrescreva seus pesos; instale somente depois de verificar o conteúdo. Se `venv` estiver ausente, a distribuição Ubuntu precisa do pacote de sistema `python3-venv`; não há instalação automática via sudo. O preparador cria `.venv-metis` no SSD e instala dependências Python, inclusive NEAT-Python 1.1.0 e PyTorch CPU. A instalação exige acesso aos repositórios de pacotes; testes não consultam a API Nemotron real. Cache pip, Torch, XDG, HF, bytecode e arquivos temporários dos lançadores ficam em `treinamento/cache` e `treinamento/tmp`. O mínimo de espaço livre inicial é 10 GiB. Isso se refere aos dados da aplicação, não a logs do sistema operacional, swap ou o ZIP baixado originalmente.

## 2. Pré-treinamento

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R6
bash treinar_metis.sh --threads 4
```

A configuração padrão usa 46 famílias de problemas numéricos (matemática, estatística, finanças, AMMs, computação, lógica e método científico), 48.000 exemplos analíticos, 3.600 problemas de escolha de instrumento com rótulos derivados da execução de primitivas, 16 épocas, largura 448 e 6 camadas com conexões residuais; 1.065.829 parâmetros treináveis. Exemplos e rótulos são gerados localmente, não baixados de livros ou de um LLM. Não inclui leitura de texto livre nem conhecimento completo de finanças. Operações matemáticas de desenvolvimento não incluem as famílias de transferência `oscillation` e `mixed` no conjunto de treinamento instrumental; elas aparecem na validação independente (sem gradiente). A validação também contém famílias conhecidas com ruído. O teste final usa sementes separadas e exemplos numéricos fora da distribuição de treino. Não se deve confundir erro normalizado com precisão financeira real.

Arquivos:
- `treinamento/fundacao/curriculum.npz`: exemplos de treino e validação.
- `treinamento/fundacao/training_checkpoint.pt`: estado, época, AdamW, histórico, hashes; gravado atomicamente a cada época.
- `treinamento/fundacao/foundation.pt`: pesos finais; os indivíduos recebem cópias privadas.
- `treinamento/fundacao/training_report.json`: erro de rede inicial/treinada, referências convencionais, métricas por tarefa e hashes.

Retomar após interrupção, com os mesmos hiperparâmetros: repetir o comando. Para prolongar o treinamento, `bash treinar_metis.sh --epochs 32 --threads 4`. O número de épocas é total, não adicional. Alterar arquitetura ou quantidade de dados requer nova pasta dentro de R6 (flag `--store`); não sobrescrever a fundação anterior. Se houver interrupção antes do primeiro checkpoint, a existência de dataset sem checkpoint bloqueia o início; use outra pasta após conferir os arquivos. CPU é o padrão; o instalador não instala CUDA. Não há garantia de compatibilidade CUDA da GTX 1060. Treino offline é etapa separada e não entra nos 60 minutos da campanha.

## 3. Campanha principal

```bash
bash executar_evolucao_st040.sh --forecast-live
```

Painel: http://127.0.0.1:8051. Chave via ambiente `NVIDIA_API_KEY` ou prompt seguro. `--forecast-live` é opcional. Campanha preserva os parâmetros do R5: 100 fundadoras, até 200 vivas, 2.400 ciclos, até 500 consultas, 1,5 milhão de tokens, 48 min de pesquisa e reserva planejada de 12 min para avaliação. Fechamento, auditoria e ZIP podem exceder 60 minutos. A aprendizagem online usa CPU, SGD sem estados de momento por indivíduo, replay privado de até 128 exemplos, âncoras científicas verificadas, limite de 6.000 passos de gradiente liberado em fases e 4 passos de destilação por nascimento quando há orçamento. Cada 32 decisões oferece um treino; pode haver treino adicional após exemplos Prometheus validados. A rede guia a escolha de ações e de primitivas matemáticas a partir de observações, não substitui os verificadores financeiros. O núcleo numérico recebe novas questões de desenvolvimento e compara suas previsões com soluções analíticas; não há mérito pelo simples treino. O núcleo de alegações aprende exemplos numéricos efetivamente verificados das respostas do professor; não são pesos/logits do Nemotron nem uma destilação textual completa. O R5 continua preservando o acervo de referências dos dois pais. O METIS faz transferência neural a partir das previsões dos dois professores e amostras limitadas de seu replay (não promete herança integral de competências). A nova rede tem quatro cabeças funcionais (quantitativa, instrumento, ação e alegações) sobre um tronco comum privado, não três LLMs independentes. Seleção: bônus experimental de até 0,08 no fitness por acurácia em um conjunto comum de desenvolvimento (não no teste reservado).

Cada cientista tem `.pt` de nascimento, último checkpoint, aposentadoria quando aplicável, instantâneos dos progenitores no momento dos nascimentos, replay e estatísticas. A fundação realmente utilizada é copiada para o run. A pasta `runs/athena-r6-.../seed42_full/neural/` guarda os pesos; `metis_manifest.json` contém hashes e genealogia neural, `metis_evaluation.json` contém avaliação reservada. O ZIP de resumo inclui métricas, auditoria e referências, mas omite `.pt` e o diário bruto, que permanecem no SSD. Não há retomada integral de uma campanha interrompida nesta versão: retomada implementada para o pré-treino; checkpoints dos cérebros são persistidos para análise e futuras integrações. Para 200 redes, pesos FP32 ~853 MB (813 MiB), além de processo, SQLite, replay, dependências, gradientes transitórios e painel. Instantâneos históricos podem consumir vários GiB; os arquivos `latest.pt` são atualizados em lugar de multiplicar por checkpoint. Durante a execução podem ocorrer escritas adicionais no SSD. Nenhum modelo ou checkpoint é salvo na pasta do sistema por padrão pelos lançadores.

## 4. Controles e ciência

- `--no-metis-online`: impede atualizações de parâmetros durante a campanha; fundação continua disponível, e a seleção de ferramentas pré-treinada pode permanecer ativa.
- `--no-metis-transfer`: impede a destilação neural dos pais, preservando a herança de referências do GENIUS.
- `--no-metis-guide`: remove a orientação de ações e instrumentos pela rede, preservando aprendizagem se ativa.
- `--no-metis-selection`: remove o bônus de competência numérica no fitness.
- `--conditions asexual`, `no_heritage`, `no_genetics`, `solo` e demais condições R5 preservadas. `no_genetics` conserva a possibilidade de transferência cultural neural para não confundir genética com cultura.
- `--metis-every`, `--metis-steps`, `--metis-birth-steps`, `--metis-questions` controlam custo. Modificar parâmetros altera o experimento; para comparar condições, usar sementes e orçamento pareados, incluir tempo/gradientes/custo computacional, não apenas ciclos. Os exames reservados não recebem treino nem prêmio.

O novo teste fechado mede 512 exemplos quantitativos fora da distribuição de treino e 96 problemas de seleção instrumental, sem consulta à biblioteca ou Prometheus. Compara a fundação, amostra de sobreviventes antes/depois e descendentes no instante de nascimento contra snapshots dos pais. Preserva Common Garden e ACI-C originais. Não é um teste de QI, não comprova generalização natural-linguística ou evolução genética; transferência neural e genética são mecanismos distintos.

## 5. Validação desta distribuição

84 testes executados, 82 aprovados, 2 pulados por indisponibilidade do NEAT-Python no ambiente de construção. O instalador local exige a versão real. Testado pré-treino real de 1.065.829 parâmetros com 12.288 exemplos numéricos, 768 tarefas instrumentais, 10 épocas: erro absoluto médio normalizado na validação 0,278692 (não treinado) → 0,121861 (treinado), mas regressão linear por tarefa foi melhor (0,077600). A perda de oportunidade média por escolha de instrumento caiu 0,429728 → 0,160845; referência fixa de treino 0,363123. Não se trata do treino padrão completo de 48.000 exemplos/16 épocas. Nenhum peso desse piloto é distribuído: treinar no Sherlock é necessário.

Piloto integrado com CSV histórico, 16 fundadoras, 48 ciclos e carreira reduzida para verificar nascimentos: 38 cérebros criados, 22 descendentes biparentais com dois professores neurais, 171 passos de gradiente (105 online, 66 na herança), 14 métodos guiados pela rede, 11 questões quantitativas (7 dentro da tolerância normalizada de 0,05), 8 exemplos verificados de API MOCK. 136 arquivos de pesos auditados (aprox. 584 MB), auditoria GENIUS/HEPHAESTUS e reserva financeira concluídas. Exame fora de distribuição: erro da fundação 0,289700; ganho médio de seis filhos em relação ao melhor pai -0,000351; ganho médio antes/depois de 14 sobreviventes +0,000274. Não há evidência de superioridade hereditária neste piloto. Preservados os resultados negativos. O METIS é uma primeira implementação especializada, não a arquitetura completa de inteligência natural-linguística proposta.

Cinematic: sintaxe JS verificada; renderização 2D com telemetria real do piloto e WASM, sem erros de JavaScript na avaliação em memória. Navegação HTTP local bloqueada pelo navegador de teste; WebGL indisponível. Não foi testado no seu SSD, NEAT real, API real ou treinamento completo na sua máquina. O guardião foi testado recusando execução fora do mountpoint; não se alegou acesso ao disco do usuário. A exceção exata do R5 permanece desconhecida; R6 grava `report_pre_audit.json` antes da auditoria e inclui `audit_error.txt`/`error_traceback.txt` no resumo em caso de falha, sem rotular auditoria falha como aprovada.

Logs e relatório do piloto em `validacao/r6/`. Arquivos R5 alterados preservados em `migration/st040_r5_source/`.

## 6. Enviar resultados

```bash
find /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R6/runs \
 -type f -name 'acre_st040_athena_resumo.zip' -printf '%T@ %p\n' \
 | sort -nr | head -1 | cut -d' ' -f2-
```

Para analisar o aprendizado antes de uma campanha, envie `treinamento/fundacao/training_report.json`. Não envie a chave de API nem os arquivos de pesos enormes, salvo necessidade específica.
