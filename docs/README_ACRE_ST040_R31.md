# ACRE-ST040 ATHENA R3.1 — Economia intelectual e Sala de Contratação

Revisão isolada do R3 SYNERGY. Não altera R3/R2/R1/R0. Preserva motores, dados, Gateway, duas revisoras independentes, Oracle, memória, DSL, PoW, Darwin, NEAT opcional, aprendizado e a cenografia Cinematic. Pesquisa financeira exclusivamente simulada.

## Instalação Ubuntu e campanha de uma hora

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition
source .venv/bin/activate
mkdir -p ACRE-ST-040/R3.1
unzip -n "$(xdg-user-dir DOWNLOAD)/ACRE_ST040_R31_ECONOMIA_SYNERGY.zip" -d ACRE-ST-040/R3.1
cd ACRE-ST-040/R3.1
bash preparar_st040.sh --neat
bash executar_st040.sh \
  --population 100 --max-population 200 --ticks 2400 --lab-slots 200 \
  --backtests-per-tick 1600 --project-turns 120 --career-turns 600 \
  --selection-every 60 --selection-min-turns 40 --career-jitter .2 \
  --credit-grant .04 --max-helpers 2 --synergy-pay .25 --synergy-lease 16 \
  --synergy-stall 12 --synergy-tasks 3 --synergy-min-credits 12 \
  --neat --api-calls 500 --token-budget 1500000 --rpm 12 --api-error-limit 3 \
  --review-share .30 --scientific-credit-pool 8000 --review-credit-reward .02 \
  --checkpoint 60 --publish-every 1 --visual-delay .04 --minutes 60 \
  --seed 42 --conditions full
```

Painel: http://127.0.0.1:8047. A chave NVIDIA é lida do ambiente ou prompt oculto. `--api-calls 0` executa offline. A duração de 60 min é teto da execução principal, não garantia de todos os ciclos nem do encerramento em exatos 60 min (finalização pode acrescentar tempo). A publicação a cada ciclo reduz perda de eventos visuais, mas pode custar desempenho. Não altera a lógica cognitiva. `--publish-every 3` é alternativa. Resultados `runs/athena-r31-*/acre_st040_athena_resumo.zip`; bruto JSONL permanece no SSD.

## Economia e especializações

- `athena_economy.py`: uma tesouraria científica finita para todas as categorias. `--scientific-credit-pool` é alias do antigo `--review-credit-pool`; não são duas reservas. `review_credits` mantém campos legados para auditoria, `economy` mostra pagamentos por categoria. Recompensas têm identidade explícita `(indivíduo, fonte, referência)` e não pagam duas vezes a mesma chave. Auditoria reconstitui saldos, mérito, valores e chaves; não reexecuta cada experimento. Pagamentos contratuais continuam transferências entre cientistas, separados da tesouraria. Subsídio periódico e custo de simulação continuam separados.
- A contribuição medida usa os critérios científicos existentes, com pesos e limites explícitos experimentais por tipo de evidência, não uma medida universal de inteligência. Valor `v=min(teto, ganho_bruto*fator)`, crédito `min(reserva, espaço_na_carteira,1.5*v)` e mérito `min(v,reserva_de_mérito,espaço_no_teto_de_mérito)`. A recompensa imediata da revisão tem teto adicional configurável. Uma concordância custa .025+4*.002=.033 créditos no padrão e pode pagar no máximo .01125; não é uma atividade automaticamente lucrativa. Bônus por impacto posterior de revisão permanece. Contraprova: teto de mérito .0875, uma vez por cientista/escopo/identidade semântica; simplificação conservadora: até .15; novidade útil: até .27; qualificação própria: até .45. Ensino com reprodução relevante ou derivação útil, coordenação de projeto qualificado também podem receber créditos. Avaliação de projeto por terceiro conserva autoria do inventor, com parcela maior para este. Nenhuma categoria recebe prêmio por simplesmente executar uma ação. Teste de ensino explícito é fixture; piloto final não observou ensino com efeito verificado. Não há garantia de estabilidade econômica ou distribuição igual.
- Prioridade da revisão depende de casos elegíveis: .23 + .075*min(1,n/16), em vez de .42. Continua decisão autônoma com NEAT/TD/exploração; `--review-share` é teto, não cota obrigatória. Prioridade de ensino .23, oportunidade de busca .25 quando elegível. Durante calibração, uma prioridade mais baixa (.17–.195) produziu só 34 pares e acúmulo de fila; foi abandonada. Uma segunda calibração de prioridade ajustada fechou 495 pares, mas ainda teve nove críticas finais; aperfeiçoamos o critério de competência, mantendo a revisão operacional. Não misturar os números desses ensaios com o piloto final.
- Competência: referência por categoria `p=(40*p_R3+e_outros)/(40+n_outros)`, limitada a [.005,.95] e com sucessos limitados às oportunidades. Para cada agente, `score=(min(e,n)-n*p)/sqrt(2+n*p*(1-p))`. Cor apenas com três evidências e três exposições, score >= .8 e margem >= .5. Os priors são taxas descritivas da calibração R3, não dificuldades universais; mentoria usa prior regularizado .05 pela amostra insuficiente. Os pares da campanha atual atualizam a referência, excluindo o próprio indivíduo. Nenhuma cota de profissões, nenhuma cor hereditária. Mudanças são registradas. Revisão concordante sozinha não caracteriza especialização; contam novo risco de segurança em candidato previamente avaliado (trajetória adicional), candidato recuperado que depois qualificou, reprodução relevante e contraprovas inéditas. Evidências de criação/matemática preservam autoria real, distinguem método de reprodução e excluem simples recebimento de proposta direta de IA; qualificação funcional distinta pode confirmar competência. O ensino registra remetente real em vez de presumir autor=mentor; impacto só em reprodução relevante/derivação útil. A referência e pesos continuam experimentais, não validação psicométrica. Uma ação pode produzir mais de uma evidência; o numerador da classificação fica limitado às oportunidades.

## Cinematic

Sala 09 — Contratação / SYNERGY, ao lado da área comum, com estações de convites, contratos, competências e mesas de reunião. Apenas eventos reais de convite, aceite e saída no ciclo exibido ativam a representação de contratação. Nenhum deslocamento interfere nas decisões. Em uma assistência que começa com aceite, a sala representa esse evento, embora também haja trabalho delegado no mesmo turno. Não forçamos presença física simultânea dos membros. Selecione uma equipe no seletor ou clique em um membro: são mostradas até duas conexões da equipe inteira; linhas dos demais contratos ficam ocultas. Identificadores `E<id da responsável> R/A/?`, dourado para ativos, cinza/dashed para convites, sem substituir as cores dos jalecos. Etiquetas não selecionadas têm supressão visual por colisão e limite 100; lista de equipes permanece disponível. Opções: vínculos da selecionada, só etiquetas, ocultar equipes. Mensagens científicas ficam desligadas por padrão, opção para somente a cientista selecionada. Roster clicável da equipe no inspetor e distribuição dos pagamentos de impacto por categoria. Replay histórico R4 identificado, sem equipe inventada. O movimento WASM e o Three.js são preservados; cenário continua ilustrativo.

## Três revisões e piloto final

1. Conferência do SHA256 do pacote R3 e dos membros, preservação dos arquivos originais, compilação Python, sintaxe shell e JS Node.
2. 56 testes automatizados: 55 passaram e um pulado (NEAT não instalado). Inclui novos testes de tesouraria, deduplicação, esgotamento, classificação, atribuição explícita de ensino, telemetria da contratação, integração das auditorias. API simulada nos testes de Gateway e erros, não API real.
3. Piloto offline pareado em configuração nominal com R3: 32 fundadoras, 100 ciclos, 37 vivas, seed 42, histórico e sintético. 3.400 deliberações, 354 propostas, 52 novidades úteis, 9 qualificações, 449 pares de revisão, 23 estratégias promovidas, 188 convites, 169 aceites, 360 contribuições e 3 projetos coletivos qualificados. Tesouraria: 19,55798 créditos distribuídos de 100; criação 11,05563, matemática 3,29086, crítica 4,67148, coordenação .54, ensino zero. Contratos transferiram 90 créditos entre indivíduos. Todas as 37 vivas finais generalistas; seis transições para criação, uma para crítica e duas para generalista (transições, não indivíduos únicos). Não afirmar que se consolidaram profissões. 26.423 eventos do runtime auditados, além de Oracle/PoW, revisão e tesouraria. Uma semente, vários parâmetros alterados, não estudo causal, não prova de inteligência ou lucratividade. Reservas reutilizadas.
4. Interface: quadro real de execução offline sintética de calibração anterior (contrato visual inalterado), 24 agentes, ciclo 33, 12 contratos ativos, 9 eventos de contratação, 10 equipes incluindo convites. Teste Chromium importando JSON, 2D com WASM, seleção sem linhas iniciais e exatamente dois vínculos na equipe selecionada, seleção de auxiliar mantém os vínculos da equipe, ocultação, etiquetas, sala e roster verificados, zero exceções JS. HTTP verificado na suíte Python; navegador bloqueou loopback; contexto WebGL indisponível. Não houve validação visual 3D real, FPS, NEAT nem API externa nesta sessão. Verificar no computador do usuário.

Evidências em `validacao/r31/`; resumo completo do piloto final distribuído separadamente. Não confundir os testes de infraestrutura e comparação exploratória com prova de evolução cognitiva. Próxima campanha de uma hora deve acompanhar recompensas, oportunidades, especializações por geração, backlog e profundidade, sem impor distribuição de cores.
