# Relatório de Execução — P0

Projeto P0 (Primeiro fluxo com LLM) — TrendsIA / SOFTEX Campinas / UNIVESP
Autor: **Roberto Alves Leite**

> Este relatório está na branch **feature/reprodutibilidade**, que corresponde ao
> **Nível Avançado** do projeto. A entrega final consolidada está na branch **main**.

## 1. Evolução por nível

**Básico (`p0-basico`)** — script Python que lê um fato operacional no terminal, envia ao LLM por API
REST e mostra a resposta. Chave lida de variável de ambiente (`.env`, fora do Git); dependências em
`requirements.txt`; repositório público no GitHub.

**Intermediário (`p0-intermediario`)** — código separado em módulos com responsabilidade única
(entrada, configuração, solicitação, chamada, resposta, apresentação). Entrada vazia é impedida;
erros previsíveis (configuração/credencial ausente ou inválida, indisponibilidade, falha de rede,
timeout, resposta vazia ou fora do formato) viram mensagens claras com código de saída. Acréscimos:
`.env.example`, `.gitignore`, instruções no README, exemplos e pull request da branch de desenvolvimento.

**Avançado (`p0-avancado`)** — parâmetros do modelo (`LLM_MAX_TOKENS`, `LLM_TEMPERATURE`,
`LLM_TIMEOUT`, `LLM_MODEL`, `LLM_API_FORMAT`, `LLM_API_URL`) alteráveis só pelo ambiente (inclusive trocar o provedor entre os formatos `anthropic` e `openai`); registros de execução sem dados sensíveis;
versões de Python e bibliotecas documentadas; testes da lógica local sem chamada real; validação em
ambiente limpo; relatório e vídeo.

## 2. Decisões principais

| # | Decisão | Alternativa considerada | Justificativa |
|---|---|---|---|
| 1 | Chamar a API por **REST** com `requests` | SDK oficial do provedor | A competência C03 pede integração REST; deixa visíveis cabeçalhos, status HTTP e falhas, e reduz dependências. |
| 2 | Pedir ao LLM **JSON** e validá-lo (data, valor > 0, campos obrigatórios) | Texto livre exibido como veio | Permite detectar respostas fora do formato e apresentar uma tabela padronizada; erros do modelo viram `ErroResposta` em vez de dados ruins. |
| 3 | **Validar a entrada antes** de carregar a configuração e chamar o LLM | Carregar tudo primeiro | Entrada vazia nunca consome chamada paga nem exige chave configurada. |
| 4 | Logs **somente com metadados** | Registrar prompt e resposta para depuração | Fatos contábeis de uma instituição podem ser sensíveis; há teste que garante ausência de chave e de texto de entrada. |
| 5 | Testes com **dublês (`unittest.mock`)** da API, executados com `pytest` | Testar só com chamadas reais | Execução sem chave, internet ou custo; cobre falhas difíceis de provocar de verdade (401, 503, timeout). Chamadas reais ficam em teste opcional à parte. |

## 3. Testes e resultados

### 3.1 Testes automatizados simulados (sem chamada real ao LLM)

Comando: `pytest -v` (equivalente: `python -m unittest discover -s tests -t . -v`)

| Teste | Entrada ou situação | Resultado esperado | Resultado obtido |
|---|---|---|---|
| Entrada válida (simulada) | Fato de energia + resposta JSON simulada | Lançamento formatado com valor `R$ 12.400,00` | OK |
| Entrada vazia | `""`, espaços, `None` | Envio impedido, mensagem orientando o usuário | OK (código 1) |
| Entrada grande demais | 4001 caracteres | Rejeitada com orientação | OK |
| Credencial ausente | `.env` sem `LLM_API_KEY` | Erro claro, sem expor dados | OK (código 2) |
| Configuração inválida | `LLM_MAX_TOKENS=abc`, URL `ftp://`, etc. | Erro específico por variável | OK (código 2) |
| Credencial inválida (simulada) | HTTP 401 e 403 simulados | Término controlado, chave não aparece | OK (código 3) |
| Indisponibilidade (simulada) | HTTP 429, 500, 503, 529 | Mensagem "indisponível, tente novamente" | OK (código 4) |
| Falha de comunicação (simulada) | `ConnectionError` | Mensagem sobre conexão | OK (código 4) |
| Timeout (simulado) | `Timeout` | Mensagem citando os segundos | OK (código 4) |
| Resposta vazia/truncada/inválida | corpo vazio, `max_tokens`, JSON quebrado, data/valor inválidos | `ErroResposta` com orientação | OK (código 5) |
| Erro inesperado | `RuntimeError` contendo a chave | Mensagem genérica sem a chave | OK (código 99) |
| Logs sem segredos | Execução com chave e texto "confidencial" | Log sem chave nem texto | OK |

Resultado: **54 testes, 0 falhas, 2 ignorados** (os 2 testes reais exigem `RUN_REAL_TESTS=1`).
Validado em Windows 11 / Python 3.15.0 — todos os testes simulados passaram.

### 3.2 Execuções reais pelo terminal

| Teste | Entrada ou situação | Resultado esperado | Resultado obtido |
|---|---|---|---|
| Entrada vazia (real) | Enter sem texto | Mensagem de entrada vazia, sem chamada | Observado no desenvolvimento: código 1 e mensagem orientativa |
| Credencial ausente (real) | Sem `.env` / sem `LLM_API_KEY` | Mensagem pedindo configurar `.env` | Observado no desenvolvimento: código 2 |
| Falha de comunicação (real) | `LLM_API_URL=http://localhost:9` | Mensagem de falha de conexão | Observado no desenvolvimento: código 4 |
| Entrada válida (real) | `exemplos/fato_energia.txt` com chave do serviço institucional | Lançamento com competência em outubro/2026 | Verificado manualmente: lançamento gerado corretamente |
| Entrada incompleta (real) | `exemplos/fato_incompleto.txt` | Sem lançamento, com alerta de dados ausentes | Verificado: alerta exibido, código 5 |
| Credencial inválida (real) | `LLM_API_KEY=chave-falsa` contra o serviço institucional | HTTP 401 → término controlado | Verificado: código 3, chave ausente na mensagem |
| Ambiente limpo | Novo `.venv` no Windows 11 + seguir só o README | Instalação e execução sem ajuda | ✅ OK — sem erros |
| Proteção de segredo | `git log --all -p` inspecionado | Nenhuma chave real no histórico | ✅ Confirmado |

## 4. Falhas e limitações

**Falha observada durante o desenvolvimento (HTTP 403 confundido com credencial inválida).**
- *O que aconteceu:* ao executar a aplicação em um ambiente com a rede restrita, o acesso foi bloqueado por um proxy que devolveu HTTP 403. A primeira versão tratava 401 e 403 com a mesma mensagem ("credencial recusada"), o que levaria o usuário a procurar o problema no lugar errado.
- *Como foi identificado:* ao rodar o cenário de falha real pelo terminal e comparar a mensagem com a causa conhecida (bloqueio de rede, não chave errada).
- *Como foi tratado:* 401 e 403 passaram a ter mensagens diferentes; a de 403 cita permissão do modelo e possível bloqueio por proxy/firewall. Foi criado o teste `test_403_menciona_possivel_bloqueio_de_rede`.
- *Por que permanece parcialmente:* a aplicação não consegue distinguir com certeza "sem permissão" de "bloqueio de rede" só pelo status 403; por isso a mensagem lista as duas causas.

**JSON com datas fora do ISO-8601.** Em algumas execuções o modelo retornou datas no formato
`"28/10/2026"` em vez de `"2026-10-28"`. O validador rejeita o campo e retorna código 5. Tratado
documentando o formato esperado no prompt de sistema. Permanece: o validador não normaliza datas
automaticamente.

**Limitações que permanecem:** o modelo pode errar a competência ou as contas; nomes de contas
não seguem o plano de contas oficial; um fato por execução; sem novas tentativas automáticas.

## 5. Uso de IA no desenvolvimento

| Item | Registro |
|---|---|
| Ferramenta utilizada | IBM Bob (assistente de desenvolvimento) |
| Tarefa delegada | Proposta de arquitetura em módulos, código Python, testes `unittest`, `README`, modelo deste relatório e roteiro do vídeo, a partir do enunciado do P0 e do problema escolhido. |
| Resultado aproveitado | Estrutura de módulos, prompt de sistema, classificação de erros HTTP, validação do JSON, testes simulados e documentação. |
| Correções ou alterações | Ajustado endpoint para o serviço institucional; corrigida mensagem única para 401/403; isolados testes de log para não criar `logs/` durante os testes. |
| Forma de verificação | Execução de `pytest -v` (54 testes); execução de cenários de falha pelo terminal; leitura linha a linha dos módulos principais. |

## 6. Reflexão final

**Principal aprendizado:** pedir ao LLM saída estruturada (JSON) e validá-la é mais robusto do que
processar texto livre — erros do modelo viram exceções tratáveis, não dados incorretos exibidos
silenciosamente ao usuário.

**Competência mais desenvolvida:** C03 — Integração com serviços externos por APIs REST. Trabalhar
diretamente com `requests` em vez de um SDK exigiu compreender cabeçalhos de autenticação, status
HTTP de cada provedor e os diferentes formatos de resposta (Anthropic vs. OpenAI-compatible).

**Aspecto que ainda precisa ser aprimorado:** C04 — Reprodutibilidade. O projeto funciona
localmente, mas a validação em ambiente limpo revelou que a documentação precisava ser mais precisa
nos comandos de instalação para Windows.

## 7. Vídeo de demonstração

Link do vídeo no YouTube (não listado, máximo de 5 min, legendas revisadas): **a ser publicado**.
