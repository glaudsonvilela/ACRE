# ACRE-ST040 ATHENA R3 — SYNERGY

Versão isolada derivada do pacote R2 Gateway & Câmara de Revisão. Preserva fontes R4 originais, dados, painel Cinematic, Oracle, Mnemosyne, Gateway, matemática/DSL, Darwin, NEAT opcional e TD/replay. Não é operação financeira real, nem prova de inteligência geral.

## Instalação e campanha de uma hora

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition
source .venv/bin/activate
mkdir -p ACRE-ST-040/R3
unzip -n "$(xdg-user-dir DOWNLOAD)/ACRE_ST040_R3_SYNERGY.zip" -d ACRE-ST-040/R3
cd ACRE-ST-040/R3
bash preparar_st040.sh --neat
bash executar_st040.sh \
  --population 100 --max-population 200 --ticks 2400 --lab-slots 200 \
  --backtests-per-tick 1600 --project-turns 120 --career-turns 600 \
  --selection-every 60 --selection-min-turns 40 --career-jitter .2 \
  --credit-grant .04 --max-helpers 2 --synergy-pay .25 --synergy-lease 16 \
  --synergy-stall 12 --synergy-tasks 3 --synergy-min-credits 12 \
  --neat --api-calls 500 --token-budget 1500000 --rpm 12 --api-error-limit 3 \
  --review-share .30 --review-credit-pool 8000 --review-credit-reward .25 \
  --checkpoint 60 --publish-every 3 --visual-delay .04 --minutes 60 \
  --seed 42 --conditions full
```
Painel local http://127.0.0.1:8046. Chave NVIDIA por variável de ambiente ou prompt oculto. Sem API externa: `--api-calls 0`. Controle Synergy desligado: `--max-helpers 0`. Uma auxiliar: `--max-helpers 1`. Não equiparar tetos de custo a custos efetivamente iguais; não comparar braços sequenciais como se todos tivessem uma hora quando o limite é global. `--keep-open` mantém o servidor, não pesquisa. `--minutes 60` é teto do laço principal; finalização/auditoria/compactação podem acrescentar tempo. Se atingir limite de tempo antes dos ticks planejados, a avaliação reservada final não é feita no runtime atual. Resultados em `runs/athena-r3-*/acre_st040_athena_resumo.zip` (diário JSONL bruto permanece no disco).

## SYNERGY
- Novas ações `delegate`, `assist`, `leave_team` no menu da política NEAT/TD. As antigas ações continuam disponíveis. Novos genomas são criados com dimensão de saída ampliada; não há migração de genomas de campanhas anteriores.
- Recrutamento só em projeto persistente sem solução ativa, após exposição mínima configurável, com saldo disponível e até dois convites/contratos simultâneos. Preferência por competência complementar demonstrada, com exploração estocástica; o destinatário pode ignorar, aceitar por escolha da ação de auxílio, recusar ou sair. Não há recrutamento aninhado nem participação em duas equipes; convites expiram. Nenhuma especialização é pré-atribuída.
- Contrato específico por projeto, âncora e objetivo, com prazo, valor máximo por contribuição e teto de tarefas. O auxiliar mantém agenda individual e escolhe um método de pesquisa (invenção, recombinação, LP, desafio) usando o próprio gene/NEAT/Q. Os cálculos usam o laboratório real e contam no mesmo orçamento global. Não há paralelismo físico de CPU garantido; são turnos científicos intercalados.
- Convite e referência de evidência usam `ACRE-Lang Native` (MessagePack/CRC), com hash de conteúdo. A política é adquirida por referência validada do Oracle. Resultado publicado conserva autoria da auxiliar e vínculo de equipe, e pode ser adquirido/avaliado no projeto da contratante. Contraexemplos ficam disponíveis. Revisores excluem autor, submitter e membros/convites associados ao projeto conforme metadados de conflito.
- Pagamento apenas por contribuição com simulação registrada e artefato/resultado identificável, inclusive resultado negativo, e não por convite ou opinião. Transferência limitada ao saldo e capacidade do destinatário; não há emissão pela contratação. Não é demonstração de utilidade marginal para todas as contribuições. Contrato encerra por conclusão de tarefas, prazo, projeto, retirada, recusa ou fim da campanha. Recursos/mérito anteriores continuam auditados.
- `skill_evidence`: perfis locais sem herança da cor. Taxonomia observacional fixa, classificação emergente: para cada categoria, taxa = evidências únicas/(exposições+4); mínimo 3 evidências na categoria dominante e margem de .06 sobre a segunda. Evidência de invenção: novidade útil local; matemática: novidade por método matemático ou simplificação; crítica: contraprova nova, reprodução/qualificação ou revisão concordante; ensino: ensino explícito reproduzido; coordenação: candidato delegado que passou a qualificação. Não são profissões obrigatórias nem métricas psicométricas. A reputação usa sinais registrados, não a cor como autorização.
- Cinematic: branco geral, azul criação, violeta matemática, coral crítica, verde ensino, dourado coordenação; insígnia indica atividade atual. Linhas douradas identificam contratos ativos, não fluxos de pacotes. Replay R4 permanece identificado. Sem dado de competência, o painel mostra branco e ausência de perfil no inspetor.

## Ajustes focalizados após a campanha longa R2
1. Carreira com variação individual configurável (padrão ±20%), sucessão de agente com mérito antes da aposentadoria quando há vaga e exposição mínima; nenhuma reposição garantida, extinção continua possível. Não demonstra melhora hereditária.
2. Prometheus: um pedido em voo antes do primeiro transporte bem-sucedido; erro sanitizado (HTTP/status/categoria) e circuito de interrupção após 3 erros consecutivos (401/403/404 imediatos). Uso desconhecido conserva a cobrança conservadora do teto, agora separado de tokens reportados; não é cobrança real do provedor. Não houve preflight real nesta sessão. Falha de R2 não teve causa externa confirmada.
3. Mérito imediato por revisão concordante reduzido de .12 a .03; .09 adicional somente para revisor de candidato promovido que posteriormente qualificou em desenvolvimento (uma vez; quando vivo). Crédito de revisão existente preservado, distinto do pagamento Synergy. Parâmetros de mérito não constituem garantia de equilíbrio evolutivo.
4. Campanha sugerida reduz grant de .15 para .04 para não saturar carteiras e permitir custo econômico; valor experimental, não prova de estabilidade. Demais limites principais preservados. Seleção de mérito, diversidade, common garden, analogia e testes inéditos continuam problemas científicos abertos.

## Validação
Passo 1: SHA256 fontes R2 e originais conferidos, Python compilado, scripts de instalação conferidos, JS analisado pelo Node. Passo 2: 50 testes, 49 aprovados e 1 pulado (NEAT não instalado). Inclui conservação, escopo, ausência de equipes nos controles, exclusividade, recusa, classificação (fixture explícita), independência da revisão, Gateway mock e circuito de erro mock. Passo 3: piloto offline integrado, 32 fundadoras, 100 ciclos, 37 vivas finais, seed 42, dados históricos + sintéticos, 3400 deliberações, 344 propostas, 182 convites, 159 aceites, 315 contribuições registradas, 1791 simulações de contribuição, 78,75 créditos transferidos, 2 projetos qualificados com candidato delegado. 55 mudanças de perfil, 30 generalistas e 7 críticas entre as vivas finais; nenhuma outra especialização se consolidou. Auditorias do runtime, Oracle e Synergy aprovadas. Uma semente, nenhum controle causal pareado de campanha longa, API/NEAT reais não exercitados. O HTML foi testado com quadro real do R3 em Chromium via set_content, importação JSON, modo 2D, WASM ativo, sem erros JS; WebGL 3D não validado neste ambiente, navegação file bloqueada, teste do servidor HTTP separado. O código de cenografia Three.js é preservado com adaptação de cor por instância e contratos. Validar 3D no Ubuntu. Não confundir teste de infraestrutura e ganho científico.
