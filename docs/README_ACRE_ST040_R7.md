# ATHENA R7 — AGORA FULL ECONOMY / CINEMATIC

**Candidata de integração, não certificação de todos os módulos históricos.**
Parte das fontes originais ATHENA R6 METIS e das fórmulas AGORA V2/V3. Não é o piloto `agora_v3_live.py` ligado à visualização. O motor que executa é `acre_st040_athena.py`, com o argumento `--agora-full`. Todas as versões antigas permanecem separadas.

## Instalação no Ubuntu

Baixe `ACRE_ST040_R7_AGORA_CINEMATIC.zip` no diretório Downloads habitual. Não sobrescreva R6 nem V3. O R7 usa o ambiente virtual e a fundação pré-treinada já existentes em R6, lendo-os sem modificar esses arquivos. Nenhuma dependência nova será instalada automaticamente. Exige NEAT 1.1.0, PyTorch, NumPy e MessagePack. Nenhuma chave é salva no ZIP ou passada como argumento. Confira a identidade física do SSD com `findmnt` antes de executar.

```bash
(
  set -euo pipefail
  SSD=/mnt/sherlock-ssd
  mountpoint -q "$SSD"
  test "$(realpath "$SSD")" = "$SSD"
  test "$(stat -c %d "$SSD")" != "$(stat -c %d /)"
  cd "$SSD/ChainArtex-Cognition/ACRE-ST-040"
  test "$(pwd -P)" = "$SSD/ChainArtex-Cognition/ACRE-ST-040"
  test "$(stat -c %d .)" = "$(stat -c %d "$SSD")"
  mkdir R7-AGORA
  cd R7-AGORA
  unzip -q "$(xdg-user-dir DOWNLOAD)/ACRE_ST040_R7_AGORA_CINEMATIC.zip"
  bash executar_r7.sh check
)
```

**Não inicie uma hora sem pré-validação:**

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R7-AGORA
bash executar_r7.sh preflight
```

Abra `http://127.0.0.1:8053/` durante a pré-validação. Verifique o renderizador 3D, o pregão, o tesouro e a fila por agente. A indicação `2D isométrico` não equivale a 3D aprovado. `?view=2d` permite usar o fallback. Espere `RESULTADO:` e `Painel final aberto; Ctrl+C para sair.` Só então pressione Ctrl+C para fechar a visualização e permitir que o launcher audite o relatório e grave `PRÉ-VALIDAÇÃO LOCAL APROVADA`. Se interromper antes ou faltar NEAT, treino privado, cruzamento, API fixture, propagação, SYNERGY ou auditoria, o gate não será aprovado. Não contorne o gate. O teste curto usa dados sintéticos e respostas artificiais identificadas, com seleção acelerada. Não consome Nemotron. Se falhar, envie o resumo/traceback (sem chave). A validação do renderizador 3D deve ser feita no navegador do usuário: não é atestada automaticamente pelo gate.

Se os controles passarem e o escopo descrito abaixo for aceitável, a campanha científica com o motor principal e economia D é:

```bash
bash executar_r7.sh live
```

O launcher valida novamente hashes, fundação, dependências e relatório da pré-validação. O painel permanece no mesmo endereço 8053. Ao final, aguarde `RESULTADO:` e feche o viewer com Ctrl+C. O relatório resumido está em:

```bash
find runs -name acre_st040_athena_resumo.zip -print
```

Os pesos, manifestos neurais, resultados, temporários e caches do launcher ficam no Sherlock. O ZIP de resumo omite os pesos, mas conserva o relatório, a auditoria, o ledger, a telemetria e os eventos. A chave pode ser fornecida por prompt oculto ou variável `NVIDIA_API_KEY`. O launcher não roda mais de uma campanha por vez. Não chama API durante `check`/`preflight`.

## Escopo e protocolo real

- Motor científico principal R6: NEAT, Darwin, TD/Q, reprodução biparental, memória MNEMOSYNE, SOPHIA, cooperação SYNERGY, HEPHAESTUS, GENIUS, METIS com cérebros privados e treino/transferência, Oracle, Gateway, ACRE-Lang, Prometheus, revisão e avaliação fora da amostra. O caminho histórico sem `--agora-full` permanece. Previsão prospectiva no modo live, sem garantia de feed disponível ou eventos liquidados durante uma hora. Preservados os checkpoints PoW de R6.
- AGORA R7: reutiliza `economia/market.py` e `economia/fiscal_v3.py` originais, com adaptadores nativos para o laboratório financeiro de R6. **Um único ledger em centésimos:** 10 fundadoras recebem 100 energias, tesouro 333,33. Nascimentos até 20 energias cada, financiados pelo fundo de gerações/tesouro. Aposentadoria devolve saldo ao tesouro e fecha conta fiscal. Custos computacionais, pagamentos a auxiliares, recompensas, leilão, escrow, devoluções, tributos e fundos usam o mesmo total de 1.333,33. Sem emissão por turno. A antiga reserva R6 de créditos científicos vira limite cumulativo de premiação, não outra carteira. O campo `credits.initial` histórico inclui entradas no nascimento; **não é a massa monetária**, que é `agora_r7.total`/`audit.agora_r7.total_cents`.
- Dez fundadoras, limite de 20 vivas (decisão de teste para permitir reprodução, não população fixa). Planejamento de 60 minutos com 48 de desenvolvimento e 12 reservados à avaliação; fechamento pode ultrapassar e limites de trabalho/extinção/interrupção podem reduzir a execução. Teto 2.400 ciclos, 256 simulações por ciclo, pausa visual 1,2 s por ciclo. A pausa não impõe trajetória de pesquisa. Mercado de 0–30 min até 4 RPM, 30–40 min até 1, 40–45 min sem novos envios, 45–47 min recuperação, último minuto de desenvolvimento para drenagem, sem novas consultas no holdout. Choques programados, não falhas reais da API. Relógio econômico inicia no primeiro ciclo, após preparação do motor; pequenas diferenças com relógio do orçamento são possíveis.
- Máximo 48 tentativas reais, pelo menos 15,5 s entre despachos do agendador, um worker. Nemotron modelo original `nvidia/nemotron-3.5-super-vl-120b-a12b`, thinking solicitado desativado. Sem fallback artificial em live. Oferta, coalizão, clearing e segundo preço calculados pelo `Market` original; respostas transportadas mas cientificamente inúteis podem custar energia. Falhas de transporte devolvem escrow. Compromissos/revelações locais vinculam propostas, lances e alocação; são registros auditáveis, não um protocolo resistente a operador malicioso. A auditoria recalcula lances/reserva/preço a partir dos insumos gravados e verifica os vínculos com o ledger. Não prova causalidade de todas as decisões.
- Tributação marginal sobre lucro líquido em períodos de 300 s, perdas compensáveis e mediana de abertura: 0%, 5%, 10%, 20%, 30%. Rateio 40% pesquisa, 30% gerações, 20% acesso, 10% emergência. Fechamento adiado enquanto houver escrow. Saldo insuficiente limita cobrança; sem dívida ou emissão. Recompensas por evidência do R6 com limites de liberação por minuto derivados de V3 (não reprodução exata da divisão proporcional em lote). Tetos de mérito e liquidez de referência 75% preservados conceitualmente; não forçam equilíbrio, e fundos sem destinatário podem ficar parados. A/B/C/D presentes no código, launcher usa D; quatro braços não foram reavaliados como campanha evolutiva pareada nesta versão.
- Portes funcionais: push automático de referências verificadas, métodos e recibos de evidência no motor principal sem forçar adoção da hipótese; prioridade de experimentos por entropia de contraexemplos observados (SOCRATES-inspired); recibos vinculados à evidência/validação nativa (PoK adaptado). **Não equivalem a executar a gramática de programas e os pesos específicos de PAIDEIA (PushBus/Meta/LOGOS/RL001) no domínio financeiro.** Não se fez essa transferência literal. A prova original do banco finito não foi transplantada. Isso é uma integração funcional com o R6 completo, não uma alegação de 100% de todos os componentes históricos. Não use o modo live como validação de uma unificação literal que não foi feita.

## Cinematic

Derivado de `cinematic_r6_source.html` com builders reproduzíveis `build_cinematic_v3.py` e `build_cinematic_r7.py`. Doze ambientes. Pregão AGORA com telões de cotação, oferta/demanda, livro de lances, vencedores, terminais e escrow; Tesouro com telões de liquidez/GINI, fundos vinculados, estações contábeis e auditoria. Os demais ambientes especializados de R6 foram mantidos; METIS e herança GENIUS são áreas de matemática e biblioteca, não novas salas independentes. Ticker e painéis vêm de dados do motor. A fila visual individual consome eventos reais, conserva o último destino quando não há nova atividade, agrupa eventos quando o motor é mais rápido que a animação e indica agrupamentos/perdas de histórico. O JSONL guarda todos os eventos registrados; a cena não promete mostrar cada um em tempo real. Nenhuma atividade foi inventada para preencher salas. Nem a física nem a animação condicionam o trabalho intelectual. Os ambientes sem trabalho registrado podem ficar vazios.

## Evidências reais desta construção

- 101 regressões: 99 aprovadas, 2 ignoradas por ausência de NEAT. Mais 2 testes fiscais próprios passaram (103 total, 101 aprovados, 2 ignorados). `validation_r7/regression.log`, `fiscal.log`.
- Ensaio integrado 60 ciclos, 10 fundadoras, 17 vivas finais; 29 nascimentos incluindo fundadoras, 19 biparentais, 794 deliberações, 202 propostas, 2.619 simulações contabilizadas pelo relatório. Fundação de teste com arquitetura de produção 1.065.829 parâmetros e treino sintético reduzido; 160 passos de gradiente (141 online, 19 herança), 10 nascimentos com dois professores. Uma chamada mock produtiva, 13 recibos de prova, 51 referências de política propagadas, 8 métodos, 325 referências de evidência, 6 escolhas informadas. Replay do ledger e leilão, auditorias de integridade R6, GENIUS e METIS aprovadas. 1.610 transações/eventos contábeis; saldo total 1.333,33. Liquidez final 24,81%, imposto zero. O cenário de aposentadoria acelerada devolveu boa parte das carteiras ao tesouro; não evidencia solução da liquidez e não é a campanha real. `validation_r7/fixture_summary.json` e `integration.log`. O script `fixture_r7.py` é para ambiente de desenvolvimento offline, não o launcher de produção (não execute fora de uma área de trabalho autorizada no Sherlock).
- 2.880 rotas em 12 ambientes e posições de até 20 cientistas, nenhuma falha geométrica; WASM e 2D com quadro real do fixture, ticker e fila sem erros JS. Chromium isolado bloqueou o acesso HTTP local e não criou contexto WebGL: testamos o HTML em navegador com injeção do quadro real e modo 2D. O 3D tem código e móveis dedicados, mas **não foi renderizado/validado aqui**. O servidor e a renderização WebGL requerem confirmação local. Não há garantia de desempenho no hardware do usuário. `validation_r7/ui.log` e `panel_2d.png`.
- Nenhuma consulta NVIDIA real, nenhuma fundação de produção do usuário ou NEAT testados aqui. O preflight Ubuntu verifica esses componentes locais usando transporte mock; uma hora live não foi executada. Não se promete inteligência superior, criatividade emergente nem arrecadação positiva. O piloto cancelado não foi reexecutado, nem seus dados locais recuperados.

## Proveniência

ZIP R6 original SHA256: `ea923ea2e9874dd29fbe679968fe0b5997742c373e0efb55654a0b0c923c490b`. ZIP AGORA V2 original SHA256: `9f2c40b3d0c1a845a468b133cb2738f83ca1c573586e2699c6ec61912078fe31`. Manifestos originais foram verificados antes das mudanças. `R6_ORIGINAL_SHA256SUMS`, `SHA256SUMS` e manifesto histórico em `reference_paideia` são proveniência, não verificadores dos arquivos alterados. `R7_SHA256SUMS` é o manifesto desta distribuição. Histórico e fontes originais nos pacotes prévios continuam válidos.
