# Colônia ACRE · R113

**Economia e Nemotron em simulação PAPER**  
Edição de 13 de dezembro de 2026. A R112 GENIUS continua disponível como controle. Não houve nova captura ao vivo, consumo de API externa ou negociação real durante o desenvolvimento.

## Instalação

O ZIP é completo. A cópia no SSD usa uma pasta nova e recusa sobreposição se encontrar uma versão diferente no destino. A base do projeto continua em /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040. O lançador usa o Python do ambiente R6 quando disponível. Na falta dele, tenta python3. A verificação exige Python compatível, NumPy e PyTorch com as dependências da R112. Descompacte o ZIP sem mover arquivos internos. O comando abaixo confere os arquivos, roda testes locais e instala. Ele não inicia uma campanha.

```bash
(
  set -euo pipefail
  temp="$(mktemp -d)"
  unzip -q "$HOME/Downloads/ACRE_R113.zip" -d "$temp"
  cd "$temp/ACRE_R113"
  bash executar_r113.sh check
  bash executar_r113.sh install
)
```

Aguarde R113_CHECK_OK e R113_INSTALADA. Execute os blocos seguintes somente depois de uma instalação bem-sucedida. Para voltar à versão anterior, use a pasta e o lançador originais. A recuperação de uma campanha antiga requer o mesmo motor que a produziu. Resultados ficam sob R112-DADOS, compartilhando o bloqueio de execução com a versão anterior. As pastas desta edição têm prefixo R113-.

## O que mudou na economia

Os créditos internos pagam o custo dos turnos e das consultas. O dinheiro de uma carteira PAPER é contabilizado separadamente, em USDT ou BTC. Não existe conversão em ativos reais.

- Pesquisar uma ideia, reproduzir uma prova, revisar o trabalho de uma colega ou obter uma contraprova mantém valor científico. Esses atos não transferem créditos. Os eventos merit guardam pontos e zero créditos no modo novo.
- O lucro de uma operação precisa ser líquido, realizado, verificado por duas colegas e elevar o saldo acima do máximo anterior da carteira. Recuperar parte de uma perda passada não basta. Uma sucessora herda os saldos, o máximo e eventuais congelamentos da vaga.
- Cada ponto-base de avanço sobre o capital inicial vale 0,1 crédito, com teto de 1 crédito por operação, limitado ao caixa da tesouraria. Essa escala inicial é experimental. Uma posição com valor residual, uma operação inválida ou sem prova nunca gera prêmio. Os cálculos de créditos usam inteiros em milionésimos.
- A ajudante só recebe parte do prêmio se uma mudança de família melhorar a alternativa da contratante sob condições comparáveis. O limite é o menor entre o preço acordado, 25% do prêmio e 25% do benefício convertido na mesma escala. O pagamento sai do prêmio e não cria créditos adicionais. A contribuição negativa pode render reputação por uma contraprova nova, sem transferência.
- A defesa exige um controle simultâneo que tenha fechado com perda maior. É preciso manter mercado, saldo de origem, início, orçamento, espera, duração e regra de entrada. Uma abstenção útil ou perda menor pode devolver até o custo do turno da proposta, com máximo de 0,025 crédito e teto proporcional à redução. Não há reembolso em cancelamentos, ausência de controle válido ou pausa de funding.
- A seleção ocorre dentro de cada mercado. Primeiro vêm as carteiras sem congelamento. Entre elas, o critério principal é o saldo líquido relativo ao capital inicial. Em empate entram proteção por oportunidade e reputação por turno. Ficar fora pode vencer uma carteira deficitária. Por isso, também é necessário acompanhar atividade e ganhos descartados.

O Oráculo registra liquidações em settlement, com prova, identificador da proposta, pico da carteira e valores em milionésimos. A auditoria refaz débitos, pagamentos, sucessão, contratos e saldo da tesouraria. No relatorio.json, consulte economia, mercados em markets e os detalhes individuais em economia.ativos. O valor lucro_autor está em créditos. O campo markets representa os saldos líquidos das operações na moeda de cada mercado.

## Como funcionam as consultas

O modo conjunto envia uma pergunta elegível por ciclo no máximo, quando há disponibilidade, e mantém apenas uma em andamento. O ensaio de uma hora tem 149 ciclos. O último ciclo não abre outra solicitação porque não haverá oportunidade para aplicar a resposta. Assim, 148 é a capacidade teórica da grade atual, sem meta de utilização. Pausas de funding, orçamento, tempo do serviço, fila e ausência de boas perguntas podem diminuir o total.

A campanha usa o modelo configurado nvidia/nemotron-3.5-super-vl-120b-a12b e solicita raciocínio estendido desligado. Preserva-se o intervalo mínimo de 15,01 segundos, o máximo de 2.500 tokens de saída e o orçamento interno de 5 milhões de tokens. Cada tentativa reserva recursos antes do envio. Se o serviço não fornecer um consumo confiável, a reserva fica comprometida. A cota e a cobrança efetivas dependem do provedor.

1. A seleção prioriza uma formiga com agenda livre. O motor confere idade, capital, projeto, mercado e condições de aplicação. Não repete automaticamente uma pergunta velha.
2. Falhas de comunicação consecutivas provocam pausas de 15, 30, 60, 120 ou 240 segundos. O motor respeita prazos maiores de Retry-After. Uma resposta do serviço reinicia a contagem de falhas consecutivas. HTTP 401, 402 e 403 suspendem as consultas da sessão e identificam o bloqueio. O restante da simulação pode concluir e preservar o relatório.
3. O processo consulta o trabalhador a cada 250 ms durante a espera entre ciclos. O prazo de resposta leva em conta a idade da observação. Uma resposta recusada gera uma indicação de formato para a pergunta seguinte, sem copiar o corpo bruto nem relaxar a validação. Nenhuma resposta vira código executável.
4. O relatório separa chamadas, erros de comunicação, respostas rejeitadas, válidas e aplicadas. Em indicadores.api.resultados, a análise distingue lucro superior ao controle, perda menor, abstenção que evitou perda, empate e piora. Uma proposta melhor que o controle ainda pode perder dinheiro.

## Comandos disponíveis

O comando de comparação usa gravações e um respondente simulado. A opção --referencia usa a segunda fita. O controle g84_controle mantém a economia e o teto anteriores. so_economia muda a economia e a seleção. so_nemotron altera a agenda de chamadas. conjunto combina as mudanças.

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/ACRE_R113
bash executar_r113.sh comparar --sem-quadro
bash executar_r113.sh comparar --referencia --bracos g84_controle,conjunto --sem-quadro
```

O comando de campanha abaixo é separado. Use-o apenas quando decidir iniciar o teste. Ele verifica a instalação, executa o piloto de quatro minutos com API simulada e depois solicita a chave no terminal se necessário. A hora de mercado público com 100 formigas e cinco redes consome cota real da NVIDIA. ATLAS V22, Anvil local em 18545, SSD montado, rede, 10 GiB livres, requests, web3 e websockets 15.0.1 continuam necessários. O painel local fica na porta 8062.

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/ACRE_R113
bash executar_r113.sh teste --porta 8062
```

Aguarde a auditoria e o ZIP do período de 60 minutos. A mensagem de término é R113_PAPER_60MIN_OK. Um arquivo de resultado de campanha parcial não garante cobertura da API. Se houver interrupção depois do recibo de fechamento, execute a recuperação numa cópia pelo comando abaixo.

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/ACRE_R113
read -r -p "Pasta da sessão R113 encerrada > " SESSAO
bash executar_r113.sh recuperar --sessao "$SESSAO"
```

## Resultados verificados antes da campanha

Foram seis replays de duas gravações já examinadas, cada uma com aproximadamente uma hora de mercado. Em cada replay, 100 cientistas trabalharam durante 149 ciclos usando a semente 42. O mesmo relógio de cada gravação foi aplicado a todas as configurações. São decisões novas, com latência normalizada e um respondente local determinístico. As trajetórias se separam depois das primeiras decisões. As gravações antecedem a liberação do acervo de literatura. A rotina sintética adicional conferiu o GENIUS com data posterior à liberação.

| Fita | Modo | Consultas | Aplicações | Operações | Positivas | Spot em USDT | USD-M em USDT | COIN-M em BTC |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 13/12 | R112 GENIUS | 96 | 76 | 3785 | 42 | -313,38 | -394,71 | -0,00762583 |
| 13/12 | Só economia | 96 | 75 | 3819 | 48 | -314,52 | -382,35 | -0,00775341 |
| 13/12 | Só agenda da API | 148 | 134 | 3863 | 42 | -326,66 | -395,59 | -0,00769343 |
| 13/12 | R113 | 148 | 133 | 3844 | 42 | -351,62 | -400,16 | -0,00737106 |
| 12/12 | R112 GENIUS | 96 | 80 | 3134 | 2 | -258,13 | -343,76 | -0,00597450 |
| 12/12 | R113 | 140 | 132 | 3118 | 3 | -307,88 | -337,55 | -0,00618381 |

Os saldos são acumulados nas carteiras PAPER de cada mercado. Ficar fora teria resultado zero. A combinação completa teve perda maior em quatro das seis comparações por mercado e período com a R112 GENIUS. Na fita de 13/12, só a nova agenda de perguntas piorou o saldo nos três mercados. Uma taxa de aplicação maior não significa maior lucratividade. A economia e a agenda podem alterar seleção, substituições e quais estratégias chegam a ser testadas.

| Fita | Modo | Padrões | Contratos concluídos | Com pagamento | Carteiras ativas congeladas | Pendências |
|---|---|---:|---:|---:|---:|---:|
| 13/12 | R112 GENIUS | 395 | 582 | 149 | 1 | 7 |
| 13/12 | Só economia | 393 | 554 | 0 | 1 | 9 |
| 13/12 | Só agenda da API | 403 | 523 | 147 | 0 | 9 |
| 13/12 | R113 | 416 | 531 | 0 | 0 | 7 |
| 12/12 | R112 GENIUS | 64 | 592 | 112 | 0 | 10 |
| 12/12 | R113 | 65 | 613 | 0 | 0 | 7 |

Na fita de 13/12 o prêmio por pesquisa e revisão caiu de 27,6875 créditos para zero. A R113 distribuiu 0,005495 crédito em dois prêmios por novos máximos, e devolveu 39,818526 créditos em 1.911 reembolsos. Na de 12/12, não houve novo máximo remunerado e foram devolvidos 31,980697 créditos em 1.524 reembolsos. Nenhuma ajudante preencheu os requisitos de participação nos prêmios nestes dois replays. É importante acompanhar se a nova regra desestimula colaboração. A economia fechou em 10 mil créditos por sessão, somando saldos ativos e tesouraria.

Na versão combinada, das 133 respostas simuladas aplicadas em 13/12, 74 levaram a operações encerradas e uma foi lucrativa. Nos 131 pares comparáveis houve 27 perdas evitadas, 14 reduzidas, 60 empates e 30 pioras. Em 12/12, das 132 respostas aplicadas, 66 levaram a operações encerradas e nenhuma foi lucrativa. Nos 131 pares houve 26 perdas evitadas, dez reduzidas, 67 empates e 28 pioras. Nenhum ganho com sinal simulado superou o respectivo controle em um par comparável. O serviço real ainda precisa ser avaliado.

Os 103 testes incluem respostas de formato incorreto, pausa solicitada pelo provedor, três falhas seguidas com retorno posterior, orçamento, autorização, pagamento único, sucessão, reembolso, recusa de créditos sem prova e detecção de relatório alterado. Na verificação sintética de 15 ciclos com as 84 referências, foram consultadas 31 fontes distintas. O arquivo de evidências registra o plano e os seis resumos auditados. A versão de distribuição revalidou os registros dos replays, inclusive o preço cobrado por consulta e os pagamentos. Não se testaram o SSD físico do usuário, o fork local com mercado vivo ou o serviço NVIDIA.

**Decisão de pesquisa.** Preservar a R112 GENIUS como controle. Usar a R113 para testar a mudança de incentivos e comunicação em PAPER. Os dados ainda não sustentam ganho de rentabilidade, nem queda de rejeições reais.
