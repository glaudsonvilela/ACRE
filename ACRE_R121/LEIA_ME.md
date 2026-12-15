# Colônia · ACRE R121 experimental

A R121 reúne processamento acelerado, formação neural, análise de fluxo, experimentos históricos e aprendizado por resultado líquido. O modo de validação usa exclusivamente dados gravados, sem chave ou cobrança. Toda a execução financeira é simulada. O modo separado `teste` pode usar a cota da NVIDIA e só é iniciado por comando explícito.

## Validação no SSD

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/ACRE_R121
sessao=/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R112-DADOS/R117-1-20261213-235734-a05984c-60min
bash executar_r121.sh hardware
bash executar_r121.sh check --cerberos sim
bash executar_r121.sh formar
bash executar_r121.sh comparar --cerberos sim --sem-quadro --sessao "$sessao"
```

O lançador reutiliza o ambiente Python da R6. O comando `hardware` exercita inferência e gradientes das redes. `formar` usa duas gravações públicas incluídas, cria cópias locais e registra a origem. Os modelos de referência permanecem intactos. O comando `comparar` cria uma pasta em R112-DADOS e um arquivo VALIDACAO_R121-*-replay.json fora dela. O controle é a R121 com as mesmas identidades fixas, sem a formação adicional e sem o módulo de disciplina. O treinamento online original continua nos dois perfis. Cada perfil inicia com 100 formigas, API simulada, latência de decisão zero e os mesmos horários. As trajetórias podem mudar e os identificadores de operação entre perfis não são pares.

## 1. Processamento e tempo

- `--dispositivo auto` verifica CUDA, executa operações reais e usa CPU se a instalação não suportar as redes. `--dispositivo cpu` força CPU. `--dispositivo cuda` interrompe se houver incompatibilidade. O pacote não instala drivers ou outra versão do PyTorch.
- HERMES, MEDUZA, METIS, DAEDALUS e CHAOS usam o dispositivo selecionado na R121. G1, G2, G3, a fundação R8 e a auditoria CERBEROS permanecem em CPU para preservar a reconstrução independente. A simulação contábil mantém aritmética decimal.
- Um trabalhador processa o histórico e ajusta cópias entre ciclos. A aplicação dos gradientes ocorre em ordem, antes do próximo ciclo ou do fechamento. Se o trabalho atrasar, o motor espera em vez de usar uma mistura de versões. A captura CHRONOS permanece separada.
- O painel Trilha científica mostra dispositivo, CPU do processo, pico de memória, tempos por rede e VRAM. A utilização das GPUs é uma amostra do sistema via nvidia-smi, quando disponível. A CPU pode ultrapassar 100% ao ocupar mais de um núcleo. O arquivo tempo.json contém medições de cada ciclo. Compare o tempo total de replay, a espera e a latência das redes. O intervalo programado da captura continua em 3.600 segundos para 149 ciclos.

## 2. Formação financeira e revisão dos resultados

As quatro redes principais compartilham 28,5 milhões de parâmetros. Duas gravações anteriores fornecem exemplos em ordem temporal. O treinamento considera dez técnicas de curto prazo com duas durações máximas, 45 e 80 quadros. Para cada mercado e instante, o simulador compara os resultados líquidos das direções e prazos distintos. Regras que chegam à mesma decisão compartilham a execução. Uma oportunidade positiva e uma abstenção recebem o mesmo espaço na seleção dos exemplos de entrada. Os resultados futuros servem apenas de alvo retrospectivo.

HERMES, MEDUZA e METIS também recebem uma segunda tarefa. Uma vez encerrada a operação simulada, elas estudam o resultado, a tarifa debitada e a causa da perda. A DAEDALUS recebe apenas o contexto que existia antes da entrada. O treino faz duas passagens. Cada passo pode ser desfeito pela primeira validação. Um segundo bloco temporal decide a adoção da cópia de cada rede. Redes que recebem a revisão precisam melhorar nas duas tarefas desse bloco. Não se usa o último bloco para novos ajustes. As janelas entre blocos são separadas, embora casos no mesmo bloco possam se sobrepor.

O carregamento exige que a formação termine antes do começo da avaliação. Uma memória publicada de campanha PAPER compatível tem precedência. Os replays começam sem a memória de campanhas anteriores. O arquivo formacao.json discrimina as métricas, as assinaturas e a elegibilidade. O campo formacao119.originais do relatório mostra as redes que mantiveram a referência. Os nomes de alguns campos antigos foram mantidos para compatibilidade.

## Disciplina individual

Cada formiga faz 256 exercícios aritméticos de resultado bruto, comissão de entrada, comissão de saída, financiamento com sinal e custo de execução. Uma regressão linear individual aprende o efeito dessas parcelas. A prova separada contém 96 exercícios com combinações de tarifas diferentes. A comparação bruta usa apenas o sinal do resultado anterior aos custos. A prova avalia contas com valores dados, sem tentar prever preços.

Antes de cada simulação a formiga registra em pesquisa uma estimativa de cobertura dos custos em pontos-base. O cenário usa a projeção direcional do motor, o spread e as tarifas, sem antecipar profundidade futura ou financiamento desconhecido. Uma previsão favorável pode acabar em perda. O resultado oficial é o do simulador PAPER, obtido com os preços de preenchimento e as comissões debitadas. O spread já reflete a execução nas duas pontas. A revisão confere a identidade entre o resultado das execuções, financiamento, taxas e líquido. Não há novo desconto sobre o valor liquidado.

A memória mantém separados os dados da carteira e do laboratório. As revisões dos dois ambientes orientam a pesquisa. Uma perda causada pelos custos aumenta o peso de investigar tarifa e duração. Outras perdas estimulam testar a hipótese contrária. Uma vitória eleva a prioridade de replicar. Duas perdas consecutivas limitam a 100 o orçamento das novas propostas do currículo financeiro e de seus controles durante os três fechamentos seguintes. Outra perda na sequência renova a cautela. Essa restrição não muda operações abertas, limites de proteção nem as demais origens de propostas. Nenhuma técnica sai do repertório. O efeito do histórico individual no peso de cada técnica é limitado a 30% para cima ou para baixo.

Com pelo menos seis resultados de laboratório e exemplos positivos e não positivos antes das taxas, a memória calcula a frequência bruta de ganhos e o ponto de equilíbrio histórico. Este equivale à perda média acrescida do custo médio, dividida pela soma do ganho médio e da perda média. Uma maioria de ganhos brutos com resultado líquido médio não positivo estimula rever a execução. Esses valores descrevem a amostra observada.

O Campus Vivo exibe a última revisão e a próxima hipótese. Consulte revisoes121.json para as contas por operação. Os registros em linhagens116.json conservam a experiência por identidade na continuidade de uma campanha completa auditada e publicada. O replay não publica esses dados.

## 3. Estratégias, criatividade e fluxo

| Especialização | Hipóteses de pesquisa |
|---|---|
| Técnica | Tendência, reversão e rompimento com confirmação de volume |
| Execução | Desvio do VWAP móvel e fluxo agressor |
| Microestrutura | Pressão de compra e venda, livro e absorção estimada |
| Grandes fluxos | Tamanho médio relativo dos negócios e dados de grandes endereços, se existirem |
| Derivativos | Funding, prêmio em USD-M e mudanças nos contratos em aberto |
| Fundamentos | Indicadores macroeconômicos ou de oferta presentes e vigentes |
| Blockchain | Atividade de rede, filas, métricas on-chain e fluxos de corretoras quando disponíveis |
| Risco | Profundidade relativa e concordância das pontas do livro com o fluxo |

O código atribui uma especialidade inicial pelas preferências herdáveis. Ela aumenta o peso de algumas hipóteses sem excluir as outras. A distribuição inicial de projetos financeiros é 40% de regras conhecidas, 30% de aperfeiçoamento, 20% de combinações e 10% de criação livre. Cada peso pode variar até 25% antes de normalizar, segundo resultados pareados. A distribuição observada varia conforme sorteios, dados disponíveis e vetos. O restante da pesquisa da colônia mantém seus próprios canais. Uma variação precisa superar o controle com lucro positivo para receber um sinal favorável nessa escolha.

Pressão, absorção e tamanho relativo são estimativas públicas. O motor não consegue identificar titulares de contas ou suas intenções. Campos ausentes não são inventados. O modelo não assume que uma prática institucional seja lucrativa para o tamanho das posições PAPER.

## 4. Laboratório histórico em paralelo

O laboratório usa somente séries de BTC Spot fechadas e disponíveis naquele instante. Os resultados entram no ciclo seguinte. Considera três barras de um minuto, duas horas, 72 horas e 30 dias. Cada decisão usa o passado até o sinal. A entrada hipotética usa a abertura seguinte e a saída usa o fechamento no horizonte. A conta desconta taxa de Spot e uma hipótese de 0,02% de deslizamento por lado. Não há fila nem profundidade histórica reconstruída por candle.

Cada ferramenta usa janelas sem sobreposição no próprio horizonte. Várias ferramentas podem medir a mesma janela. O total é de hipóteses avaliadas na última série por intervalo, sem somar repetições de atualizações anteriores. Exigir três exemplos por ferramenta e horizonte limita o uso de amostras pequenas. O ajuste de peso é limitado a 22% e alcança apenas a pesquisa Spot e os seus cadernos. Os resultados não pagam prêmios e não liberam carteira. O replay de execução também compara cinco fatias iguais com cinco fatias baseadas nos volumes anteriores. O desvio em pontos-base é medido frente ao primeiro preço de abertura. É uma aproximação de fragmentação, sem ordens institucionais reais.

## 5. População fixa

Todas as formigas que iniciam uma campanha permanecem até o fechamento. A implementação remove a substituição por desempenho, tempo e inatividade. Um projeto pode encerrar ou mudar de hipótese preservando sua autora. As proteções financeiras e operacionais da carteira permanecem. Esperar não dá prêmio e não gera punição por tempo. Uma contraprova que perde menos que a alternativa segue contabilizada como perda.

Os intervalos de 15 minutos são apurados depois do teste a partir da hora de início de cada proposta na gravação. Não participam de decisões, treinamento ou classificação. O último intervalo pode estar incompleto. As janelas resumem os fechamentos válidos das propostas iniciadas naquele intervalo.

## Comparações adicionais

Para medir o efeito isolado das mudanças, use o comando opcional abaixo na mesma pasta e com a variável sessao definida.

```bash
bash executar_r121.sh ablacoes --cerberos sim --sem-quadro --sessao "$sessao"
```

A análise inclui controle de população fixa, R121 completa, R121 sem a formação neural inicial e R121 sem o módulo individual. Em todos os casos as contas originais são preservadas e as tarifas são debitadas. Confira a presença da formação em cada relatório antes de interpretar diferenças.

## A correção de treino mantida desde a R117.2

Cada mercado guarda uma previsão imutável até reunir quatro resultados encerrados, revistos e com inícios distintos após a previsão. Os conselhos continuam a ser atualizados a cada seis ciclos. Um conselho novo não apaga os resultados pendentes. Há apenas uma previsão em avaliação por mercado. O mesmo episódio não completa vários grupos.

Para validar um candidato, o motor escolhe até três grupos novos que já têm pelo menos dois grupos de treino estritamente anteriores. A última publicação do treino deve vir antes da previsão de validação. O motor faz uma verificação adicional no fecho. O terminal informa a cada seis ciclos o progresso, as esperas e a soma das tentativas dos cinco especialistas. O relatório mostra mudanças de instrumento e mudanças efetivas de estratégia separadamente.

As condições de aceitação e o limite de desvio foram mantidos. Uma tentativa pode ser recusada. Se faltar cobertura no fim da hora, o terminal mostra R121_COBERTURA_PARCIAL, preserva o ZIP, encerra com código 4 e não promove os pesos. Isso mantém separadas a integridade da gravação e a cobertura do experimento.

## CHRONOS

O COIN-M passa a ter dois WebSockets públicos simultâneos para BTCUSD_PERP. Os dois usam a mesma fonte e compartilham sua conexão de internet. O primeiro evento válido de cada sequência entra no motor. O filtro usa a última atualização do livro, o identificador do negócio agregado e o instante do preço de marcação. A fila e a gravação contêm uma cópia de cada evento aceito. A auditoria refaz a sequência. Spot e USD-M mantêm o transporte anterior.

Uma via silenciosa pode se reconectar enquanto a outra continua. O prazo de uso da marcação e da recepção do livro continua em 5.000 ms, verificado a cada amostra. No COIN-M também se verifica a idade do evento do livro na fonte. O prazo para o leitor e as verificações de sequência do CHRONOS permanecem iguais. Não há criação de preços ou reinício do livro no meio da campanha. As reconexões físicas constam em `capture.redundancia_cm` na fita. O campo `capture.reconnects` conta reinícios do fluxo lógico.

O CHRONOS rejeita uma perda das duas conexões, dados vencidos, cópias recentes conflitantes, falhas de integridade ou quebras da sequência. Por precaução a R117.2 também rejeita saltos na numeração dos negócios agregados de COIN-M. Isso pode interromper a campanha se a fonte pular números. Não há repetição automática da hora com NVIDIA.

O terminal mostra o estado do COIN-M no início, nas mudanças observadas a cada ciclo e ao final. `CHRONOS/saude_cm.json` inclui contagens de eventos recebidos, aceitos e descartados, aberturas e quedas. O campo de conexões ativas reflete a última medição. Em caso de atraso, `failed.json` informa as idades no instante da verificação, antes do fechamento dos sockets. `depth_ms` mede o tempo desde a última atualização aplicada. `mark_ms` considera a hora do preço corrigida pelo relógio da fonte. Os campos por conexão mostram a idade local da recepção.

A campanha interrompida antes do fecho continua disponível para diagnóstico. Ela não fornece pesos para a próxima hora. A R121 mantém suas próprias referências de memória em `memoria-119-*.json`. Nenhuma pasta anterior precisa ser removida.

## Acompanhar uma formiga

No Campus Vivo, abra **Trilha científica**, selecione a formiga e clique em **Ver genes e gráfico**. A linha verde corresponde ao preço de fechamento. A laranja acompanha a leitura normalizada do indicador por ciclo de decisão. As escalas de tempo são independentes. O seletor permite explorar um indicador sem alterar as decisões. Veja **Última expressão** para saber o que a formiga realmente testou e **Catálogo e disponibilidade** para consultar o que já pode ser calculado. Cada proposta guarda os campos, valores e sinais em `agendados.jsonl`, dentro de `research.financeiro116`.

| Preferência | Efeito |
|---|---|
| Tendência e reversão | Peso na escolha de famílias técnicas e na votação de prazo longo |
| Fundamentos e on-chain | Peso de métricas vigentes. A ausência de uma fonte impede a seleção do indicador |
| Paciência e horizonte | Duração do teste, escala pesquisada e classificação de prazo |
| Risco | Orçamento da simulação e distância de proteção do caderno |
| Confirmação | Limiar mínimo de ativação |
| Contraposição | Frequência com que se testa a leitura inversa |
| Combinação | Frequência de uso do novo ramo e de hipóteses com duas ferramentas |

Os pais contribuem para cada uma das dez preferências, com mutação limitada. Cada nova ferramenta gera uma hipótese de pesquisa. Na proposta automática o controle usa o momento dos cinco últimos quadros com o mesmo prazo, mercado, orçamento e custos. A preferência por instrumento aumenta quando a proposta supera o controle com ganho líquido positivo e cai se perde para ele. Uma combinação divide o mesmo resultado entre os instrumentos participantes. Isso limita a atribuição causal. A memória dessas preferências é coletiva. O mérito financeiro continua separado. Os indicadores de risco ficam disponíveis como componentes de expressões e para observação. Não viram gatilhos direcionais automáticos sozinhos.

O motor pode apresentar até oito campos financeiros à NVIDIA por pergunta. Valores de fontes locais também podem fazer parte desse contexto e do ZIP de resultados. Use somente dados públicos ou que possam ser compartilhados, sem chaves, segredos nem identificadores pessoais. Os campos `fx_` servem para entradas. Uma saída não pode depender de uma leitura antiga de um desses campos.

## Horizontes e continuidade

- As carteiras curtas de Spot, USD-M e COIN-M preservam a execução da R115, com limite de 300 segundos. A pesquisa financeira automática propõe de 30 a 240 segundos. O perfil scalp usa apenas essa parte.
- Cada uma das 34 vagas Spot tem um caderno independente, iniciado com 1.000 USDT virtuais. Os horizontes de referência são day de duas horas, swing de 72 horas e position de 30 dias. Esses valores são escolhas experimentais. Os perfis das vagas de futuros influenciam a pesquisa curta, sem abrir cadernos longos de derivativos.
- Day prioriza o livro de um minuto, depois o BTC Spot de um minuto e o livro de cinco minutos. Swing busca uma hora e aceita cinco minutos como alternativa. Position exige histórico diário. Uma votação usa pelo menos dois indicadores técnicos e pode ponderar fundamentos. A execução simulada considera taxa, quantidade ao melhor preço, lote e valor mínimo. Os saldos individuais não correspondem a uma conta compartilhada.
- Entrada e saída exigem observação posterior à decisão. Prazo, proteção ou inversão confirmada podem motivar saída. Sem captura entre campanhas, não se sabe o que ocorreu durante a lacuna. O motor só volta a decidir ou executar nas observações disponíveis. Ordens de entrada pendentes expiram ao fim da sessão. Uma hora não valida uma tese de vários dias.
- A próxima campanha completa do mesmo perfil, no mesmo pacote, recupera as dez preferências por vaga, o histórico de ferramentas, os cadernos e os pesos anteriores quando a sessão de origem passou pela auditoria e pelo critério da API. As memórias de outros perfis e versões permanecem separadas. A primeira execução da R121 pode carregar as cópias validadas da formação local. O fechamento de uma posição no caderno longo não paga prêmio na carteira curta e não é usado como amostra do treino neural curto.
- Confira `financeiro116.horizontes` no relatório. `realizado` soma posições liquidadas. `marcado` inclui o resultado ao melhor comprador, descontando a taxa simulada. O detalhamento está em `posicoes116.json`, `linhagens116.json` e `insumos116.json`. A auditoria reconstrói as escolhas e as posições. Ela verifica consistência com as entradas gravadas, sem comprovar a veracidade de uma fonte local.

## Séries, dados opcionais e catálogo

O CHRONOS continua sendo a origem da execução. Nos intervalos de 10 s, 1 min e 5 min os preços locais usam o ponto médio do livro observado, com volume por diferença das leituras acumuladas. São aproximações das barras negociadas. As referências BTCUSDT de 1 minuto, 1 hora e 1 dia vêm de barras fechadas do Spot, mesmo ao estudar um contrato futuro. O piloto e a hora de mercado tentam obter essas séries, contratos em aberto USD-M e contagem, tamanho e taxa média da fila de transações do Bitcoin. Se a leitura pública falhar, o terminal indica a indisponibilidade e o catálogo mostra a cobertura efetiva. Uma fonte atendida pode ainda não ter histórico suficiente.

Consulte a documentação de [barras da Binance](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints), [contratos em aberto](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Open-Interest) e [Esplora](https://github.com/Blockstream/esplora/blob/master/API.md). Os dados da rede Bitcoin e a cadeia de recibos das formigas têm finalidades distintas.

A entrada local opcional é uma lista JSON em `/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R112-DADOS/contexto116.json`, lida no início de cada captura. Em replay sobre fita sem insumos use `bash executar_r121.sh replay --sem-quadro --contexto "/caminho/contexto116.json"`. Para sessões com insumos gravados, a comparação reutiliza esses registros de acordo com sua disponibilidade. Não substitua os originais.

Exemplo apenas de formato, com valor fictício que não deve alimentar uma análise real.

```json
[
  {
    "tipo": "fato",
    "fonte": "exemplo didático",
    "fim_ms": 1735689600000,
    "disponivel_ms": 1735693200000,
    "vence_ms": 1735776000000,
    "campo": "mvrv",
    "valor": 0.8
  }
]
```

Todas as datas são Unix em milissegundos UTC. Use como disponibilidade o instante real de acesso à publicação, inclusive em revisões. Um fato só vale de `disponivel_ms` até antes de `vence_ms`, por até 120 dias. A maioria dos sinais depende de variação entre duas observações válidas em períodos distintos. MVRV, SOPR, NUPL, fluxo de corretoras, fluxo de baleias e surpresa macro usam leitura de nível. Os sinais são heurísticas em [−1, 1]. Para taxas, use fração decimal e uma convenção constante em todas as observações. Não misture provedores com unidades diferentes.

Para importar barras use os campos `tipo` (btc1, h1 ou d1), `fonte`, `fim_ms`, `disponivel_ms` e `barras`. Cada barra tem seis números em ordem de fim exclusivo UTC em ms, abertura, máxima, mínima, fechamento e volume. Forneça de 1 a 512 barras contíguas por registro, alinhadas ao período, encerrando em `fim_ms`. O motor deixa de usar uma série quando a distância do último fechamento atinge dois períodos. O arquivo deve ter menos de 8 MiB e no máximo 3.000 registros. A falta de dados em fitas antigas preserva essa ausência. Leituras futuras não entram no ZIP de insumos.

### Lista implementada

São 31 instrumentos técnicos e 29 campos de contexto, derivativos, rede e fluxo. A coluna de origem descreve como um campo pode chegar ao motor. Um indicador implementado pode estar indisponível por falta de observações. Elliott, Wyckoff e SMC são aproximações explícitas. 

| Chave | Medida | Origem |
|---|---|---|
| `sma` | Média simples 20 | Barras fechadas |
| `ema` | Médias exponenciais 9 e 21 | Barras fechadas |
| `kama` | Média adaptativa de Kaufman 10 | Barras fechadas |
| `macd` | Histograma MACD 12/26/9 | Barras fechadas |
| `ichimoku` | Ichimoku 9/26/52 com nuvem deslocada 26 | Barras fechadas |
| `donchian` | Rompimento Donchian 20 | Barras fechadas |
| `regressao` | Inclinação linear 20 | Barras fechadas |
| `roc` | Retorno em 5 barras | Barras fechadas |
| `estrutura` | Máximas e mínimas em dois blocos | Barras fechadas |
| `elliott` | Impulso de cinco ondas por pivôs confirmados · aproximação | Barras fechadas |
| `correlacao` | Correlação de retornos com o Spot × direção do Spot | Barras fechadas |
| `rsi` | IFR de Wilder 14 | Barras fechadas |
| `stoch` | Estocástico %K 14 | Barras fechadas |
| `cci` | CCI 20 | Barras fechadas |
| `boll` | Bollinger 20 e 2 desvios | Barras fechadas |
| `keltner` | Canal de Keltner 20 e 2 ATR | Barras fechadas |
| `fibo` | Retração de Fibonacci de 61,8% do intervalo anterior | Barras fechadas |
| `suporte` | Suporte e resistência 20 | Barras fechadas |
| `divergencia` | Divergência do IFR em 5 barras | Barras fechadas |
| `engolfo` | Engolfo de corpos | Barras fechadas |
| `pavio` | Rejeição por pavio | Barras fechadas |
| `wyckoff` | Spring e upthrust · aproximação | Barras fechadas |
| `smc` | Varredura e quebra de estrutura · aproximação | Barras fechadas |
| `obv` | Variação do OBV em 10 barras | Barras fechadas |
| `vwap` | VWAP móvel de preço típico 20 · estimativa | Barras fechadas |
| `perfil` | Preço de maior volume em 12 faixas · estimativa | Barras fechadas |
| `mfi` | Money Flow Index 14 | Barras fechadas |
| `chaikin` | Fluxo de Chaikin 20 | Barras fechadas |
| `atr` | ATR de Wilder 14 | Barras fechadas |
| `vol` | Desvio dos retornos 20 | Barras fechadas |
| `drawdown` | Recuo desde o máximo de 20 fechamentos | Barras fechadas |
| `supply` | Oferta circulante BTC | Arquivo local |
| `marketcap` | Capitalização em USD | Arquivo local |
| `emissao` | Emissão diária BTC | Arquivo local |
| `inflacao` | Inflação anual da oferta | Arquivo local |
| `unlock` | Desbloqueios previstos em USD | Arquivo local |
| `tvl` | TVL em USD | Arquivo local |
| `receita` | Receita de protocolos em USD | Arquivo local |
| `juros` | Juros básicos | Arquivo local |
| `cpi` | Inflação ao consumidor | Arquivo local |
| `dolar` | Índice do dólar | Arquivo local |
| `macro` | Surpresa macroeconômica normalizada | Arquivo local |
| `oi` | Contratos em aberto BTC USD-M | Pública ou local |
| `liquidacoes` | Liquidações em USD | Arquivo local |
| `funding` | Taxa de financiamento | CHRONOS |
| `base` | Prêmio USD-M frente ao Spot | CHRONOS |
| `mvrv` | MVRV | Arquivo local |
| `nupl` | NUPL | Arquivo local |
| `sopr` | SOPR | Arquivo local |
| `baleias` | Fluxo líquido de grandes endereços em BTC | Arquivo local |
| `exchanges` | Entradas menos saídas de corretoras em BTC | Arquivo local |
| `ativos` | Endereços ativos | Arquivo local |
| `transacoes` | Transações confirmadas | Arquivo local |
| `mempool` | Transações pendentes | Pública ou local |
| `vbytes` | Tamanho da fila em vbytes | Pública ou local |
| `taxa_rede` | Taxa média da fila em sat/vB | Pública ou local |
| `hashrate` | Hashrate em EH/s | Arquivo local |
| `livro` | Assimetria de 5 níveis | CHRONOS |
| `agressao` | Desequilíbrio do volume agressor | CHRONOS |
| `ritmo` | Volume em BTC por segundo | CHRONOS |

## CERBEROS na R121

O motor procura `/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R8-COGNITION/treinamento/fundacao/foundation_r8.pt`. O SHA-256 esperado é `2edcc73ea8530573304c60e88d2552a71f13e711a0723ea2bc47d54574ec4c56`. A campanha `teste` exige essa fundação por padrão. A opção explícita `--cerberos auto` permite prosseguir sem o CERBEROS se a R8 estiver ausente. A opção `--cerberos nao` desliga o assessor. Um arquivo presente com assinatura divergente falha na verificação.

| Rede | Parâmetros treináveis no conjunto |
|---|---:|
| HERMES, MEDUZA, METIS, DAEDALUS e CHAOS | 36.500.000 |
| G1 Medium, rede de instrumentos | 271.235 |
| G2 Medium Warm, rede de instrumentos | 271.235 |
| G3 regime_real 11091, 11092 e 11093 | 3 × 279.427 |
| **Total compartilhado** | **37.880.751** |

As redes vêm da missão R109. O G3 do CERBEROS e o CHAOS de mercado têm funções diferentes. O roteador começa com pesos de 10%, 60% e 30% para as famílias G1, G2 e G3 e aprende com seus erros. Os especialistas recebem descrições das regressões sobre momento, desequilíbrio do fluxo e volatilidade. O alvo é o ganho preditivo de quatro instrumentos matemáticos em desfechos posteriores de simulações PAPER, levando em conta os retornos após custos. Cada instrumento treina a primeira saída, que estima esse ganho. Os demais canais de saída não têm supervisão direta. A seleção financeira ainda exige o teste da hipótese. Um erro menor pode resultar na mesma decisão.

### Treino, comparação e proteção

1. A cada seis ciclos o motor organiza até 48 observações com início e direção distintos por mercado. Um contexto exige no mínimo 12. As previsões de originais e cópias são registradas sobre os mesmos dados.
2. A avaliação exige quatro experimentos com inícios distintos posteriores à previsão, já revistos e encerrados. Um contexto sem exemplos suficientes não produz rótulo. O treinamento usa de dois a dez grupos anteriores. A validação usa até três grupos recentes. Todos os resultados de treino precisam ter sido publicados antes da janela de validação. Após uma tentativa, só entram novas janelas na validação seguinte.
3. O otimizador ajusta uma cópia por especialista, com taxa 0,002, norma máxima do gradiente 0,25 e deslocamento máximo de 0,000501 por passo. O limite acumulado em relação à origem é 0,02 na norma L2. Um candidato não finito ou sem melhora no erro absoluto de validação é descartado.
4. A prova de retenção usa 16 problemas de regressão sintéticos com quatro instrumentos em cada um, com amostras distintas de ajuste e verificação. O erro médio não pode ultrapassar o original em mais de 0,002. Uma segunda série de 64 casos com outra semente é usada apenas após o fechamento. São sondas específicas de matemática, com cobertura parcial das habilidades da missão antiga.
5. O Oráculo grava previsões, provas, recomendações, tentativas, recusas e impressões digitais dos pesos. A auditoria reconstrói as escolhas, o treino e os contrastes a partir dos registros da sessão. Uma recusa preserva a última versão aceita. Não existe uma cota mínima de aceites. Para a hora completa com CERBEROS, cada especialista precisa ter recebido pelo menos uma tentativa.
6. Os pesos aceitos ficam em `instrumentos117.pt` na pasta de uma campanha completa com a NVIDIA. A próxima execução aprovada do mesmo perfil confere origem, datas, versão, hashes, forma e retenção antes de reutilizar os pesos. Os arquivos originais distribuídos permanecem íntegros. A cópia inicial da sessão que retomou o aprendizado fica em `inicio117.pt`. Os arquivos de pesos ficam fora do ZIP de resultados. Preserve as pastas do SSD. Os ajustes privados de 63.985 parâmetros por autora e a memória imediata do roteador recomeçam a cada sessão, como na R116.

### Ler o resultado

No painel, abra **Trilha científica** e procure **CERBEROS · pesos dos instrumentos**. Cada par mostra passos aceitos e tentados. A primeira parte da campanha pode permanecer em 0/0 enquanto o motor reúne os dados. O piloto de quatro minutos testa integração, sem exigir uma atualização.

- `ciencia115.cerberos.treino117` no relatório mostra parâmetros, hashes, tentativas, aceites e erros de previsão de originais e cópias. Use `audit.cerberos117.retencao_externa` para conferir o teste matemático separado.
- `contribuicao117` compara contraprovas de laboratório com a decisão dos originais, com a regra anterior e com o mesmo conjunto sem cada família e sem cada G3 individualmente. Todos os cenários preservam a correção privada e a entrada disponível, incluindo horário, latência, livro e taxas. A remoção de uma família redistribui a ponderação entre as restantes. Na remoção de um G3 é recalculada a média dos outros dois.
- O campo `delta` é o líquido do conjunto adaptado menos o da alternativa. Um delta positivo pode significar uma perda menor. Verifique `lucro_superior`, `diferentes` e o número de pares. O arquivo `contrastes117.json` traz os valores individuais. Janelas incompletas e casos sem execução comparável ficam fora. Esses valores são simulações independentes condicionadas aos retestes realizados. Não somar as contribuições, nem adicioná-las ao saldo da carteira. O desempenho da carteira curta está em `markets`.

## Aprendizado e mérito

- HERMES, MEDUZA, METIS, DAEDALUS e CHAOS compartilham 36,5 milhões de parâmetros treináveis. O treinamento ocorre em cópias. A cada dez ciclos o motor verifica se existem amostras suficientes. O ajuste usa experiências revisadas e a validação usa um grupo cronologicamente posterior, já encerrado. Os passos têm limite de norma e só ficam se melhorarem o objetivo de validação da rede. Objetivos auxiliares podem melhorar com a carteira ainda perdendo. A avaliação financeira exige dados novos.
- O campo networks.trained_on_live descreve a origem dos pesos distribuídos. Confira online_training e ciencia115.treino para os parâmetros da execução, hashes, tentativas e aceitações. A auditoria verifica o encadeamento e os grupos de treino e validação. Os pesos anteriores ficam intactos.
- Cada perda liquidada e revisada recebe diagnóstico. O plano tenta variar um fator em outra janela, preservando a regra anterior como controle. Um plano pode vencer após 14 ciclos, ser substituído ou ficar sem sinal. As próprias contraprovas não geram uma fila infinita. As formigas podem testar evidências dos pais.
- A reserva evita testes simultâneos idênticos com sinal. Duas perdas recentes em regime semelhante reduzem as cópias. Há exceções para investigar, explorar ou testar hipóteses rivais. O Oráculo verifica a cobertura das formigas ativas por ciclo e as pausas de funding. A cadeia local organiza evidências e recibos entre pares.
- Prêmios dependem de lucro realizado acima da máxima anterior. Atividade, descoberta, redução de prejuízo e abstenção não geram prêmio. Os resultados individuais ficam registrados para revisão. A exploração em laboratório continua livre de risco para o saldo.
- Sondas limitadas movimentam saldo PAPER. A liberação regular exige ganhos de três autoras diferentes em janelas separadas da mesma regra e direção, além dos filtros de custo e histórico. A terceira verificação dirigida ocorre no laboratório. As saídas mantêm confirmação, prazos e proteção da R114. Nos testes de hipótese é possível variar a entrada, o lado, o prazo ou a saída normal.
- Depois de uma hora completa auditada com aplicação de resposta da API, o lançador publica um ponteiro de continuidade por perfil. A próxima campanha compatível confere versão, regras, datas, hashes e pesos. O arquivo pesos115.pt fica na pasta da sessão, fora do ZIP de resultados. O resumo local guarda até 8.192 evidências direcionais, com validade de 24 horas após publicação. A validade limita as evidências, não os pesos. As evidências anteriores não liberam carteira nem criam recibos de outra sessão. Preserve a pasta da última campanha de cada perfil.

## Ler os resultados

O terminal imprime o caminho do ZIP. Para aprovar a campanha inteira procure R121_PAPER_60MIN_OK. Se o terminal registrar erro após criar o ZIP, consulte o relatório antes de considerar a execução completa.

```bash
find /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R112-DADOS -maxdepth 1 -type f -name 'RESULTADOS_R121-*-60min.zip' -printf '%T@ %p\n' | sort -nr | head -n 1 | cut -d' ' -f2-
```

Em relatorio.json, markets soma sondas e uso regular. laboratorio aparece em separado. Spot e USD-M usam USDT. COIN-M usa BTC. A queda máxima realizada agrupa liquidações do mesmo quadro por mercado. A seção indicadores.laboratorio_por_motivo identifica os lucros e perdas dos cenários efetivamente testados fora da carteira. Propostas que sequer foram simuladas não entram nessa estimativa. A seção ciencia115.brier compara as previsões com a frequência suavizada por mercado. Valores menores indicam menor erro.

Em caso de interrupção após o fecho, use `bash executar_r121.sh recuperar --sessao "/caminho/da/pasta"`. O procedimento trabalha em nova pasta, sem novas consultas. Para retomar uma versão anterior, use o lançador da ACRE_R118, ACRE_R117_2, ACRE_R117_1, ACRE_R117, ACRE_R116, ACRE_R115 ou ACRE_R114. Execute apenas uma campanha por vez.
