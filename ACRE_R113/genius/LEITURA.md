# GENIUS 84 na R113

A edição G84.1 mantém o índice de 449 páginas dos 12 artigos iniciais. As 72 fichas adicionais são sínteses locais em português com referência e link. Há artigos, manuais de protocolos, documentação de mercados e materiais de educação financeira. As páginas e os PDFs externos não são baixados em uma consulta. O arquivo CATALOGO.md apresenta os 84 registros para leitura humana.

## Como as formigas consultam

1. O motor continua a escolher a atividade literatura entre outras ações. Só há leitura se o relógio do mercado permitir. O primeiro índice é liberado em 13/12/2026 às 16h06 e as novas fichas em 13/12/2026 às 19h01min44s090, no horário de Brasília. As duas gravações originais são anteriores à liberação. A consulta manual usa a data civil enquanto a simulação confere o instante em milissegundos.
2. Quando uma formiga consulta, a associação do CHAOS ou o foco do HERMES define o assunto. As consultas alternam entre o índice antigo e as fichas novas com início determinado pelo identificador da formiga. A busca antiga varia o vocabulário. No grupo novo, uma de cada quatro escolhas por formiga explora outro conjunto de assuntos. A seleção é reproduzível e não consome o gerador aleatório do motor. O teste de alcance verifica os caminhos para as 84 fontes. Uma sessão individual pode alcançar apenas parte delas.
3. O índice original usa termos por página e projeção de 96 dimensões. A busca manual adicional pontua título, palavras-chave e texto da ficha. O idioma, os termos, a fonte e o identificador ajudam a localizar o item. O número de página é nulo nas fichas novas. O SHA-256 identifica o conteúdo local de cada ficha. Páginas externas podem mudar. Uma pontuação expressa correspondência com a consulta e não qualidade da evidência.
4. As 64 fichas de contexto deixam uma pergunta, dados necessários e limites no Oráculo em eventos research_note. O texto dessas perguntas vem da curadoria local. Os oito filtros G004, G006, G011, G013, G016, G019, G021 e G026 são analogias locais em PAPER. Eles usam dados já disponíveis no mercado. O motor limita a complexidade da expressão e pode recusar o agendamento. Se faltar o dado exigido, a ficha permanece como anotação. Não há treino de pesos, promoção de políticas ou importação de séries on-chain.
5. A auditoria reconstrói o tema, a ordem de consulta, a identidade da ficha e os filtros novos. A proposta sem o filtro do GENIUS é mantida como controle. A coleta de uma hipótese e a confirmação empírica são etapas diferentes.

## Como interpretar os resultados

No relatorio.json, o objeto biblioteca registra o total de consultas, o número de fontes distintas e, para cada referência, leituras, agendamentos e operações fechadas. O campo acervo descreve o tamanho instalado. O campo novas_distintas informa o uso efetivo. No objeto counts, g84_read conta acessos às novas fichas, g84_context conta anotações sem filtro, g84_missing indica condição de aplicação ausente, g84_scheduled conta filtros novos agendados e g84_closed registra operações encerradas com esses filtros. Contadores ausentes valem zero. Uma abstenção, um cancelamento ou uma hipótese pendente não equivalem a uma operação fechada. genius_reuse continua a medir a reutilização de resultados gerados na sessão.

## Verificação local

A edição R113 conserva as mesmas fontes, os mesmos horários e os 36,5 milhões de parâmetros da R112 GENIUS. O guia principal traz os comandos de instalação e comparação. O arquivo ensaio.json é a referência histórica da R112. Para repetir a verificação de integração em dados artificiais, abra a pasta instalada e execute os comandos abaixo. A rotina usa a mesma cota simulada de 12 consultas nos dois braços de 15 ciclos para comparar o fluxo de leitura. Não há acesso ao mercado ou à NVIDIA.

```bash
(
  set -euo pipefail
  cd /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/ACRE_R113
  py=/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R6/.venv-metis/bin/python
  if [[ ! -x "$py" ]]; then py="$(command -v python3)"; fi
  "$py" -I -B genius/reproduzir.py
)
```
