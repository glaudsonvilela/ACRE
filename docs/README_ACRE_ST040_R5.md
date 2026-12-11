# ACRE ST040 R5 — GENIUS

Revisão isolada do R4 HEPHAESTUS. Simulação científica, sem execução de ordens reais. As regras, pesos e limiares novos são hipóteses de engenharia, não medidas validadas de inteligência.

## Instalação

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition
source .venv/bin/activate
mkdir -p ACRE-ST-040/R5
unzip -n "$(xdg-user-dir DOWNLOAD)/ACRE_ST040_R5_GENIUS.zip" -d ACRE-ST-040/R5
cd ACRE-ST-040/R5
bash preparar_st040.sh --neat
bash executar_evolucao_st040.sh --forecast-live
```

Painel http://127.0.0.1:8050. Chave NVIDIA exclusivamente via `NVIDIA_API_KEY` no ambiente; não anexar chaves a resultados. `--forecast-live` consulta preços públicos para previsões prospectivas; pode ser omitido. `--api-calls 0` desativa a IA remota. A campanha prevê 48 min de investigação + 12 min de reserva, até 2400 ciclos, 100/200 agentes, 500 consultas e 1,5 milhão de tokens; avaliações e empacotamento podem exceder o tempo. O limite de tokens é conservador em caso de utilização desconhecida. Não é garantia de chamadas distribuídas uniformemente: a demanda vem dos agentes. O circuito pausa e tenta recuperar de 429/erros temporários; autenticação inválida continua bloqueando a API.

## Arquitetura e escopo

- Enciclopédia compartilhada de 28 cartões técnicos, referências financeiras iniciais disponíveis desde o nascimento; recuperação contextual e orientação de primitivas. Acesso não implica domínio. Não há novos laboratórios blockchain executáveis.
- União deduplicada das referências de estratégias, fatos, métodos, páginas e achados dos pais no instante do nascimento. Auditoria da união de políticas, fatos e métodos. Não se copia a experiência efêmera, valores Q ou méritos pessoais. O filho deve produzir sua própria evidência de compreensão. A cadeia registra autoria e herança.
- Dois progenitores elegíveis, selecionados por recursos, mérito, proxies de criatividade/competência e diversidade; fallback uniparental. Genes escalares recombinados e mutados. Com NEAT ativo, usa `DefaultGenome.configure_crossover` e mutação da biblioteca 1.1.0; o crossover não garante herdar todos os genes dos dois pais. Referência: https://neat-python.readthedocs.io/en/v1.1.0/module_summaries.html .
- Biblioteca durante a campanha: pesquisa contextual, normalização estrutural conservadora, hash e sondas comportamentais amostradas (similaridade não é equivalência). Arquiva métodos e resultados com proveniência. Composição hierárquica delimitada, até 12 instruções. Não há execução arbitrária de código gerado. Exporta `method_library.json` e `congenital_encyclopedia.json` no resultado; não importa automaticamente a biblioteca de campanhas anteriores. Princípios gerais de abstração/analogia e metainvenção aberta ainda não foram implementados.
- Recompensas matemáticas exigem melhoria frente à melhor referência forte disponível (linear/quadrática conforme problema) com tolerância numérica. Avaliação reservada permanece sem retorno de recompensa aos agentes. Preserva Oracle, ACRE-Chain, Gateway, SOPHIA, MNEMOSYNE, Darwin, SYNERGY, Câmara de Revisão, ACI-C, Common Garden e Cinematic.
- Controles: `--conditions full`, `asexual`, `no_heritage`, `asexual_no_heritage`, `no_genetics`; também controles anteriores. `--no-biparental` e `--no-inherit-knowledge` flags globais. Um braço de 1h por vez; controlar sementes e orçamentos e verificar trabalho realizado. Os dois Common Gardens são sondas limitadas de preferência instrumental sem memória e acesso herdado a métodos matemáticos, não prova de inteligência geral. Para avaliar causalidade, repetir braços com orçamento pareado, novos problemas reservados e múltiplas sementes.

## Validação desta distribuição

`validacao/r5/summary.json`, logs e captura 2D. Três revisões: sintaxe Python/JS/shell e preservação das fontes; testes de regras, deduplicação, união parental, limites e falhas simuladas; integração com CSV histórico e cenários sintéticos, painel em memória com quadro real do piloto, auditoria e pacote. 77 testes executados, 75 passaram, 2 pulados (NEAT indisponível). Testes de API são mocks, não Nemotron real. WebGL 3D não verificado nesta revisão. A instalação com `--neat` exige a biblioteca real e executa sua suíte. O R4 permanece preservado no pacote original e os arquivos alterados estão arquivados em `migration/st040_r4_source/`.

Piloto 80 ciclos, 24 fundadoras, 33 vivas, 62 descendentes biparentais, 2242 deliberações, 607 propostas, 11296 simulações de desenvolvimento incluindo 140 referências. 8 chamadas mock válidas. 67 métodos catalogados, 3 verificados no desenvolvimento, 33 aliases exatos, 20 similaridades amostradas. Auditoria da herança: 86 instantâneos incluindo fundadoras, 4558 referências de estratégias, 11197 fatos, 412 métodos somados entre descendentes. Não são objetos únicos. Nenhum metamétodo qualificado espontâneo. Crossover NEAT real não testado, apenas genes escalares; mock da API e proteção 429 testados. ACI-C financeiro médio dos finalistas zero; matemática sem finalistas (ausente). Common Garden de preferência instrumental: média -0,0065565, 12 pares; acesso herdado a instrumentos: média -0,757805, 12 pares, zero superiores/empatados. Cultura: média +0,727991 em 7 pares, sem inferência causal. Resultados negativos preservados. Para o teste de nascimento aceleramos a carreira/seleção; não são parâmetros da campanha principal.

## Envio de resultados

```bash
find /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R5/runs -type f -name 'acre_st040_athena_resumo.zip' -printf '%T@ %p\n' | sort -nr | head -1 | cut -d' ' -f2-
```

Resultados esperados: resumo ZIP com relatório, SQLite, instantâneos, biblioteca, genealogia, métricas e dados de auditoria. Enviar o ZIP ao final, sem segredo de API. A campanha é nova e não migra automaticamente o estado de R4.
