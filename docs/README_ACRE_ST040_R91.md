# ATHENA R9.1 — MEDUZA / memória mapeada

Esta revisão substitui apenas a execução R9. O README R9 e os manifestos anteriores são históricos, não são instruções de instalação desta revisão. Não altere R6–R9 nem os pesos treinados em R8-COGNITION e R8-MEDUZA. Instale em `R9.1-MEDUZA` no SSD Sherlock. O lançador usa `R91_SHA256SUMS`.

## Correção

- METIS R8 (9.307.239 parâmetros) e MEDUZA (2.230.336) mantêm a precisão FP32 e a identidade própria. Fundações copiadas e protegidas no diretório da execução; o banco usa `torch.load(mmap=True, weights_only=True)` com MAP_PRIVATE e criação de módulos em meta device. Antes de aprendizagem, os mesmos bytes iniciais podem ser compartilhados fisicamente pelo kernel; as atualizações nunca escrevem na fundação. Após atualização persistida, `current.pt` privado é substituído atomicamente, e modelos descarregados voltam dos pesos atualizados. Cache LRU de 16 módulos METIS e 32 módulos MEDUZA. Os caches e o banco não equivalem a um teto de RAM de todo o sistema.
- Checkpoints por hardlink para o inode imutável dos pesos da execução, com metadados por cientista separados (`*.meta.json`); commits de treino usam arquivo temporário e troca atômica, não sobrescrevem inode em uso. Hashes dos pesos e metadados auditados. Referências iniciais de fundadores podem ter o mesmo hash. O exame de desenvolvimento METIS reutiliza o resultado de estados idênticos. Preserve ambos os manifestos neurais e arquivos de metadados caso investigue uma execução. Não há retomada automática de campanha.
- Startup tem progresso no terminal e endpoint `/startup` para o Cinematic. Relógio de desenvolvimento começa após preparação e checkpoint iniciais: 48 minutos mais reserva de 12 minutos; duração de preparação e fechamento pode alterar tempo total. Monitor de RAM e espaço mantido, com interrupção preventiva durante nascimento quando disponível <1,5 GiB e limite periódico. Gate live exige 6 GiB disponíveis e 35 GiB de SSD livres. Não desative proteções.
- População live permanece 100/120, mesma economia, algoritmos, limites da API e treino; HERMES compartilhado, METIS/MEDUZA privados, Oracle, NEAT, Darwin, Prometheus, mecanismos e limitações do R9 preservados. Não carregar LM Studio. Não há uso de Qwen nem novas dependências.

## Execução

```bash
cd /mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R9.1-MEDUZA
bash executar_r9.sh check
bash executar_r9.sh boot100
bash executar_r9.sh preflight
# somente após PRÉ-VALIDAÇÃO LOCAL APROVADA
bash executar_r9.sh live
```

`boot100` cria 100 cérebros, executa 3 ciclos sintéticos com os pesos reais locais, sem API NVIDIA, e realiza fechamento. Não cria autorização do live. `preflight` realiza 12 fundadoras, até 16, API MOCK; precisa demonstrar os controles anteriores para liberar live. Painel local 8054, fallback `?view=2d`. Não inicie dois motores na mesma porta. Os relatórios estão em `runs/{boot100,preflight,live}-*`; o ZIP `acre_st040_r9_resumo.zip` é gerado no diretório da campanha. Ctrl+C após a mensagem de resultado encerra o painel final em live.

## Evidência

Ensaio integrado breve no ambiente de validação, 100 fundadoras, três ciclos científicos e um nascimento explícito pelo hook real, fundação METIS aleatória e MEDUZA starter, API MOCK configurada, NEAT indisponível. Ensaio inclui uma alteração controlada de MEDUZA para testar isolamento, não evidência de plasticidade aprovada. 300 decisões, auditoria aprovada; PSS ~416 MB após inicialização, ~574 MB após três ciclos com cache, RSS ~1,15 GB após os três ciclos. Startup e checkpoint ~1,42 s, três ciclos + fechamento interrompido de teste ~8,36 s, sem avaliação final reservada nessa medição. PSS mede memória física proporcional do processo; cache de arquivos do SO, memória de navegador e outros processos não estão incluídos. Primeiro piloto sem limite de cache também preservado (PSS 418 MB inicial/587 MB após três ciclos; RSS 4,3 GB por mapeamentos repetidos). Sete testes focados aprovados. Não foi medido o pico de uma campanha de 60 minutos, NEAT real, nem renderização 3D neste ambiente. Mais pesos divergentes e crescimento de arquivos de evidência durante uma campanha elevam a demanda. Veja `validation_r91`. Não inferir ganhos cognitivos desses testes de armazenamento.
