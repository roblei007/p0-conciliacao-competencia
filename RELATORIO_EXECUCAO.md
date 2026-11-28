# Relatório de Execução — P0

Projeto P0 (Primeiro fluxo com LLM) — TrendsIA / SOFTEX Campinas / UNIVESP
Autor: **Roberto Alves Leite**

> Este relatório está na branch **feature/organizacao-e-erros**, que corresponde ao
> **Nível Intermediário** do projeto. A entrega final consolidada está na branch **main**.

---

## 1. Evolução por nível

### Nível Básico (`p0-basico`)

- Script Python (`app_basico.py`) que lê um fato operacional no terminal, envia ao LLM via API REST
  com a biblioteca `requests` e exibe a resposta.
- Chave API lida de variável de ambiente (`.env`, fora do Git); dependências em `requirements.txt`.
- Repositório publicado no GitHub.

### Nível Intermediário (`p0-intermediario`) — **conteúdo desta branch**

- Código refatorado no pacote `lancamentos/` com responsabilidades separadas em módulos:
  `entrada.py`, `config.py`, `prompt.py`, `cliente_llm.py`, `resposta.py`, `apresentacao.py`,
  `logs.py` e `main.py`.
- Entrada vazia impedida antes de qualquer chamada ao LLM.
- Erros tratados com mensagens compreensíveis: credencial ausente/inválida, indisponibilidade,
  falha de rede, timeout, resposta vazia/truncada/fora do formato.
- `.env.example` sem credenciais; `.gitignore` atualizado; instruções de instalação e configuração.
- Testes simulados (mocks) cobrindo os principais cenários de sucesso e de falha.
- Branch integrada à `main` por pull request.

---

## 2. Decisões principais

| # | Decisão tomada | Alternativa considerada | Justificativa |
|---|---|---|---|
| 1 | Chamada REST com `requests` (sem SDK) | SDK oficial do provedor | A competência C03 exige integração REST direta; expõe cabeçalhos, status HTTP e falhas com mais visibilidade. |
| 2 | Pedir ao LLM saída em **JSON** e validá-la | Texto livre exibido como veio | Permite detectar respostas fora do formato e apresentar tabela padronizada. |
| 3 | Validar entrada **antes** de carregar configuração | Carregar tudo primeiro | Entrada vazia não consome chamada paga nem exige chave configurada. |
| 4 | Logs apenas com metadados (sem chave, sem texto do fato) | Registrar prompt e resposta completos | Fatos contábeis podem conter dados sigilosos; há teste que verifica ausência de segredos nos logs. |
| 5 | Dois formatos de API (`anthropic` / `openai`) alternáveis por variável de ambiente | Código fixo para um único formato | Permite usar tanto a API da Anthropic quanto o serviço institucional (OpenAI-compatible) sem alterar o código. |

---

## 3. Testes e resultados

| Teste | Entrada / situação | Resultado esperado | Resultado obtido |
|---|---|---|---|
| Entrada válida (simulada) | Fato de energia + resposta JSON simulada | Lançamento formatado | ✅ OK |
| Entrada vazia | `""`, espaços, `None` | Envio impedido (código 1) | ✅ OK |
| Entrada grande demais | > 4000 caracteres | Rejeitada com orientação | ✅ OK |
| Credencial ausente | `.env` sem `LLM_API_KEY` | Mensagem clara (código 2) | ✅ OK |
| Configuração inválida | `LLM_MAX_TOKENS=abc`, URL inválida | Erro específico por variável (código 2) | ✅ OK |
| Credencial inválida (simulada) | HTTP 401 e 403 simulados | Término controlado sem expor chave (código 3) | ✅ OK |
| Indisponibilidade (simulada) | HTTP 429, 500, 503 | Mensagem "tente novamente" (código 4) | ✅ OK |
| Falha de comunicação (simulada) | `ConnectionError` | Mensagem sobre conexão (código 4) | ✅ OK |
| Timeout (simulado) | `Timeout` | Mensagem citando os segundos (código 4) | ✅ OK |
| Resposta vazia/truncada/inválida | JSON quebrado, data inválida | `ErroResposta` com orientação (código 5) | ✅ OK |
| Logs sem segredos | Execução com chave real no ambiente | Chave e texto do fato ausentes no log | ✅ OK |

---

## 4. Falhas e limitações

**HTTP 403 confundido com credencial inválida.** A primeira versão tratava 401 e 403 com a mesma
mensagem. Ao testar em rede com proxy restritivo, o 403 vinha do proxy (bloqueio de rede), não de
chave errada. Corrigido: 401 e 403 passaram a ter mensagens distintas; a de 403 cita tanto permissão
quanto possível bloqueio por proxy. Permanece parcialmente: a aplicação não consegue distinguir com
certeza as duas causas só pelo status HTTP.

**JSON com datas fora do ISO-8601.** Em algumas execuções o modelo retornou datas no formato
`"28/10/2026"` em vez de `"2026-10-28"`. O validador rejeita o campo e retorna código 5. Tratado
documentando o comportamento esperado no exemplo e no prompt de sistema. Permanece: o validador
não normaliza datas automaticamente.

---

## 5. Uso de IA no desenvolvimento

| Ferramenta | Tarefa delegada | Resultado aproveitado | Correções realizadas | Verificação |
|---|---|---|---|---|
| IBM Bob (assistente) | Proposta de arquitetura em módulos, código Python, testes `unittest` | Estrutura de módulos `lancamentos/`, classificação de erros HTTP, testes simulados | Ajustado endpoint para o serviço institucional; removida dependência de SDK; mensagem de 403 corrigida | `pytest -v` — todos os testes passaram |
| IBM Bob | Geração do README e deste relatório | Estrutura e conteúdo | Revisados exemplos, versões de bibliotecas e seção de validação em ambiente limpo | Leitura crítica e conferência com os artefatos do repositório |

---

## 6. Reflexão final

**Principal aprendizado:** separar responsabilidades em módulos distintos não é apenas organização
visual — cada módulo pode ser testado de forma independente, e os erros ficam localizados onde
realmente ocorrem, tornando a depuração muito mais direta.

**Competência mais desenvolvida:** C03 — Integração com serviços externos por APIs REST. Trabalhar
diretamente com `requests` em vez de um SDK exigiu compreender cabeçalhos de autenticação, status
HTTP de cada provedor e os diferentes formatos de resposta.

**Aspecto que ainda precisa ser aprimorado:** C04 — Reprodutibilidade. O projeto funciona localmente,
mas documentar com precisão os passos de instalação em diferentes sistemas operacionais levou mais
tentativas do que o esperado.
