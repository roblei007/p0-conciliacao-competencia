# Relatório de Execução — P0

Projeto P0 (Primeiro fluxo com LLM) — TrendsIA / SOFTEX Campinas / UNIVESP
Autor: **Roberto Alves Leite**
Vídeo de demonstração: [Assistir no YouTube](https://youtu.be/AaUtRKgjNhM)

---

## 1. Evolução por nível

### Nível Básico (`p0-basico`)

Construção do núcleo funcional da solução:

- Arquivo `app_basico.py` com a função `consultar_llm`, responsável por enviar um fato operacional
  ao LLM e retornar a sugestão de lançamentos contábeis.
- Integração com a API compatível com OpenAI (serviço LLM interno da instituição).
- Credenciais e parâmetros de acesso configurados exclusivamente por variáveis de ambiente (`.env`,
  ignorado pelo Git).
- Arquivo `requirements.txt` declarando as dependências (`openai`, `python-dotenv`, `flask`,
  `waitress`, `pytest`).
- Repositório publicado no GitHub com histórico de commits progressivos.

### Nível Intermediário (`p0-intermediario`)

Organização do código e tratamento de erros:

- Separação de responsabilidades em funções distintas: `_inteiro_positivo` (validação de
  configuração), `consultar_llm` (chamada ao modelo) e `classificar_erro_api` (tradução de erros
  do SDK para mensagens compreensíveis).
- Implementação do arquivo de interface web `app_web.py` (Flask) e template `templates/index.html`.
- Tratamento explícito de: entrada vazia, credencial ausente/inválida, falha de DNS, indisponibilidade
  do serviço (timeout, rate limit, erro interno), resposta vazia ou truncada.
- `.env.example` sem credenciais reais; `.gitignore` adequado.
- Suíte de testes automatizados (`tests/test_app_basico.py` e `tests/test_app_web.py`) com mocks,
  sem nenhuma chamada real ao LLM.
- Pelo menos uma branch de desenvolvimento integrada à branch principal por pull request.

### Nível Avançado (`p0-avancado`)

Entrega reproduzível:

- Registros de execução (`logging`) adicionados em `app_basico.py` e `app_web.py`:
  informam base_url, modelo, timeout, max_tokens, tamanho da entrada, resultado e tipo de erro,
  **sem registrar a chave API, tokens, dados pessoais ou conteúdo sensível**.
- Configurações ajustáveis (base_url, modelo, timeout, max_tokens, porta) por variáveis de ambiente
  sem modificar o código-fonte.
- Python 3.10+ declarado no `README.md` e fixado em `.python-version`.
- Testes de registro (`LoggingTests`) verificam que os logs contêm as informações esperadas e
  **não expõem a chave API** nem em cenário de sucesso nem em cenário de erro de autenticação.
- Validação em ambiente limpo: projeto instalado em novo `.venv` seguindo apenas o `README.md`.
- Dockerfile e imagem Docker exportada para execução reproduzível em container.

---

## 2. Decisões principais

| # | Decisão tomada | Alternativa considerada | Justificativa |
|---|---|---|---|
| 1 | Usar SDK OpenAI (`openai>=1.0`) com `base_url` apontando para o serviço interno | Requests HTTP direto | O SDK gerencia autenticação, retries e mapeamento de erros; reduz código de integração e facilita testes com mock. |
| 2 | Usar `DefaultHttpxClient(verify=False)` para TLS | Adicionar o certificado autogerado ao bundle CA | O serviço interno usa certificado autogerado; `verify=False` é o procedimento documentado pelo ambiente institucional. |
| 3 | Interface web Flask em vez de apenas terminal | Manter somente interface por terminal | Facilita a demonstração e uso pelo contador sem exigir conhecimento de linha de comando. |
| 4 | Logs sem armazenar conteúdo do fato nem da resposta | Logar entrada e saída completas | Fatos operacionais podem conter dados financeiros sigilosos; registrar apenas metadados (tamanho, modelo, status) é suficiente para diagnóstico. |
| 5 | `classificar_erro_api` retorna código + mensagem em vez de lançar exceção | Relançar a exceção original | Permite que a camada web decida o HTTP status sem depender da hierarquia de exceções do SDK. |

---

## 3. Testes e resultados

| Teste | Entrada / situação | Resultado esperado | Resultado obtido |
|---|---|---|---|
| Entrada vazia na lógica principal | Fato contendo apenas espaços | `ConfigurationError` e nenhuma chamada ao SDK | ✅ PASSOU |
| Chamada SDK bem-sucedida | Fato válido, mock retorna texto | Texto retornado sem espaços extras | ✅ PASSOU |
| Padrões de configuração | Sem variáveis de ambiente | Usa endpoint, modelo e chave padrão | ✅ PASSOU |
| Timeout e max_tokens inválidos | "abc", "0", "-1" para cada variável | `ConfigurationError` com nome da variável | ✅ PASSOU (6 subtests) |
| Resposta vazia / sem choices / truncada | Mock retorna choices vazio, `None`, espaços ou `finish_reason=length` | `InvalidResponseError` | ✅ PASSOU (4 subtests) |
| Credencial ausente/inválida | `AuthenticationError` / `PermissionDeniedError` | Código 3, mensagem de autenticação | ✅ PASSOU |
| Conexão, rate limit, erro interno | `APIConnectionError`, `RateLimitError`, `InternalServerError` | Código 4 | ✅ PASSOU (3 subtests) |
| Falha de DNS | `APIConnectionError` com `socket.gaierror` como causa | Código 4, mensagem menciona DNS e host | ✅ PASSOU |
| Outros status e erros SDK | HTTP 400, `OpenAIError` genérico | Códigos 2 e 99 respectivamente | ✅ PASSOU |
| Página inicial exibe formulário | GET `/` | HTTP 200, contém `name="fato"` e link do portal | ✅ PASSOU |
| Envio vazio recusado | POST com fato em branco | HTTP 400, mensagem de validação | ✅ PASSOU |
| Envio válido gera sugestão | POST com fato, mock retorna texto | HTTP 200, texto exibido na página | ✅ PASSOU |
| Falha do serviço não derruba app | POST com `APIConnectionError` DNS | HTTP 503, mensagem menciona DNS e host | ✅ PASSOU |
| Log de sucesso não expõe chave | Mock de sucesso com chave no ambiente | Log contém "Enviando" e "Resposta recebida"; chave ausente | ✅ PASSOU |
| Log de autenticação não expõe chave | `classificar_erro_api` chamada com `AuthenticationError`; chave real no ambiente | Tipo do erro registrado; chave ausente | ✅ PASSOU |

Todos os 15 testes (e 15 subtests) passam sem chamada real ao LLM.

---

## 4. Falhas e limitações

**Validação contábil**: o modelo pode errar contas, valores ou o período de competência. A
aplicação não verifica a correção contábil do conteúdo — essa verificação cabe ao contador.
Identificado durante o design do sistema: o LLM não possui acesso ao plano de contas oficial
(COSIF) da instituição, por isso a saída é declarada como sugestão. Não foi corrigido porque está
fora do escopo do P0.

**Dependência de rede interna**: sem acesso à rede que resolve `llm-internal.softex` e permite
conexão na porta `9001`, a chamada real ao LLM falha com erro de DNS. Identificado ao testar fora
da rede institucional. Tratado na aplicação com mensagem de erro clara; não resolvido por ser uma
limitação de infraestrutura, não de código.

**Sem novas tentativas automáticas**: cada envio do formulário gera uma única requisição. Em caso
de indisponibilidade temporária, o usuário deve reenviar manualmente. Identificado na revisão do
Nível Intermediário. Não implementado por estar fora do escopo básico do P0.

---

## 5. Uso de IA no desenvolvimento

| Ferramenta | Tarefa delegada | Resultado aproveitado | Correções realizadas | Verificação |
|---|---|---|---|---|
| CLAUDE Anthropic (assistente) | Geração inicial do `app_basico.py` com integração OpenAI | Estrutura de funções, tratamento de erros e mocks de teste | Ajustado `base_url` para o endpoint institucional; removida lógica de múltiplos provedores | Executado `pytest -v`; todos os testes passaram |
| CLAUDE Anthropic | Geração do template HTML (`index.html`) e `app_web.py` | Formulário Flask funcional, exibição de erro e resultado | Adicionado link para o portal Devel; ajustada mensagem de validação | Teste manual no navegador e `test_app_web.py` |
| CLAUDE Anthropic | Geração do `RELATORIO_EXECUCAO.md` | Estrutura completa do relatório | Revisado e complementado com resultados reais dos testes | Leitura crítica e conferência com os artefatos do repositório |

---

## 6. Reflexão final

**Principal aprendizado:** a maior dificuldade não foi a integração com o LLM, mas garantir que o
código tratasse erros de forma compreensível para o usuário final sem expor informações de
configuração. O SDK OpenAI abstrai a chamada HTTP, mas expõe uma hierarquia de exceções que precisa
ser conhecida para produzir mensagens úteis.

**Competência mais desenvolvida:** C03 — Integração com serviços externos por APIs REST. A
necessidade de tratar credencial ausente, credencial inválida, DNS, timeout, rate limit e resposta
truncada em um único fluxo exigiu compreensão real do comportamento do SDK e do protocolo.

**Aspecto que ainda precisa ser aprimorado:** C02 — Versionamento com Git. Os commits iniciais
foram muito grandes; a divisão em commits menores e mais coerentes melhorou ao longo do projeto,
mas ainda há espaço para mensagens mais descritivas e granularidade maior nas mudanças registradas.
