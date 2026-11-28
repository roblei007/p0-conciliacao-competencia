import logging
import os
import socket

from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    DefaultHttpxClient,
    InternalServerError,
    OpenAI,
    OpenAIError,
    PermissionDeniedError,
    RateLimitError,
)

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Transforme o fato operacional em lançamentos contábeis de partidas "
    "dobradas pelo regime de competência. Explique a competência."
)


class ConfigurationError(ValueError):
    pass


class InvalidResponseError(ValueError):
    pass


def validar_entrada(texto: str) -> str:
    texto_limpo = texto.strip()
    if not texto_limpo:
        raise ConfigurationError("Descreva o fato operacional.")
    return texto_limpo


def _inteiro_positivo(nome: str, padrao: int) -> int:
    valor = os.getenv(nome, str(padrao)).strip()
    try:
        numero = int(valor)
    except ValueError as erro:
        raise ConfigurationError(f"A variável {nome} deve ser um inteiro positivo.") from erro
    if numero <= 0:
        raise ConfigurationError(f"A variável {nome} deve ser um inteiro positivo.")
    return numero


def consultar_llm(fato: str) -> str:
    fato = validar_entrada(fato)
    base_url = (
        os.getenv("LLM_BASE_URL", "https://llm-internal.softex:9001/v1").strip()
        or "https://llm-internal.softex:9001/v1"
    )
    modelo = os.getenv("LLM_MODEL", "qwen3.5:9b-q4_K_M").strip() or "qwen3.5:9b-q4_K_M"
    chave = os.getenv("LLM_API_KEY", "qualquer").strip() or "qualquer"

    timeout = _inteiro_positivo("LLM_TIMEOUT", 120)
    max_tokens = _inteiro_positivo("LLM_MAX_TOKENS", 100000)

    logger.info(
        "Enviando solicitação ao LLM. base_url=%s modelo=%s timeout=%s max_tokens=%s",
        base_url,
        modelo,
        timeout,
        max_tokens,
    )

    with OpenAI(
        base_url=base_url,
        api_key=chave,
        timeout=timeout,
        http_client=DefaultHttpxClient(verify=False),
    ) as cliente:
        resposta = cliente.chat.completions.create(
            model=modelo,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": fato},
            ],
            max_tokens=max_tokens,
        )
    if resposta.choices and resposta.choices[0].finish_reason == "length":
        logger.warning("Resposta truncada pelo limite de tokens (finish_reason=length).")
        raise InvalidResponseError(
            "A resposta foi truncada pelo limite de tokens; aumente LLM_MAX_TOKENS."
        )
    conteudo = resposta.choices[0].message.content if resposta.choices else None
    if not isinstance(conteudo, str) or not conteudo.strip():
        logger.warning("Resposta da API vazia ou sem texto.")
        raise InvalidResponseError("A resposta da API não contém texto.")
    logger.info("Resposta recebida com sucesso (%d caracteres).", len(conteudo.strip()))
    return conteudo.strip()


def classificar_erro_api(erro: OpenAIError) -> tuple[int, str]:
    if isinstance(erro, (AuthenticationError, PermissionDeniedError)):
        logger.error("Erro de autenticação/permissão ao acessar o LLM: %s", type(erro).__name__)
        return 3, "O serviço LLM recusou a chave ou não autorizou o acesso ao modelo."
    if isinstance(erro, APIConnectionError):
        causa = erro.__cause__
        while causa is not None:
            if isinstance(causa, socket.gaierror):
                logger.error("Falha de DNS ao resolver o endereço da LLM.")
                return 4, (
                    "Não foi possível resolver o endereço da LLM; verifique o DNS "
                    "e o acesso à rede interna (llm-internal.softex)."
                )
            causa = causa.__cause__ or causa.__context__
        logger.error("Falha de conexão com o serviço LLM: %s", type(erro).__name__)
        return 4, "Falha de conexão, limite de requisições ou indisponibilidade do serviço LLM."
    if isinstance(erro, (RateLimitError, InternalServerError)):
        logger.error("Limite de requisições ou indisponibilidade do LLM: %s", type(erro).__name__)
        return 4, "Falha de conexão, limite de requisições ou indisponibilidade do serviço LLM."
    if isinstance(erro, APIStatusError):
        if erro.status_code == 429 or erro.status_code >= 500:
            logger.error("LLM retornou HTTP %s.", erro.status_code)
            return 4, f"O serviço LLM retornou HTTP {erro.status_code}; tente novamente mais tarde."
        logger.error("LLM rejeitou a solicitação com HTTP %s.", erro.status_code)
        return 2, f"O serviço LLM rejeitou a solicitação (HTTP {erro.status_code}); confira modelo e configuração."
    logger.error("Erro inesperado do SDK OpenAI: %s", type(erro).__name__)
    return 99, "O SDK OpenAI retornou um erro inesperado."


def main() -> int:
    try:
        fato = validar_entrada(input("Descreva o fato operacional: "))
        print("\nConsultando o LLM...\n")
        print(consultar_llm(fato))
        return 0
    except ConfigurationError as erro:
        print(f"Erro de configuração ou entrada: {erro}")
        return 1
    except InvalidResponseError as erro:
        print(f"Erro na resposta da LLM: {erro}")
        return 1
    except OpenAIError as erro:
        _, mensagem = classificar_erro_api(erro)
        print(f"Erro no serviço LLM: {mensagem}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
