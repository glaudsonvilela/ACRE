# ATHENA R10.2 — GENESIS INTELLECTUAL

Pacote complementar de formação neural offline para a base `R10-DISCOVERY` (R10.0). Inclui, sem alterar seus bytes, os arquivos do pacote complementar R10.1 (DAEDALUS16). Nenhum arquivo original do motor, painel Campus Imersivo, METIS, economia ou mecanismo de evolução é substituído. Não é um novo motor live. Não executa consultas ao Prometheus, não usa chave NVIDIA e não realiza operações financeiras reais.

## 1. Instalação e execução

Pré-requisitos: SSD Sherlock montado em `/mnt/sherlock-ssd` em sistema de arquivos distinto de `/`; R10-DISCOVERY íntegro; ambiente `ACRE-ST-040/R6/.venv-metis` funcional com PyTorch e NumPy; pesos MEDUZA em `ACRE-ST-040/R8-MEDUZA/treinamento/full/foundation_meduza.pt`; HERMES original fornecido pelo R10. O METIS não é carregado para treinamento. São exigidos pelo menos 10 GiB livres no SSD e 5 GiB de memória disponível na entrada das etapas. Essas verificações não são garantias de desempenho ou de ausência de OOM no hardware real.

Após baixar `ACRE_R102_GENESIS_INTELLECTUAL.zip` em Downloads:

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R10-DISCOVERY
unzip -n "$(xdg-user-dir DOWNLOAD)/ACRE_R102_GENESIS_INTELLECTUAL.zip"
sha256sum --check --quiet R10_SHA256SUMS
sha256sum --check --quiet DAEDALUS16_SHA256SUMS
sha256sum --check --quiet GENESIS_SHA256SUMS
bash executar_genesis.sh check
```

O modo `check` verifica os três manifestos, o SSD e o ambiente, executa os testes e informa os hashes das fundações. Se houver divergência, interrompa; não sobrescreva nem force a verificação. `unzip -n` preserva arquivos existentes; os manifestos detectam conflitos. Se ainda não instalou R10.0, instale primeiro o ZIP original `ACRE_ST040_R100_DISCOVERY.zip` em `R10-DISCOVERY`, conforme suas instruções.

### Teste curto local (sem substituir o treino completo)

```bash
bash executar_genesis.sh smoke
```

Usa `treinamento/genesis/smoke`, com 32 situações H/M, 32 contextos D, uma época e avaliação conjunta reduzida. O smoke daqui foi executado diretamente pelas funções Python em ambiente de diagnóstico; o script com as guardas de montagem deverá ser executado no Ubuntu. Os pesos da MEDUZA utilizados aqui foram a fundação de diagnóstico R10, não a sua fundação local definitiva.

### Treinamento intensivo

```bash
bash executar_genesis.sh all
```

A sequência é HERMES, MEDUZA, DAEDALUS-16M, controle DAEDALUS-4M, benchmark individual, treinamento conjunto e benchmark conjunto com teste de retenção, exportação. São cargas substanciais: currículo financeiro inclui simulações e o treino de dois Transformers pode ser demorado em CPU. Os processos são sequenciais, CPU-only, 4 threads por padrão (2 no smoke). Não existe execução simultânea das quatro redes em treinamento. O joint mantém três modelos carregados para gerar experiências, e atualiza os pesos sequencialmente. Não há previsão de duração nem teste de RAM/velocidade em escala máxima no hardware do usuário.

Se interromper, repita o mesmo comando, sem mudar parâmetros. Bancos de dados são produzidos em chunks com hashes; pesos são salvos atomicamente em checkpoints de lotes/épocas. Um reinício pode perder os lotes após o último checkpoint, não todo o treinamento. Mudanças nos dados, código ou hiperparâmetros exigem outro nome de experimento. `all` usa `full` e os checkpoints desse experimento. Não iniciar a campanha live em paralelo; há trava local compartilhada. A formação não instala os novos pesos no motor.

Etapas manuais equivalentes (mesmos defaults do `all`):

```bash
bash executar_genesis.sh hermes --save-every 1000
bash executar_genesis.sh meduza --save-every 500
bash executar_genesis.sh daedalus --size 16m --save-every 1000
bash executar_genesis.sh daedalus --size 4m --save-every 1000
bash executar_genesis.sh bench
bash executar_genesis.sh joint --save-every 500
bash executar_genesis.sh joint-bench
bash executar_genesis.sh export
```

Saída: `treinamento/genesis/full/`, e arquivo de resultados `treinamento/genesis/genesis_full_AAAAMMDD-HHMMSS.zip` (somente relatórios e manifestos, sem checkpoints/chaves). O comando `export` informa `ENVIE: ...`. Para o smoke, use `bash executar_genesis.sh export --experiment smoke`. Pesos originais são preservados; a remoção deste pacote complementar não altera o motor anterior. Não apague `treinamento/genesis` se quiser retomar.

## 2. Currículos e limites

| Modelo | Parâmetros | Treino | Validação | Máximo de épocas |
|---|---:|---|---|---:|
| HERMES | 12.290 | 250.000 situações × 4 perguntas = 1.000.000 pares de avaliação | 2.048 situações | 30 |
| MEDUZA | 2.230.336 | mesmas 250.000 situações, rótulo de decisão | mesmas 2.048 | 20 |
| DAEDALUS-16M | 15.901.696 | 131.072 contextos, banco de 12 candidatos por contexto | 2.048 contextos | 15 |
| DAEDALUS-4M | 4.074.912 | exatamente o mesmo currículo do 16M | mesmas 2.048 | 15 |

HERMES/MEDUZA: equações públicas sintéticas de diagnóstico, orçamento, classes causais e variáveis auxiliares. O estimador HERMES aprende o valor da pergunta; o codec ACRE-Lang continua determinístico e não é uma rede tradutora de linguagem geral. Os pares são ocorrências; não um milhão de significados distintos. O treinamento utiliza famílias 0–3, a validação família 4 e o benchmark família 5 (sementes distintas). A fundação anterior pode já ter visto famílias 4 e 5. O benchmark compara o regret de decisão, taxa de escolha ótima em todos os casos e apenas nos casos acionáveis, abstenção indevida e perguntas não produtivas.

DAEDALUS: 32.768 contextos em cada um dos quatro domínios (finanças, aproximação de funções, controle e rede de recursos); até três demonstrações úteis por contexto. Seleção por recompensa ponderada de novidade, utilidade, diversidade, transferência e eficiência. Cada contexto possui avaliadores de desenvolvimento e transferência; os dois fazem parte do currículo. Os cenários de benchmark são separados. O modelo tem espaço para quatro instruções em cada programa, e os programas não financeiros usam seis operações limitadas em um vetor de seis parâmetros, não execução de Python arbitrário. A formação é aprendizagem supervisionada ponderada, não RL. Controle de 4M/16M: mesma geração de dados e limite máximo de épocas; o early stopping pode produzir número efetivo diferente de épocas.

Os dados financeiros continuam os disponíveis no motor e a base diária BTC 2021–2025. A separação cronológica conserva as limitações da base já usada: 2024–2025 não é prova prospectiva independente e os prêmios de opções são simulados. Os outros domínios são problemas sintéticos explícitos. Não houve aquisição de dados novos nesta revisão. As famílias de funções, perturbações e distribuição de recursos variam entre treino, validação e benchmark; isso não prova generalização aberta. O número de contextos mede tentativas, não o número de demonstrações aceitas. A formação inteira prevê 4.326.400 chamadas de avaliação de cenários no currículo DAEDALUS, contando referências e validação, antes do benchmark (mesmo banco para os dois tamanhos).

## 3. Formação conjunta

A etapa `joint` constrói 4.096 episódios de treino e 256 de validação, com seis hipóteses causais e perguntas de medição de funções. MEDUZA propõe uma medição; HERMES pode refinar a escolha. O observador fornece o resultado via ACRE-Lang. Um DAEDALUS gera procedimentos e outro recebe a medição e, quando houver um candidato positivo, um procedimento do primeiro como doador. O avaliador mede qualidade e validade; professores determinísticos também fornecem candidatos. Só as demonstrações filtradas entram no currículo. A etapa seguinte ajusta sequencialmente os três modelos usando esse banco compartilhado, em até quatro épocas cada. Não é backpropagation através da colônia inteira, nem treinamento de 50 indivíduos privados. O laboratório controla acesso aos resultados reservados, não toma o lugar de uma inteligência líder dentro do motor.

O benchmark conjunto usa 128 episódios de matemática em uma família reservada; compara pesos individuais/conjuntos e com/sem compartilhamento de doador, sob os mesmos limites de candidatos e medições. O controle sem doador mantém as medições para isolar o efeito específico da troca de métodos. Há também teste de retenção H/M e DAEDALUS nos quatro domínios (48 casos D). Os benchmarks são experimentais. Não são autorização automática de adoção dos pesos. As redes guardam a melhor época pela validação; a avaliação de retenção posterior é necessária antes de propor promoção. HERMES preservou a fundação inicial quando o treino não trouxe melhoria.

## 4. Evidência executada neste ambiente

- 16 testes automatizados aprovados (8 do R10.1 e 8 novos), sintaxe do launcher verificada.
- Smoke individual: 32 situações H/M (128 pares), 32 contextos D (48 demonstrações), uma época; validação D: 19 demonstrações. Retomada de treino concluído confirmou o hash inalterado do checkpoint.
- HERMES manteve a melhor época 0. MEDUZA diagnóstico reduziu o regret na validação de 0,08660 para 0,05748. DAEDALUS-16M reduziu NLL de 5,04672 para 3,23642. Não se pode concluir superioridade científica a partir dessas perdas.
- Benchmark individual: 32 situações H/M e 8 casos D. 32/32 mensagens do teste de codec preservaram integralmente o objeto tipado.
- Joint: 8 episódios de treino, 8 de validação, uma época por modelo; 40 demonstrações úteis de treino, 35 de validação, 8 medições e 5 doadores no treino. Melhor época HERMES=0, MEDUZA=1, DAEDALUS=1.
- Benchmark conjunto: 8 episódios, 4 propostas por braço. A troca de doador não elevou o ganho médio reservado nesse pequeno ensaio; houve menos diversidade. Ganho médio dos pesos individuais 0,03381 e dos pesos conjuntos 0,05845, na métrica normalizada de matemática, não retorno financeiro. Retenção: resultados mistos em 2 casos por domínio. Nenhum desses resultados demonstra inteligência coletiva superior ou valida o treinamento completo.

Os relatórios reais do smoke constam em `validation_genesis/`. Não são pesos finais nem métricas da sua máquina. Não há chamadas reais ao Nemotron na formação atual: professores são verificadores determinísticos. O futuro uso do Prometheus como professor, integração do DAEDALUS ao motor com memória privada, plasticidade, herança, treino de toda a colônia e dados de opções reais continuam pendentes. Não iniciar `live` por causa desse pacote.
