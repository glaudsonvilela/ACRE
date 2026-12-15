# GENIUS · Colônia ACRE

## Guia das 84 referências

As 12 referências iniciais têm um índice de 449 páginas. As 72 novas fichas contêm sínteses em português e links para publicações, documentação técnica e material educacional. Esta edição foi incorporada em 13/12/2026 às 19h01 de Brasília. As páginas externas podem mudar. A assinatura de cada ficha cobre o texto local. Os textos externos completos permanecem com seus editores.

As perguntas, controles e critérios de refutação são propostas do ACRE. Uma consulta indica acesso à ficha. A aplicação de uma analogia de curto prazo em PAPER exige um registro separado. Nenhum resultado é promovido automaticamente. A contagem de páginas abrange somente o índice inicial.

| Seção | Identificadores |
|---|---|
| Swing trade e risco | G001 a G010 |
| Ordens e execução | G011 a G020 |
| Derivativos e hedge | G021 a G030 |
| Blockchain | G031 a G040 |
| Finanças descentralizadas | G041 a G050 |
| Método e comportamento | G051 a G060 |
| Análise on-chain | G061 a G070 |
| Day trade e balcão | G071 a G072 |
| Núcleo original | 12 identificadores arXiv |


## Swing trade e risco

### G001 · Swing trade em canais

Em um canal, o local de entrada depende das bordas observadas antes da decisão. Swing costuma atravessar pregões.

**Pergunta da colônia** — Comparar recuos na borda com rompimentos em janelas de 2, 5 e 10 dias.

**Dados necessários** — OHLCV diário, canais defasados e taxas.

**Como testar** — Comparar retorno líquido e pior excursão. Descartar se o efeito desaparecer nos meses seguintes.

**Limite** — Uma hora não cobre o horizonte. Uma borda redesenhada depois do sinal contamina o teste.

A ficha fica disponível para consulta e formulação de perguntas.

[What Is Swing Trading? - Fidelity](https://www.fidelity.com/learning-center/trading-investing/trading/swing-trading-setups) · material educacional · www.fidelity.com

### G002 · ATR e tamanho da oscilação

A amplitude verdadeira inclui a distância até o fechamento anterior. O ATR suaviza essa amplitude e mede escala sem determinar direção.

**Pergunta da colônia** — Uma saída ajustada pelo ATR reduz perdas extremas frente a um limite fixo?

**Dados necessários** — Máxima, mínima e fechamento diário anterior.

**Como testar** — Comparar perda média na cauda com risco inicial igual. Rejeitar se piorar o custo total.

**Limite** — Sem candles fechados, a medida muda. Um salto pode ultrapassar a saída simulada.

A ficha fica disponível para consulta e formulação de perguntas.

[What Is Average True Range? - Fidelity](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/atr) · material educacional · www.fidelity.com

### G003 · RSI e regimes de preço

O RSI compara ganhos e perdas suavizados. Numa tendência forte, valores extremos podem persistir.

**Pergunta da colônia** — A volta do RSI para dentro de uma faixa é mais informativa que o primeiro toque?

**Dados necessários** — Fechamentos diários e regime estimado só com o passado.

**Como testar** — Comparar retorno posterior por regime. Rejeitar se só funcionar com um limiar escolhido depois.

**Limite** — Resultados em tendência e congestão podem ter sinais opostos.

A ficha fica disponível para consulta e formulação de perguntas.

[What is RSI? - Relative Strength Index - Fidelity](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/RSI) · material educacional · www.fidelity.com

### G004 · Média exponencial e defasagem

A média exponencial dá maior peso às últimas observações. A resposta mais rápida também acompanha ruído.

**Pergunta da colônia** — Uma média curta confirma a inclinação de uma média lenta fora da amostra?

**Dados necessários** — Série de preços com aquecimento e frequências fixas.

**Como testar** — Comparar com a média simples pelo retorno após giro. Rejeitar se a vantagem se perder com custos.

**Limite** — Tempo de aquecimento altera a média. A analogia curta usa sinais de 1 e 5 quadros, sem calcular EMA.

**Filtro experimental em PAPER** — Concordância entre mudanças de preço em um e cinco quadros. É uma analogia de tendência, sem EMA diária.

[What Is EMA?- Exponential Moving Average - Fidelity](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/ema) · material educacional · www.fidelity.com

### G005 · Bandas de Bollinger

A largura das bandas acompanha a dispersão em torno de uma média móvel. Chegar à borda admite continuação ou reversão.

**Pergunta da colônia** — Depois de compressão, o rompimento supera uma operação de retorno à média?

**Dados necessários** — Candles completos e dispersão histórica defasada.

**Como testar** — Comparar retorno líquido nas mesmas datas. Descartar se depender de um único período.

**Limite** — A janela e o multiplicador precisam ser escolhidos antes do teste.

A ficha fica disponível para consulta e formulação de perguntas.

[What Are Bollinger Bands? - Fidelity](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/bollinger-bands) · material educacional · www.fidelity.com

### G006 · Volume num rompimento

O volume dá contexto a um rompimento. A mesma quantidade negociada pode incluir negócios iniciados em direções opostas.

**Pergunta da colônia** — O fluxo agressor tem o mesmo sinal do movimento curto e melhora a seleção de entradas?

**Dados necessários** — Negócios classificados por lado e cotações sincronizadas.

**Como testar** — Comparar o programa original com o filtro de concordância. Refutar se a melhora líquida não persistir.

**Limite** — O desequilíbrio por lado é uma aproximação local. Ele não mede o volume histórico de um rompimento.

**Filtro experimental em PAPER** — Concordância entre fluxo agressor e movimento de cinco quadros, quando há negócios observados.

[Trading Volume as a Market Indicator | Charles Schwab](https://www.schwab.com/learn/story/trading-volume-as-market-indicator) · material educacional · www.schwab.com

### G007 · Persistência temporal

O estudo examina como o retorno passado do próprio contrato se relaciona com retornos futuros em vários mercados.

**Pergunta da colônia** — O sinal persiste depois de ajustar volatilidade, rolagem e custos?

**Dados necessários** — Séries de futuros ajustadas e calendário de contratos.

**Como testar** — Comparar sinal defasado com exposição constante em janelas cronológicas. Refutar se ficar concentrado num contrato.

**Limite** — O horizonte publicado é muito maior que o de uma operação da R112.

A ficha fica disponível para consulta e formulação de perguntas.

[Time Series Momentum](https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum) · pesquisa · www.aqr.com

### G008 · Reversões violentas do momentum

Uma cesta que compra vencedores e vende perdedores pode sofrer quando os antigos perdedores se recuperam rapidamente.

**Pergunta da colônia** — Após quedas fortes, a cauda de perdas da cesta muda durante recuperações?

**Dados necessários** — Universo histórico sem viés de sobrevivência e retornos de mercado.

**Como testar** — Medir perda esperada nos piores dias por regime. Descartar se o efeito sumir com volatilidade igualada.

**Limite** — Uma estratégia transversal exige vários ativos e custos de venda a descoberto.

A ficha fica disponível para consulta e formulação de perguntas.

[Momentum Crashes](https://www.aqr.com/insights/research/journal-article/momentum-crashes) · pesquisa · www.aqr.com

### G009 · Dimensionamento por risco

A distância da saída e o valor monetário de cada variação determinam a perda planejada por contrato. Lotes impõem arredondamento.

**Pergunta da colônia** — Um limite monetário fixo reduz concentração de perdas entre regimes?

**Dados necessários** — Multiplicador do contrato, lote mínimo, cotação, risco e custos.

**Como testar** — Comparar perdas realizadas com o orçamento em cenários de salto. Rejeitar se houver estouros recorrentes.

**Limite** — Uma execução pior que a saída planejada pode elevar a perda.

A ficha fica disponível para consulta e formulação de perguntas.

[Proper Position Size - CME Group](https://www.cmegroup.com/education/courses/trade-and-risk-management/proper-position-size) · material educacional · www.cmegroup.com

### G010 · Stop, stop limitado e móvel

Um stop a mercado troca o controle de preço por prioridade de execução após o gatilho. Um limite pode deixar saldo aberto.

**Pergunta da colônia** — O limite economiza deslizamento suficiente para compensar a exposição residual?

**Dados necessários** — Gatilho da praça, caminho do preço e livro depois do acionamento.

**Como testar** — Comparar perda total com marcação do saldo aberto. Rejeitar se o atraso dominar a economia.

**Limite** — A regra de disparo varia entre praças e produtos.

A ficha fica disponível para consulta e formulação de perguntas.

[Stop, Stop-Limit, and Trailing Stop Orders – Investor Bulletin | Investor.gov](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins-15) · material educacional · www.investor.gov


## Ordens e execução

### G011 · Preço ou urgência na execução

Uma ordem a mercado pode consumir vários preços. Uma ordem limitada restringe o preço aceitável e pode executar só em parte.

**Pergunta da colônia** — Evitar entradas quando o spread supera a amplitude média curta melhora o resultado líquido?

**Dados necessários** — Melhor oferta de cada lado e mudanças recentes do preço médio.

**Como testar** — Comparar o programa com e sem filtro de spread. Rejeitar se o ganho perdido superar a economia.

**Limite** — A comparação local só filtra entradas. Uma fila de ordens limitadas exigiria outro simulador.

**Filtro experimental em PAPER** — Spread menor que a média curta das variações absolutas.

[Types of Orders | Investor.gov](https://www.investor.gov/introduction-investing/investing-basics/how-stock-markets-work/types-orders) · material educacional · www.investor.gov

### G012 · Prioridade preço e tempo

Na regra preço-tempo, o melhor preço vem primeiro e a chegada desempata no nível. A fila anterior interfere no preenchimento.

**Pergunta da colônia** — A espera na fila elimina a vantagem aparente das entradas passivas?

**Dados necessários** — Eventos por ordem, posição inicial, cancelamentos e negócios.

**Como testar** — Comparar taxa de preenchimento e preço posterior por idade na fila. Refutar se a idade não acrescentar informação.

**Limite** — Um livro agregado não revela a posição individual.

A ficha fica disponível para consulta e formulação de perguntas.

[Exchange Matching Engine - Coinbase Developer Documentation](https://docs.cdp.coinbase.com/exchange/concepts/matching-engine) · referência técnica · docs.cdp.coinbase.com

### G013 · Tarifas maker e taker

Uma ordem que cruza parte do livro e deixa o restante disponível pode ter parcelas com tarifas diferentes.

**Pergunta da colônia** — O movimento recente supera o spread somado às duas tarifas taker do modelo local?

**Dados necessários** — Tarifas do simulador, spread e variação em cinco quadros.

**Como testar** — Comparar PnL líquido e oportunidades perdidas ao exigir cobertura aproximada dos custos. Descartar se piorar o saldo.

**Limite** — A tabela comercial depende da praça. O filtro usa as tarifas já configuradas na R112.

**Filtro experimental em PAPER** — Movimento absoluto em cinco quadros acima do spread e de duas taxas taker locais.

[Exchange fees | Coinbase Help](https://help.coinbase.com/en/exchange/trading-and-funding/exchange-fees) · referência técnica · help.coinbase.com

### G014 · Validade de ordens

IOC permite preencher uma parte e cancelar o saldo. FOK exige preenchimento integral imediato. A validade altera a exposição final.

**Pergunta da colônia** — O risco de sobrar uma perna da operação justifica exigir execução integral?

**Dados necessários** — Regras da praça, lotes e ofertas na chegada de cada perna.

**Como testar** — Comparar exposição residual e custo de desistências. Rejeitar se a redução de risco custar mais que o limite definido.

**Limite** — As combinações permitidas dependem da plataforma.

A ficha fica disponível para consulta e formulação de perguntas.

[Create a new order - Coinbase Developer Documentation](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/orders/create-new-order) · referência técnica · docs.cdp.coinbase.com

### G015 · Integridade dos canais de mercado

Uma interrupção na recepção pode ocultar negócios. Identificadores e sinais periódicos ajudam a localizar lacunas.

**Pergunta da colônia** — Uma aparente quebra de fluxo coincide com perda de mensagens?

**Dados necessários** — Sequência de mensagens, canal, horários de recepção e histórico de negócios.

**Como testar** — Comparar o sinal antes e depois de reconciliar lacunas. Rejeitar se desaparecer após a correção.

**Limite** — A semântica da sequência varia por canal e corretora.

A ficha fica disponível para consulta e formulação de perguntas.

[Exchange WebSocket Channels - Coinbase Developer Documentation](https://docs.cdp.coinbase.com/exchange/websocket-feed/channels) · referência técnica · docs.cdp.coinbase.com

### G016 · Profundidade agregada

O topo informa o melhor preço. Níveis adicionais mostram a quantidade disponível mais longe dele, com agregação dependente do feed.

**Pergunta da colônia** — A profundidade bilateral até cinco níveis reduz entradas vulneráveis a impacto?

**Dados necessários** — Cinco ofertas de cada lado no instante da decisão.

**Como testar** — Comparar a razão entre o lado menor e o maior com meio, mantendo o mesmo programa. Descartar se não melhorar o líquido.

**Limite** — Quantidade visível pode ser cancelada. A soma por nível não revela a fila.

**Filtro experimental em PAPER** — Razão bilateral de quantidades nos cinco níveis de pelo menos 0,5 na decisão.

[Get product book - Coinbase Developer Documentation](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-book) · referência técnica · docs.cdp.coinbase.com

### G017 · Referência VWAP

VWAP pondera os preços pelo volume negociado. O preço obtido por uma execução pode se afastar da referência do intervalo.

**Pergunta da colônia** — Uma divisão por perfil histórico de volume reduz custo de implementação?

**Dados necessários** — Preço e volume de cada negócio, execução própria e preço de chegada.

**Como testar** — Comparar desvio do VWAP e custo de oportunidade do saldo. Rejeitar se só melhorar o primeiro.

**Limite** — Usar o volume futuro para escolher as parcelas introduz informação posterior.

A ficha fica disponível para consulta e formulação de perguntas.

[VWAP | Interactive Brokers | Documentation](https://www.interactivebrokers.com/docs/web-api/order-types/algos/ib/vwap) · referência técnica · www.interactivebrokers.com

### G018 · Referência TWAP

TWAP pondera preços por tempo. Distribuir a quantidade de modo uniforme expõe cada parcela à liquidez daquele intervalo.

**Pergunta da colônia** — Uma execução parcelada reduz impacto sem ampliar a perda por atraso?

**Dados necessários** — Cotações, horário de chegada, lotes, prazo e volume residual.

**Como testar** — Comparar custo total com execução imediata para o mesmo lote. Rejeitar em caso de piora na cauda.

**Limite** — O preço de referência não garante que todas as parcelas sejam preenchidas.

A ficha fica disponível para consulta e formulação de perguntas.

[TWAP | Interactive Brokers | Documentation](https://www.interactivebrokers.com/docs/tws-api/order-types/algorithmic-orders/ib-algorithms/twap) · referência técnica · www.interactivebrokers.com

### G019 · Liquidez e custo por tamanho

O mesmo spread pode esconder livros com capacidades diferentes. É preciso estimar quanto custa percorrer os níveis até atingir o lote.

**Pergunta da colônia** — O primeiro nível é estreito e há saldo bilateral além dele para absorver o lote simulado?

**Dados necessários** — Livro, especificação do contrato, orçamento e preço médio.

**Como testar** — Comparar custo por tamanho com o melhor preço e registrar faltas. Rejeitar se a profundidade adicional não reduzir insuficiências.

**Limite** — As ofertas podem mudar entre a decisão e a execução.

**Filtro experimental em PAPER** — Capacidade visível nos cinco níveis cobre o orçamento nos dois lados na decisão.

[CME Liquidity Tool - CME Group](https://www.cmegroup.com/liquiditytool) · material educacional · www.cmegroup.com

### G020 · Execução em mercado fragmentado

Quando a liquidez se distribui entre locais, a estratégia de execução desloca parte da decisão de tempo e preço para o usuário.

**Pergunta da colônia** — Um roteador conserva a vantagem do melhor preço depois de latência e rejeições?

**Dados necessários** — Livros simultâneos, timestamps, lotes, taxas e regras de cada praça.

**Como testar** — Comparar custo de implementação com uma praça fixa. Refutar se o ganho desaparecer com atrasos realistas.

**Limite** — O relatório trata de câmbio. Uma extensão para cripto depende de saldos nas duas praças.

A ficha fica disponível para consulta e formulação de perguntas.

[FX execution algorithms and market functioning](https://www.bis.org/publ/mktc13.htm) · pesquisa · www.bis.org


## Derivativos e hedge

### G021 · Diferença entre futuros e à vista

O preço futuro pode divergir do à vista. Manter as duas pernas exige financiamento e margem até o encerramento.

**Pergunta da colônia** — A distância relativa entre USD-M e spot supera a fricção observada na perna de derivativos?

**Dados necessários** — Preços sincronizados, spread, taxas de ambas as pernas e margem.

**Como testar** — Comparar operações com e sem filtro de diferença absoluta. Rejeitar se a seleção piorar após custos.

**Limite** — A R112 filtra uma perna de perpétuo. Isso não replica a arbitragem de contratos datados.

**Filtro experimental em PAPER** — Diferença absoluta USD-M versus spot acima do spread USD-M. Só uma perna.

[Crypto carry](https://www.bis.org/publ/work1087.htm) · pesquisa · www.bis.org

### G022 · Proteção de uma carteira de BTC

Um futuro permite alterar a exposição ao bitcoin sem vender o estoque à vista. O contrato e a carteira podem ter referências diferentes.

**Pergunta da colônia** — Qual fração de cobertura diminui o drawdown sem consumir a margem disponível?

**Dados necessários** — Estoque em BTC, multiplicador, vencimentos, marca e caixa.

**Como testar** — Comparar carteira sem hedge, parcial e integral por perda extrema, custo e falta de margem. Rejeitar coberturas inviáveis.

**Limite** — Contratos CME e perpétuos cripto têm convenções diferentes.

A ficha fica disponível para consulta e formulação de perguntas.

[Bitcoin Futures](https://www.cmegroup.com/markets/cryptocurrencies/bitcoin/bitcoin.html) · referência técnica · www.cmegroup.com

### G023 · Margem inicial e manutenção

A garantia necessária para abrir uma posição pode diferir do limite que exige recomposição durante a operação.

**Pergunta da colônia** — Um choque simultâneo de volatilidade e margem força encerramento antes da recuperação?

**Dados necessários** — Regras históricas, caixa, marca e cenários de choque.

**Como testar** — Comparar frequência de caixa insuficiente com a exposição reduzida. Refutar se a reserva não proteger na cauda.

**Limite** — A margem pode mudar. É preciso conferir o contrato e a praça.

A ficha fica disponível para consulta e formulação de perguntas.

[Margin: Know What's Needed - CME Group](https://www.cmegroup.com/education/courses/introduction-to-futures/margin-know-what-is-needed) · material educacional · www.cmegroup.com

### G024 · Ajuste diário e caixa

O preço de ajuste transfere o resultado diário para o caixa de futuros. Uma proteção útil no vencimento pode consumir liquidez antes dele.

**Pergunta da colônia** — A pior necessidade de caixa intermediária supera o capital reservado?

**Dados necessários** — Preços de ajuste, multiplicador, posição e caixa diário.

**Como testar** — Medir o maior déficit antes do vencimento. Rejeitar o plano se exigir financiamento indisponível.

**Limite** — A convenção de ajuste diário é específica do produto.

A ficha fica disponível para consulta e formulação de perguntas.

[Mark-to-Market - CME Group](https://www.cmegroup.com/education/courses/introduction-to-futures/mark-to-market) · material educacional · www.cmegroup.com

### G025 · Curva a termo e rolagem

A estrutura a termo compara preços de vários vencimentos. A exposição pode mudar de custo quando um contrato é substituído pelo seguinte.

**Pergunta da colônia** — A inclinação da curva explica o custo da rolagem programada?

**Dados necessários** — Cadeia de vencimentos, spot e cotações executáveis na data de troca.

**Como testar** — Comparar rolagens em datas pré-fixadas. Refutar se a curva não explicar o custo fora da amostra.

**Limite** — O exemplo de mercadorias físicas não se transfere integralmente aos perpétuos.

A ficha fica disponível para consulta e formulação de perguntas.

[What is Contango and Backwardation - CME Group](https://www.cmegroup.com/education/courses/introduction-to-ferrous-metals/what-is-contango-and-backwardation) · material educacional · www.cmegroup.com

### G026 · Funding nos perpétuos

O sinal da taxa indica o sentido do pagamento entre posições compradas e vendidas, conforme a regra da bolsa.

**Pergunta da colônia** — Evitar a direção pagadora durante períodos de taxa desfavorável reduz perdas líquidas?

**Dados necessários** — Taxa conhecida no instante, direção proposta, marcas e cronograma de pagamento.

**Como testar** — Comparar programa com e sem filtro de sinal da taxa. Rejeitar se lucros descartados superarem a economia.

**Limite** — A taxa observada pode mudar antes da liquidação. A fórmula da Deribit é específica da praça.

**Filtro experimental em PAPER** — Conservar apenas sinais de direção não pagadora à taxa observada. Não estima o pagamento realizado.

[Funding Specifications – Deribit Support](https://support.deribit.com/hc/en-us/articles/31424939178397-Funding-Specifications) · referência técnica · support.deribit.com

### G027 · Futuros inversos

O valor de face pode ser expresso em dólares e o acerto em moeda digital. A conversão exige o multiplicador e os preços de entrada e saída.

**Pergunta da colônia** — Uma cobertura constante em contratos preserva o risco medido simultaneamente em dólares e em BTC?

**Dados necessários** — Preço, tamanho nominal, quantidade e saldo de margem em moeda.

**Como testar** — Recalcular o resultado nas duas unidades sob choques de preço. Descartar se a proteção depender da unidade escolhida.

**Limite** — A moeda da garantia também oscila.

A ficha fica disponível para consulta e formulação de perguntas.

[Inverse Futures – Deribit Support](https://support.deribit.com/hc/en-us/articles/31424938981533-Inverse-Futures) · referência técnica · support.deribit.com

### G028 · Opções de venda e proteção

Uma put comprada pode compensar parte da queda abaixo do preço de exercício. O prêmio reduz o resultado mesmo quando a proteção não é usada.

**Pergunta da colônia** — Uma put mensal melhora a cauda de perdas da carteira de BTC após prêmio e rolagem?

**Dados necessários** — Cadeia histórica de opções, exercício, vencimento, spread e prêmio.

**Como testar** — Comparar com posição descoberta e hedge em futuros pelo mesmo orçamento. Rejeitar se não reduzir a perda-alvo.

**Limite** — Datas, liquidez e ativo de referência precisam coincidir.

A ficha fica disponível para consulta e formulação de perguntas.

[Explaining Put Options (Short and Long) - CME Group](https://www.cmegroup.com/education/courses/introduction-to-options/explaining-put-options-short-and-long) · material educacional · www.cmegroup.com

### G029 · Gamma e rebalanceamento

Gamma descreve quanto o delta muda com o preço subjacente. Uma cobertura ajustada agora pode perder aderência após um deslocamento.

**Pergunta da colônia** — Rebalancear por desvio de delta controla risco com menos giro que um relógio fixo?

**Dados necessários** — Superfície de opções, delta, gamma, subjacente e custos de hedge.

**Como testar** — Comparar dispersão do erro de cobertura e custo total. Rejeitar se a economia elevar a perda de cauda.

**Limite** — Saltos e mudança da volatilidade implícita afetam sensibilidades locais.

A ficha fica disponível para consulta e formulação de perguntas.

[Options Gamma – The Greeks - CME Group](https://www.cmegroup.com/education/courses/option-greeks/options-gamma-the-greeks) · material educacional · www.cmegroup.com

### G030 · Volatilidade implícita do bitcoin

Preços de opções permitem construir uma medida de volatilidade implícita para um horizonte. O prêmio por risco pode afastá-la da variação futura.

**Pergunta da colônia** — O índice melhora a previsão de volatilidade realizada frente a uma média defasada?

**Dados necessários** — Índice disponível à época, retorno de BTC e janela correspondente.

**Como testar** — Medir erro absoluto em datas de teste e nos extremos. Refutar se a referência simples empatar ou vencer.

**Limite** — Comparar horizontes e anualização iguais. Uma hora não mede a janela de um índice mensal.

A ficha fica disponível para consulta e formulação de perguntas.

[Bitcoin Volatility Indices - CME Group](https://www.cmegroup.com/markets/cryptocurrencies/volatility) · referência técnica · www.cmegroup.com


## Blockchain

### G031 · Consenso do Bitcoin

O Bitcoin encadeia blocos com prova de trabalho. A confiança na permanência de uma transação depende do crescimento da cadeia que a inclui.

**Pergunta da colônia** — Como a espera por confirmações altera a exposição de preço numa transferência entre praças?

**Dados necessários** — Hash, altura, confirmações e preços no envio e no crédito.

**Como testar** — Comparar distribuição do atraso e movimento adverso por política de crédito. Rejeitar se a vantagem sumir durante a espera.

**Limite** — A confirmação do bloco e a disponibilidade de saldo na corretora são etapas distintas.

A ficha fica disponível para consulta e formulação de perguntas.

[Bitcoin: A Peer-to-Peer Electronic Cash System](https://bitcoin.org/bitcoin.pdf) · pesquisa · bitcoin.org

### G032 · Entradas, saídas e troco

Entradas gastam saídas previamente criadas. Uma das novas saídas pode devolver troco ao próprio remetente e inflar o volume bruto.

**Pergunta da colônia** — Remover troco provável muda a associação entre volume transferido e fluxo de negociação?

**Dados necessários** — Grafo de UTXOs, heurísticas de troco e negócios sincronizados.

**Como testar** — Comparar três heurísticas com o volume bruto. Rejeitar se o resultado depender de uma única classificação.

**Limite** — A propriedade dos endereços é incerta.

A ficha fica disponível para consulta e formulação de perguntas.

[Transactions — Bitcoin](https://developer.bitcoin.org/devguide/transactions.html) · referência técnica · developer.bitcoin.org

### G033 · Bifurcações e reorganizações

Dois blocos concorrentes podem ocupar a mesma altura. Uma reorganização altera a história canônica e a série derivada de eventos.

**Pergunta da colônia** — Os sinais históricos mudam se o cálculo respeitar a cadeia vista em cada instante?

**Dados necessários** — Blocos por hash, parentes, hora de observação e histórico de reorganizações.

**Como testar** — Reprocessar versões contemporânea e final. Descartar resultados que só existam na versão revisada.

**Limite** — A altura sozinha não identifica o bloco.

A ficha fica disponível para consulta e formulação de perguntas.

[Block Chain — Bitcoin](https://developer.bitcoin.org/devguide/block_chain.html) · referência técnica · developer.bitcoin.org

### G034 · Crédito de pagamentos em BTC

Um pagamento transmitido pode aguardar inclusão e ainda depender da política de crédito do destinatário.

**Pergunta da colônia** — O intervalo entre transmissão e saldo disponível apaga diferenças de preço entre corretoras?

**Dados necessários** — Transmissão, primeira inclusão, crédito, cotação e tarifa de retirada.

**Como testar** — Calcular spread residual em cada etapa. Rejeitar a oportunidade se o lote perder margem antes do crédito.

**Limite** — O tempo médio esconde congestionamentos de cauda longa.

A ficha fica disponível para consulta e formulação de perguntas.

[Payment Processing — Bitcoin](https://developer.bitcoin.org/devguide/payment_processing.html) · referência técnica · developer.bitcoin.org

### G035 · Sequência de transações Ethereum

Uma conta envia transações com nonce sequencial. Uma pendência anterior pode atrasar a inclusão da ação seguinte.

**Pergunta da colônia** — O atraso entre sinal e inclusão cresce para contas com fila de nonces?

**Dados necessários** — Endereço, nonce, instante de envio, inclusão e substituições.

**Como testar** — Comparar espera mediana e percentil 95 com congestionamento pareado. Refutar se o efeito desaparecer.

**Limite** — Uma observação da mempool não cobre todo o fluxo privado.

A ficha fica disponível para consulta e formulação de perguntas.

[Transactions | ethereum.org](https://ethereum.org/en/developers/docs/transactions/) · referência técnica · ethereum.org

### G036 · Custo de gás em Ethereum

O custo de execução depende das unidades de gás usadas e do preço efetivo por unidade. Converter em moeda de conta exige uma cotação contemporânea.

**Pergunta da colônia** — O ganho aparente de uma troca cobre gás, tarifa do pool e transações revertidas?

**Dados necessários** — Recibo, gás efetivo, preço de ETH, saída líquida e tentativas falhas.

**Como testar** — Somar custos por tentativa, inclusive falhas. Rejeitar se o saldo total não superar a referência.

**Limite** — Uma estimativa antes da inclusão pode diferir do recibo.

A ficha fica disponível para consulta e formulação de perguntas.

[Ethereum gas and fees: technical overview | ethereum.org](https://ethereum.org/en/developers/docs/gas/) · referência técnica · ethereum.org

### G037 · Mercado de taxas EIP-1559

A taxa base se ajusta com o uso de gás do bloco anterior em relação ao alvo. O teto escolhido afeta a elegibilidade da transação.

**Pergunta da colônia** — Uma previsão de um bloco reduz atrasos frente a usar apenas a última taxa base?

**Dados necessários** — Cabeçalho pai, gás usado, limite, taxa base e gorjeta.

**Como testar** — Medir tempo de inclusão e custo mantendo o mesmo prazo. Rejeitar se a economia gerar mais atrasos que o tolerado.

**Limite** — O protocolo determina a taxa base. A competição pela inclusão continua variável.

A ficha fica disponível para consulta e formulação de perguntas.

[EIP-1559: Fee market change for ETH 1.0 chain](https://eips.ethereum.org/EIPS/eip-1559) · referência técnica · eips.ethereum.org

### G038 · Finalidade em Ethereum

A inclusão registra a operação em um bloco. A finalidade depende das votações de validadores sobre pontos de controle.

**Pergunta da colônia** — Quando uma operação depende de finalidade, o atraso altera a proteção de uma posição em outra praça?

**Dados necessários** — Blocos, checkpoints finalizados e horário de liberação do saldo.

**Como testar** — Comparar exposição até inclusão e até finalidade. Refutar se o hedge expirar antes de estar disponível.

**Limite** — A confirmação de uma L2 pode seguir outras regras.

A ficha fica disponível para consulta e formulação de perguntas.

[Proof-of-stake (PoS) | ethereum.org](https://ethereum.org/en/developers/docs/consensus-mechanisms/pos/) · referência técnica · ethereum.org

### G039 · Pontes e risco de liquidação

Uma ponte conecta representações de ativos em redes distintas. A espera e a confiança no mecanismo de validação dependem da rota.

**Pergunta da colônia** — Uma diferença entre redes persiste depois de custo, espera e risco de indisponibilidade?

**Dados necessários** — Contratos de origem e destino, prazo real, limites e cotações executáveis.

**Como testar** — Comparar transferência com saldos pré-posicionados e custo de capital. Rejeitar se o retorno depender de liquidação imediata.

**Limite** — Símbolos iguais podem representar contratos com riscos diferentes.

A ficha fica disponível para consulta e formulação de perguntas.

[Bridges | ethereum.org](https://ethereum.org/en/developers/docs/bridges/) · referência técnica · ethereum.org

### G040 · Valor extraível e ordenação

A posição de uma transação no bloco altera o estado disponível para sua execução. Parte da margem pode ser consumida pela competição por prioridade.

**Pergunta da colônia** — Quanto da diferença entre cotação e execução é compatível com mudanças do pool antes da inclusão?

**Dados necessários** — Estado do pool na cotação, recibos públicos, ordem no bloco e gás.

**Como testar** — Reconstituir o preço antes da própria troca. Descartar atribuição à ordenação quando o desvio permanecer inexplicado.

**Limite** — A ordem observada não revela a intenção dos demais participantes.

A ficha fica disponível para consulta e formulação de perguntas.

[Maximal extractable value (MEV) | ethereum.org](https://ethereum.org/en/developers/docs/mev/) · referência técnica · ethereum.org


## Finanças descentralizadas

### G041 · Pool de produto constante

Na curva de produto constante, a razão entre reservas define o preço marginal antes das taxas. Uma troca finita desloca esse preço.

**Pergunta da colônia** — Como a fração do estoque consumida pelo lote afeta o custo frente a um livro centralizado?

**Dados necessários** — Reservas imediatamente anteriores, tamanho, taxa do pool, gás e livro contemporâneo.

**Como testar** — Comparar saída efetiva para vários lotes fixados antes do teste. Rejeitar se o ganho desaparecer com impacto.

**Limite** — Tokens com regras especiais de transferência exigem modelagem própria.

A ficha fica disponível para consulta e formulação de perguntas.

[Uniswap v2 Core](https://uniswap.org/whitepaper.pdf) · referência técnica · uniswap.org

### G042 · Liquidez concentrada em intervalos

O provedor escolhe uma faixa de preço. Concentrar o capital altera a exposição aos dois ativos e a participação nas taxas quando o preço está dentro da faixa.

**Pergunta da colônia** — Uma faixa estreita compensa o custo de reposicionar e a mudança de inventário?

**Dados necessários** — Ticks, liquidez ativa, taxas, preços, gás e dois saldos.

**Como testar** — Comparar riqueza final com manter os tokens iniciais e com faixa larga. Rejeitar se o ganho líquido sumir.

**Limite** — A taxa anunciada do pool não representa retorno do provedor.

A ficha fica disponível para consulta e formulação de perguntas.

[Uniswap v3 Core](https://app.uniswap.org/whitepaper-v3.pdf) · referência técnica · app.uniswap.org

### G043 · Saída da faixa e inatividade

Fora do intervalo escolhido a posição fica composta por um único lado e deixa de receber taxas de novas trocas até voltar à região ativa.

**Pergunta da colônia** — O tempo fora da faixa explica mais a receita perdida que a escolha do nível de taxa?

**Dados necessários** — Caminho de ticks, posição, volume, taxas e preço de referência.

**Como testar** — Medir tempo ativo ponderado por volume e receita líquida por capital. Rejeitar se a relação não se repetir em outros pools.

**Limite** — Preço final sozinho não registra as travessias de faixa.

A ficha fica disponível para consulta e formulação de perguntas.

[Concentrated Liquidity | Uniswap Developers](https://docs.uniswap.org/concepts/protocol/concentrated-liquidity) · referência técnica · docs.uniswap.org

### G044 · Oráculo temporal de um pool

As observações acumulam ticks ao longo do tempo. A média de ticks representa uma média geométrica do preço sob a convenção do pool.

**Pergunta da colônia** — Uma janela maior reduz desvios transitórios sem atrasar demais a identificação de uma mudança?

**Dados necessários** — Observações com horário, ordem dos tokens, decimais e fonte externa.

**Como testar** — Comparar erro e atraso por janela. Rejeitar combinações que percam mudanças persistentes.

**Limite** — O histórico disponível no contrato limita o alcance. Inverter o par muda a unidade.

A ficha fica disponível para consulta e formulação de perguntas.

[Price Oracles | Uniswap Developers](https://docs.uniswap.org/concepts/protocol/oracle) · referência técnica · docs.uniswap.org

### G045 · Saúde de uma posição em Aave

O fator de saúde combina o valor da garantia ponderado pelo limite de liquidação e a dívida. Abaixo de um a posição fica sujeita à liquidação.

**Pergunta da colônia** — Que choque conjunto de preço e juros elimina a folga da posição?

**Dados necessários** — Garantias, dívida, limites ponderados e oráculos por bloco.

**Como testar** — Simular trajetórias de choque e medir tempo abaixo do limite. Rejeitar proteção que falhe antes do rebalanceamento.

**Limite** — Cruzar o limite não fixa a hora de execução de um liquidante.

A ficha fica disponível para consulta e formulação de perguntas.

[Health Factor & Liquidations | Aave](https://aave.com/help/borrowing/liquidations) · referência técnica · aave.com

### G046 · Custo variável do empréstimo

O tomador acumula juros e permanece exposto à variação do valor da garantia. A economia de um hedge depende do custo durante todo o período.

**Pergunta da colônia** — Financiar uma perna com dívida variável preserva a vantagem de carry?

**Dados necessários** — Histórico da dívida, juros, incentivos, preços e custo de encerrar.

**Como testar** — Comparar resultado após dívida com capital próprio em janelas iguais. Rejeitar se o ganho depender só de incentivos temporários.

**Limite** — A taxa de hoje não determina juros futuros.

A ficha fica disponível para consulta e formulação de perguntas.

[Borrow Tokens | Aave](https://aave.com/help/borrowing/borrow-tokens) · referência técnica · aave.com

### G047 · Atualidade do oráculo

Um feed publica observações em instantes discretos. O limite de desvio e o intervalo de atualização dependem do feed escolhido.

**Pergunta da colônia** — A defasagem entre referência e livro explica os sinais de arbitragem mais extremos?

**Dados necessários** — Rede, par, decimais, horário de atualização do feed e livro local.

**Como testar** — Comparar distribuição do desvio por idade do dado. Descartar oportunidades que somem com preços sincronizados.

**Limite** — Uma cotação de oráculo não constitui oferta executável.

A ficha fica disponível para consulta e formulação de perguntas.

[Chainlink Data Feeds | Chainlink Documentation](https://docs.chain.link/data-feeds) · referência técnica · docs.chain.link

### G048 · Estabilidade das stablecoins

Uma meta de paridade pode conviver com desvios no mercado secundário. A possibilidade de resgate varia entre instrumentos e usuários.

**Pergunta da colônia** — Uma perda de paridade muda o sinal de uma proteção medida em moeda estável?

**Dados necessários** — Cotação independente em dólar, liquidez, regras de resgate e saldos.

**Como testar** — Recalcular risco e PnL em dólar e em unidades do token. Descartar ganhos explicados só pela unidade de conta.

**Limite** — A R112 não deve tratar automaticamente USDT como cotação independente de USD.

A ficha fica disponível para consulta e formulação de perguntas.

[Will the real stablecoin please stand up?](https://www.bis.org/publ/bppdf/bispap141.htm) · pesquisa · www.bis.org

### G049 · Arbitragem e convergência de AMMs

Um modelo de mercado de produto constante relaciona a arbitragem com o alinhamento do preço do pool ao mercado externo sob certas hipóteses.

**Pergunta da colônia** — O desvio persiste mais quando o custo fixo de uma troca cresce?

**Dados necessários** — Reservas, taxas, gás, preço externo sincronizado e capacidade.

**Como testar** — Comparar tempo de convergência por custo relativo. Refutar se o efeito desaparecer com profundidade igualada.

**Limite** — A aproximação teórica depende de acesso e liquidez.

A ficha fica disponível para consulta e formulação de perguntas.

[(1911.03380) An analysis of Uniswap markets](https://arxiv.org/abs/1911.03380) · pesquisa · arxiv.org

### G050 · Liquidações e estabilidade em DeFi

Empréstimos com garantia admitem liquidação com incentivo. A venda do colateral pode coincidir com pressão de preço e pouca profundidade.

**Pergunta da colônia** — A profundidade se deteriora após grupos de liquidações mais do que em quedas semelhantes?

**Dados necessários** — Eventos de liquidação, desconto, volume, dívida e preços por bloco.

**Como testar** — Parear janelas por choque anterior e medir impacto incremental. Refutar se o controle explicar a queda.

**Limite** — Coocorrência com uma venda não estabelece causalidade.

A ficha fica disponível para consulta e formulação de perguntas.

[An Empirical Study of DeFi Liquidations: Incentives, Risks, and Instabilities](https://arxiv.org/abs/2106.06389) · pesquisa · arxiv.org


## Método e comportamento

### G051 · Sobreajuste do backtest

Ao selecionar a melhor de muitas variantes, o desempenho dentro da amostra pode refletir apenas uma busca extensa. O ranking fora dela revela instabilidade.

**Pergunta da colônia** — O vencedor em parte dos períodos cai abaixo da mediana nos demais?

**Dados necessários** — Matriz completa de retornos das variantes e blocos temporais.

**Como testar** — Calcular a frequência de inversão de ranking e comparar com validação cronológica. Rejeitar vencedores instáveis.

**Limite** — Amostras sobrepostas e poucos regimes limitam a precisão.

A ficha fica disponível para consulta e formulação de perguntas.

[The Probability of Backtest Overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf) · pesquisa · www.davidhbailey.com

### G052 · Testes múltiplos

Testar muitos fatores aumenta a chance de encontrar evidência aparente por acaso. As hipóteses podem compartilhar dados e dependências.

**Pergunta da colônia** — Quantas descobertas persistem após ajuste pelo número de famílias investigadas?

**Dados necessários** — Registro de todas as hipóteses, inclusive descartadas, e retornos alinhados.

**Como testar** — Comparar achados após controle de falsos positivos e em amostra reservada. Rejeitar os que falharem na réplica.

**Limite** — Cem agentes correlacionados não fornecem cem amostras independentes.

A ficha fica disponível para consulta e formulação de perguntas.

[… and the Cross-Section of Expected Returns | The Review of Financial Studies | Oxford Academic](https://academic.oup.com/rfs/article-abstract/29/1/5/1843824) · pesquisa · academic.oup.com

### G053 · Divisão cronológica com intervalo

Uma divisão temporal usa o passado para estimar e um trecho posterior para avaliar. Um intervalo entre ambos ajuda a separar rótulos sobrepostos.

**Pergunta da colônia** — O ganho se mantém ao separar os blocos pelo maior prazo de uma operação?

**Dados necessários** — Horários de decisão e liquidação, horizonte e séries com frequência conhecida.

**Como testar** — Comparar janelas progressivas com e sem separação. Refutar se a vantagem depender de sobreposição.

**Limite** — Um intervalo fixo por linhas pode falhar com quadros irregulares.

A ficha fica disponível para consulta e formulação de perguntas.

[TimeSeriesSplit — scikit-learn 1.9.1 documentation](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html) · referência técnica · scikit-learn.org

### G054 · Calibração de confiança

Uma previsão de probabilidade deve ser confrontada com a frequência observada. O erro quadrático de Brier também responde à capacidade de discriminar eventos.

**Pergunta da colônia** — Agentes que informam maior confiança erram menos em uma janela nova?

**Dados necessários** — Probabilidades anteriores ao resultado, rótulos e referência de frequência.

**Como testar** — Comparar Brier, tamanho dos grupos e curva de confiabilidade. Descartar se piorar fora da amostra.

**Limite** — Alta taxa de acerto por si só não comprova calibração.

A ficha fica disponível para consulta e formulação de perguntas.

[Probability calibration of classifiers — scikit-learn 1.10.0 documentation](https://scikit-learn.org/stable/auto_examples/calibration/plot_calibration.html) · referência técnica · scikit-learn.org

### G055 · Vazamento de informação

Ajustar uma transformação com dados do teste pode contaminar a avaliação antes mesmo de treinar o modelo.

**Pergunta da colônia** — Há diferença ao recalcular estatísticas e disponibilidade de documentos apenas com o passado?

**Dados necessários** — Tempos de publicação, observação, normalização e decisão.

**Como testar** — Reexecutar com os dados truncados em cada instante. Invalidar sinais que dependam de informação futura.

**Limite** — O horário de coleta pode ser posterior ao evento original.

A ficha fica disponível para consulta e formulação de perguntas.

[12. Common pitfalls and recommended practices — scikit-learn 1.9.1 documentation](https://scikit-learn.org/stable/common_pitfalls.html) · referência técnica · scikit-learn.org

### G056 · Giro e custos do investidor

Uma análise de contas de investidores individuais separa desempenho antes e depois dos custos e relaciona resultado à frequência de negociação.

**Pergunta da colônia** — Um bloqueio temporário de reentradas reduz custos sem descartar as melhores oportunidades?

**Dados necessários** — Ordens, duração, tarifas, posições e oportunidades não escolhidas.

**Como testar** — Comparar retorno bruto e líquido por faixa de giro. Rejeitar se a economia vier apenas de menor exposição.

**Limite** — Contas humanas e agentes com regras programadas têm incentivos diferentes.

A ficha fica disponível para consulta e formulação de perguntas.

[Trading Is Hazardous to Your Wealth](https://faculty.haas.berkeley.edu/odean/papers%20current%20versions/individual_investor_performance_final.pdf) · pesquisa · faculty.haas.berkeley.edu

### G057 · Efeito disposição nas saídas

O efeito disposição descreve a propensão a realizar ganhos e manter perdas. O teste exige contar também as oportunidades de vender não aproveitadas.

**Pergunta da colônia** — As formigas encerram posições lucrativas antes de perdas de risco e idade semelhantes?

**Dados necessários** — Preço de entrada, marcação por instante, ações possíveis e motivo de saída.

**Como testar** — Comparar frações realizadas em lucro e prejuízo por regime. Rejeitar se a assimetria for explicada por regras de saída.

**Limite** — Bloqueios de carteira podem impedir uma venda e imitar esse padrão.

A ficha fica disponível para consulta e formulação de perguntas.

[Are Investors Reluctant to Realize Their Losses?](https://faculty.haas.berkeley.edu/odean/Papers%20current%20versions/AreInvestorsReluctant.pdf) · pesquisa · faculty.haas.berkeley.edu

### G058 · Atenção e retorno em cripto

O trabalho examina fatores específicos de criptoativos, incluindo atenção e persistência temporal, em uma amostra histórica.

**Pergunta da colônia** — Uma medida de atenção já publicada melhora a previsão além do próprio retorno passado?

**Dados necessários** — Índice de atenção arquivado, preços e data real de publicação.

**Como testar** — Comparar erros futuros com um modelo só de preço. Rejeitar se o ganho depender de revisões posteriores.

**Limite** — Uma busca popular pode ser consequência da variação de preço.

A ficha fica disponível para consulta e formulação de perguntas.

[Risks and Returns of Cryptocurrency](https://www.nber.org/papers/w24877) · pesquisa · www.nber.org

### G059 · Qualidade do volume informado

O estudo examina padrões estatísticos de negócios para investigar volume potencialmente artificial em plataformas de criptoativos.

**Pergunta da colônia** — O volume continua informativo quando confirmado por profundidade e execução observada?

**Dados necessários** — Tamanho de negócios, livros e séries independentes entre praças.

**Como testar** — Repetir o teste excluindo janelas com divergência extrema. Refutar se a vantagem depender delas.

**Limite** — Uma anomalia estatística isolada não prova manipulação de uma praça.

A ficha fica disponível para consulta e formulação de perguntas.

[Crypto Wash Trading](https://www.nber.org/papers/w30783) · pesquisa · www.nber.org

### G060 · Fatores comuns em cripto

Uma carteira pode carregar exposição ao mercado, ao tamanho dos ativos e à força relativa. Parte do ganho pode vir dessas exposições comuns.

**Pergunta da colônia** — O resultado da estratégia persiste depois de descontar exposição a fatores?

**Dados necessários** — Universo de moedas disponível em cada data, capitalização e retornos.

**Como testar** — Comparar retorno residual após custos com carteiras equivalentes em janelas novas. Rejeitar se os fatores explicarem o prêmio.

**Limite** — Só BTC em três mercados não forma um universo transversal.

A ficha fica disponível para consulta e formulação de perguntas.

[Common Risk Factors in Cryptocurrency](https://www.nber.org/papers/w25882) · pesquisa · www.nber.org


## Análise on-chain

### G061 · MVRV e custo realizado

MVRV divide a capitalização de mercado pela realizada. A última usa uma referência de preço associada ao movimento das moedas.

**Pergunta da colônia** — A razão melhora a identificação de regimes frente a preço e volatilidade isolados?

**Dados necessários** — Capitalizações históricas disponíveis no instante e retornos posteriores.

**Como testar** — Comparar perdas de classificação em ciclos separados. Refutar se uma tendência simples explicar o mesmo.

**Limite** — Transferir para outra carteira própria pode alterar a base sem compra econômica.

A ficha fica disponível para consulta e formulação de perguntas.

[Market | Glassnode Docs](https://docs.glassnode.com/basic-api/endpoints/market) · referência técnica · docs.glassnode.com

### G062 · SOPR e gasto de moedas

SOPR compara o valor de saídas gastas ao preço do gasto com o valor na criação. A razão resume moedas movimentadas no período.

**Pergunta da colônia** — Mudanças na razão antecipam volatilidade após controlar o volume movimentado?

**Dados necessários** — Entradas gastas, preço de criação e gasto, idade e valor de cada saída.

**Como testar** — Comparar erro de previsão com e sem SOPR em janelas futuras. Descartar se depender de poucos grandes movimentos.

**Limite** — O gasto de uma saída não implica venda a outro participante.

A ficha fica disponível para consulta e formulação de perguntas.

[Indicators | Glassnode Docs](https://docs.glassnode.com/basic-api/endpoints/indicators) · referência técnica · docs.glassnode.com

### G063 · Fluxo líquido em corretoras

O fluxo líquido resulta das entradas menos saídas em endereços identificados como pertencentes a corretoras.

**Pergunta da colônia** — Fluxos líquidos atípicos precedem mudanças no desequilíbrio de negócios agressivos?

**Dados necessários** — Clusters datados, transferências, confirmações e volume por praça.

**Como testar** — Comparar dias semelhantes e inverter o sentido temporal como controle. Rejeitar se apenas o preço passado explicar os fluxos.

**Limite** — Movimentos internos de custódia podem parecer depósitos.

A ficha fica disponível para consulta e formulação de perguntas.

[Transactions | Glassnode Docs](https://docs.glassnode.com/basic-api/endpoints/transactions) · referência técnica · docs.glassnode.com

### G064 · Revisões nos rótulos de corretoras

Novas informações sobre endereços podem alterar séries históricas atribuídas a corretoras. A versão usada no teste importa.

**Pergunta da colônia** — Uma descoberta baseada em reservas persiste com a classificação conhecida no dia?

**Dados necessários** — Versões históricas dos rótulos e série de saldos por data de coleta.

**Como testar** — Comparar diferenças de sinal entre a versão contemporânea e a atual. Rejeitar ganhos que dependam da revisão.

**Limite** — A cobertura de endereços pode variar por corretora.

A ficha fica disponível para consulta e formulação de perguntas.

[Exchange Data: Transparency Notice | Glassnode Docs](https://docs.glassnode.com/further-information/exchange-data-transparency-notice) · referência técnica · docs.glassnode.com

### G065 · Métricas no instante de publicação

Versões preservadas no momento da publicação ajudam a reconstruir o conjunto de dados disponível na decisão original.

**Pergunta da colônia** — Qual a diferença de desempenho ao impor atraso real de publicação?

**Dados necessários** — Valor original, carimbo de recepção e versão revisada de cada ponto.

**Como testar** — Repetir a política com defasagem observada. Rejeitar se a margem sumir antes da disponibilidade.

**Limite** — Preservar um ponto de uma métrica não torna as outras séries imutáveis.

A ficha fica disponível para consulta e formulação de perguntas.

[Point-In-Time | Glassnode Docs](https://docs.glassnode.com/basic-api/endpoints/pit) · referência técnica · docs.glassnode.com

### G066 · Entidades e carteiras ativas

Uma entidade estimada pode agrupar vários endereços sob controle comum. Mudanças no agrupamento alteram a contagem de participantes.

**Pergunta da colônia** — A atividade agrupada explica volume futuro melhor que o número bruto de endereços?

**Dados necessários** — Versões dos clusters, endereços ativos, transferências e volume.

**Como testar** — Comparar erros em janelas cronológicas e dias de reorganização de custódia. Refutar se as diferenças forem frágeis.

**Limite** — Uma entidade estimada pode representar uma grande custodiante.

A ficha fica disponível para consulta e formulação de perguntas.

[Entities | Glassnode Docs](https://docs.glassnode.com/basic-api/endpoints/entities) · referência técnica · docs.glassnode.com

### G067 · Dificuldade de mineração

A dificuldade representa o trabalho relativo exigido pela rede. Estimar a taxa de hashes a partir de intervalos curtos entre blocos introduz ruído.

**Pergunta da colônia** — Como a escolha da janela altera a estabilidade da estimativa de atividade dos mineradores?

**Dados necessários** — Dificuldade por altura e tempos dos blocos observados.

**Como testar** — Comparar estimativas curtas e longas frente aos blocos posteriores. Descartar sinais dominados pelo ruído da janela.

**Limite** — A dificuldade muda em degraus e não mede vendas de mineradores.

A ficha fica disponível para consulta e formulação de perguntas.

[Mining | Glassnode Docs](https://docs.glassnode.com/basic-api/endpoints/mining) · referência técnica · docs.glassnode.com

### G068 · Coortes de idade da oferta

Separar saídas pela época de criação mostra que fração da oferta permaneceu sem movimento em cada coorte.

**Pergunta da colônia** — Movimentações de coortes antigas melhoram a previsão de fluxo além do volume total?

**Dados necessários** — Distribuição histórica por idade e valor, preços e entradas em corretoras.

**Como testar** — Comparar erro de previsão com e sem coortes. Rejeitar se a migração natural entre faixas explicar o efeito.

**Limite** — Carteiras perdidas e custódia de longo prazo podem parecer iguais.

A ficha fica disponível para consulta e formulação de perguntas.

[Supply | Glassnode Docs](https://docs.glassnode.com/basic-api/endpoints/supply) · referência técnica · docs.glassnode.com

### G069 · Saídas não gastas em lucro

A proporção de UTXOs em lucro conta saídas cujo preço de criação fica abaixo do preço atual. Cada saída conta uma vez.

**Pergunta da colônia** — O indicador muda materialmente ao ponderar saídas pelo valor em BTC?

**Dados necessários** — Preço de criação e valor de cada UTXO no bloco observado.

**Como testar** — Comparar proporção por contagem e por valor. Descartar interpretações que dependam só de saídas minúsculas.

**Limite** — Uma saída grande e muitas saídas pequenas podem pertencer ao mesmo dono.

A ficha fica disponível para consulta e formulação de perguntas.

[Blockchain | Glassnode Docs](https://docs.glassnode.com/basic-api/endpoints/blockchain) · referência técnica · docs.glassnode.com

### G070 · Endereços ativos e contratos

Uma série de endereços ativos pode incluir contratos. Diferenças de cobertura alteram a comparação de atividade entre redes.

**Pergunta da colônia** — Separar contratos e contas muda a relação entre atividade e demanda por gás?

**Dados necessários** — Endereços por bloco, tipo de conta, gás e horário de coleta.

**Como testar** — Comparar modelos com e sem contratos por rede. Rejeitar se a associação vier de um único aplicativo.

**Limite** — Um endereço não identifica uma pessoa.

A ficha fica disponível para consulta e formulação de perguntas.

[Addresses | Glassnode Docs](https://docs.glassnode.com/basic-api/endpoints/addresses) · referência técnica · docs.glassnode.com


## Day trade e balcão

### G071 · Day trade no mercado brasileiro

O estudo acompanha uma coorte de novos operadores de futuros no Brasil. Duração da atividade e resultado líquido precisam ser avaliados em conjunto.

**Pergunta da colônia** — A melhora média da colônia vem de evolução individual ou da saída de participantes com perdas?

**Dados necessários** — Resultados por indivíduo desde o nascimento, custos e desligamentos.

**Como testar** — Comparar todos os participantes com os sobreviventes e medir mudança dentro de cada indivíduo. Rejeitar se apenas a composição mudar.

**Limite** — A evidência brasileira descreve operadores humanos em outro mercado.

A ficha fica disponível para consulta e formulação de perguntas.

[Day Trading for a Living?](https://repec.eae.fea.usp.br/documentos/Chague_Losso_Giovannetti_47WP.pdf) · pesquisa · repec.eae.fea.usp.br

### G072 · Negociação de blocos por cotação

Uma mesa de balcão pode cotar um bloco para um tamanho específico. O preço deve ser comparado com a execução integral no livro para o mesmo volume.

**Pergunta da colônia** — Em quais tamanhos a cotação firme cobre a diferença de custo frente ao livro?

**Dados necessários** — Cotações firmes com validade, livro sincronizado, tamanho e termos de liquidação.

**Como testar** — Comparar valor líquido recebido e tempo até liquidação. Refutar se a diferença não sobreviver a prazos iguais.

**Limite** — Uma indicação sem compromisso de execução não é uma cotação firme.

A ficha fica disponível para consulta e formulação de perguntas.

[Introducing the Kraken OTC Desk | Kraken](https://support.kraken.com/in/articles/360021967711-introducing-the-kraken-otc-desk) · referência técnica · support.kraken.com

## Núcleo original

### 1011.6402v3 · The Price Impact of Order Book Events

Eventos no topo do livro alteram a pressão entre oferta e demanda. Fluxo de negócios e fluxo de ordens medem coisas diferentes.

**Hipótese local** — Segundos. Testar se o impacto condicional cai com a profundidade.

**Dados necessários** — OFI por evento, melhor compra e venda, tamanho, cancelamentos

**Como testar** — Estimar variação do preço médio em função de OFI dividido pela profundidade. Rejeitar se a relação desaparecer em janelas posteriores e níveis de liquidez pareados.

**Limite** — O fluxo executado da HF2 não reconstrói sozinho o OFI.

[Referência original](https://arxiv.org/abs/1011.6402v3) · 26 páginas

### 1512.03492v1 · Queue Imbalance as a One-Tick-Ahead Price Predictor in a Limit Order Book

A assimetria nas filas de compra e venda pode antecipar a direção da próxima mudança do preço médio.

**Hipótese local** — Um movimento do preço. Comparar com uma previsão neutra.

**Dados necessários** — quantidades no primeiro nível e sequência de mudanças

**Como testar** — I = (q_bid − q_ask) / (q_bid + q_ask) Refutar se a previsão calibrada não superar a base em dias independentes.

**Limite** — Um segundo de amostragem pode omitir diversos movimentos.

[Referência original](https://arxiv.org/abs/1512.03492v1) · 30 páginas

### 1808.03668v6 · DeepLOB: Deep Convolutional Neural Networks for Limit Order Books

O histórico de vários níveis do livro permite testar padrões espaciais e temporais.

**Hipótese local** — Vários eventos. Comparar modelo sequencial e referência linear.

**Dados necessários** — preços e volumes sincronizados por nível

**Como testar** — Medir acurácia balanceada e calibração por horizonte. Refutar transferência se o ganho não persistir em instrumentos excluídos do ajuste.

**Limite** — Separar janelas sobrepostas antes de avaliar.

[Referência original](https://arxiv.org/abs/1808.03668v6) · 12 páginas

### 1412.4503v3 · A Million Metaorder Analysis of Market Impact on the Bitcoin

Ordens agregadas podem provocar impacto não linear. A relação histórica não garante o mesmo efeito no livro atual.

**Hipótese local** — Durante a execução. Comparar resposta linear e raiz quadrada.

**Dados necessários** — volume negociado, volatilidade e identificação das ordens agregadas

**Como testar** — Comparar impacto normalizado com raiz da participação no volume. Refutar se o erro fora da amostra crescer frente ao controle linear.

**Limite** — O simulador independente não agrega a demanda das formigas.

[Referência original](https://arxiv.org/abs/1412.4503v3) · 18 páginas

### 2108.09750v1 · Fragmentation, Price Formation, and Cross-Impact in Bitcoin Markets

Testar se outro livro antecipa informação local depois de alinhar os horários de recepção.

**Hipótese local** — Subsegundos a segundos. Comparar sinais local e cruzado.

**Dados necessários** — eventos com relógios e origem, livros de várias praças

**Como testar** — Regredir retorno futuro em defasagens locais e externas causalmente disponíveis. Rejeitar vantagem se desaparecer ao atrasar o acesso externo ou incluir custos.

**Limite** — Produtos na mesma praça não equivalem a bolsas independentes.

[Referência original](https://arxiv.org/abs/2108.09750v1) · 62 páginas

### 2212.06888v7 · Fundamentals of Perpetual Futures

A diferença entre perpétuo e referência pode persistir. O financiamento e os custos condicionam a convergência.

**Hipótese local** — Ciclos de financiamento. Distinguir estado de mercado e pagamento.

**Dados necessários** — índice, marcação, preços comparáveis, taxa e horário confirmado

**Como testar** — Base relativa = preço do perpétuo / referência − 1. Refutar se a convergência líquida não se repetir após custos e financiamento realizado.

**Limite** — HF2 usa proteção de janela e não liquida funding exato.

[Referência original](https://arxiv.org/abs/2212.06888v7) · 109 páginas

### 1904.04912v3 · Enhancing Time Series Momentum Strategies Using Deep Neural Networks

A direção da tendência e o tamanho da posição podem ser aprendidos e examinados separadamente.

**Hipótese local** — Múltiplos períodos. Comparar regra fixa com normalização pelo risco.

**Dados necessários** — retornos anteriores, volatilidade, giro e custos

**Como testar** — Diferenciar sinal bruto de exposição limitada pela volatilidade passada. Rejeitar ganho se desaparecer com orçamento e giro equivalentes.

**Limite** — Não transportar o horizonte original para segundos sem validação.

[Referência original](https://arxiv.org/abs/1904.04912v3) · 21 páginas

### 1905.05023v1 · Avoiding Backtesting Overfitting by Covariance-Penalties: an empirical investigation of the ordinary and total least squares cases

Uma regra selecionada após muitas tentativas pode ter desempenho aparente otimista.

**Hipótese local** — Janelas independentes. Examinar a diferença entre ajuste e teste.

**Dados necessários** — registro de todas as variantes e partições temporais

**Como testar** — Otimismo = métrica de seleção − métrica no período reservado. Descartar uma promoção quando o ganho some na reserva ou depende de uma janela.

**Limite** — Várias formigas no mesmo quadro não são várias amostras independentes.

[Referência original](https://arxiv.org/abs/1905.05023v1) · 29 páginas

### 2407.16103v2 · Reinforcement Learning Pair Trading: A Dynamic Scaling approach

Separar a escolha do par da gestão de exposição e da decisão de saída.

**Hipótese local** — Janelas móveis. Comparar escala variável e exposição fixa.

**Dados necessários** — duas séries alinhadas, relação estimada no passado e custos por perna

**Como testar** — Desvio padronizado do diferencial com média e desvio causais. Refutar se o efeito sumir ao trocar o período ou impor execução assíncrona.

**Limite** — A carteira HF2 não simula duas pernas simultâneas da mesma cientista.

[Referência original](https://arxiv.org/abs/2407.16103v2) · 19 páginas

### 2208.06046v6 · Automated Market Making and Loss-Versus-Rebalancing

Separar o custo da seleção adversa do simples movimento do ativo e das taxas recebidas.

**Hipótese local** — Blocos e intervalos de atualização. Comparar com rebalanceamento equivalente.

**Dados necessários** — reservas, preço externo sincronizado, swaps, taxas e bloco

**Como testar** — Comparar riqueza de rebalanceamento com provisão de liquidez sem contar taxas duas vezes. Refutar ganho se desaparecer com a mesma exposição e custos de rebalanceamento.

**Limite** — Um fork revertido não contém uma série histórica de retornos de LP.

[Referência original](https://arxiv.org/abs/2208.06046v6) · 65 páginas

### 1105.3115v5 · Dealing with the Inventory Risk. A solution to the market making problem

A exposição acumulada influencia o custo de continuar cotando de ambos os lados.

**Hipótese local** — Horizonte finito. Comparar ajuste por estoque e cotação simétrica.

**Dados necessários** — fila, cancelamentos, execução passiva e estoque

**Como testar** — Monitorar dispersão do estoque e resultado líquido com limite de risco comum. Rejeitar melhora se depender de supor preenchimento integral sem fila.

**Limite** — HF2 não implementa prioridade de fila passiva.

[Referência original](https://arxiv.org/abs/1105.3115v5) · 36 páginas

### 1601.00991v3 · 101 Formulaic Alphas

Expressões diferentes podem ter comportamento equivalente. Classificar a novidade pela ação sob condições comuns.

**Hipótese local** — Dias na referência. Testar operadores em horizontes separados.

**Dados necessários** — histórico causal, volume, preços e dados transversais quando necessários

**Como testar** — Agrupar expressões pela sequência de decisões e pela correlação fora da amostra. Refutar originalidade se a alternativa for equivalente ao controle em todos os testes independentes.

**Limite** — Rank transversal exige universo de ativos. A fita BTC não basta.

[Referência original](https://arxiv.org/abs/1601.00991v3) · 22 páginas
