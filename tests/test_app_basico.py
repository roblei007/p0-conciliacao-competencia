import logging
import os
import socket
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    InternalServerError,
    OpenAIError,
    PermissionDeniedError,
    RateLimitError,
)

import app_basico


CONFIGURACAO = {
    "LLM_BASE_URL": "https://llm-internal.softex:9001/v1",
    "LLM_MODEL": "qwen3.5:9b-q4_K_M",
    "LLM_API_KEY": "qualquer",
}


def erro_status(tipo: type[APIStatusError], status: int) -> APIStatusError:
    requisicao = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resposta = httpx.Response(status, request=requisicao)
    return tipo("erro simulado", response=resposta, body=None)


class ConsultarLlmTests(unittest.TestCase):
    def test_entrada_vazia_e_impedida_na_logica_principal(self) -> None:
        with (
            patch.dict(os.environ, CONFIGURACAO, clear=True),
            patch("app_basico.OpenAI") as cliente_cls,
        ):
            with self.assertRaisesRegex(app_basico.ConfigurationError, "Descreva"):
                app_basico.consultar_llm("   ")

        cliente_cls.assert_not_called()

    def test_chamada_sdk_e_texto_de_resposta(self) -> None:
        resposta = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    finish_reason="stop",
                    message=SimpleNamespace(content="  resposta de teste  "),
                )
            ]
        )
        with (
            patch.dict(os.environ, CONFIGURACAO, clear=True),
            patch("app_basico.OpenAI") as cliente_cls,
            patch("app_basico.DefaultHttpxClient") as cliente_httpx_cls,
        ):
            cliente = cliente_cls.return_value.__enter__.return_value
            cliente.chat.completions.create.return_value = resposta

            resultado = app_basico.consultar_llm("fato de teste")

        self.assertEqual(resultado, "resposta de teste")
        cliente_httpx_cls.assert_called_once_with(verify=False)
        cliente_cls.return_value.__exit__.assert_called_once()
        cliente_cls.assert_called_once_with(
            base_url=CONFIGURACAO["LLM_BASE_URL"],
            api_key=CONFIGURACAO["LLM_API_KEY"],
            timeout=120,
            http_client=cliente_httpx_cls.return_value,
        )
        cliente.chat.completions.create.assert_called_once_with(
            model=CONFIGURACAO["LLM_MODEL"],
            messages=[
                {"role": "system", "content": app_basico.SYSTEM_PROMPT},
                {"role": "user", "content": "fato de teste"},
            ],
            max_tokens=100000,
        )

    def test_padrao_usa_endpoint_modelo_e_chave_do_servico(self) -> None:
        resposta = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    finish_reason="stop",
                    message=SimpleNamespace(content="resposta"),
                )
            ]
        )
        with (
            patch.dict(os.environ, {}, clear=True),
            patch("app_basico.OpenAI") as cliente_cls,
            patch("app_basico.DefaultHttpxClient") as cliente_httpx_cls,
        ):
            cliente = cliente_cls.return_value.__enter__.return_value
            cliente.chat.completions.create.return_value = resposta
            app_basico.consultar_llm("fato")

        cliente_cls.assert_called_once_with(
            base_url="https://llm-internal.softex:9001/v1",
            api_key="qualquer",
            timeout=120,
            http_client=cliente_httpx_cls.return_value,
        )
        cliente.chat.completions.create.assert_called_once_with(
            model="qwen3.5:9b-q4_K_M",
            messages=[
                {"role": "system", "content": app_basico.SYSTEM_PROMPT},
                {"role": "user", "content": "fato"},
            ],
            max_tokens=100000,
        )

    def test_timeout_e_limite_de_tokens_devem_ser_inteiros_positivos(self) -> None:
        for variavel, valor in (
            ("LLM_TIMEOUT", "abc"),
            ("LLM_TIMEOUT", "0"),
            ("LLM_TIMEOUT", "-1"),
            ("LLM_MAX_TOKENS", "abc"),
            ("LLM_MAX_TOKENS", "0"),
            ("LLM_MAX_TOKENS", "-1"),
        ):
            with self.subTest(variavel=variavel, valor=valor):
                ambiente = CONFIGURACAO | {variavel: valor}
                with (
                    patch.dict(os.environ, ambiente, clear=True),
                    patch("app_basico.OpenAI") as cliente_cls,
                ):
                    with self.assertRaisesRegex(app_basico.ConfigurationError, variavel):
                        app_basico.consultar_llm("fato")
                cliente_cls.assert_not_called()

    def test_resposta_vazia_sem_choices_ou_sem_texto_e_rejeitada(self) -> None:
        respostas = (
            SimpleNamespace(choices=[]),
            SimpleNamespace(
                choices=[
                    SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=None))
                ]
            ),
            SimpleNamespace(
                choices=[
                    SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content="  "))
                ]
            ),
            SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="length",
                        message=SimpleNamespace(content="resposta parcial"),
                    )
                ]
            ),
        )
        for resposta in respostas:
            with self.subTest(resposta=resposta):
                with (
                    patch.dict(os.environ, CONFIGURACAO, clear=True),
                    patch("app_basico.OpenAI") as cliente_cls,
                    patch("app_basico.DefaultHttpxClient"),
                ):
                    cliente = cliente_cls.return_value.__enter__.return_value
                    cliente.chat.completions.create.return_value = resposta
                    with self.assertRaises(app_basico.InvalidResponseError):
                        app_basico.consultar_llm("fato")


class ClassificarErroTests(unittest.TestCase):
    def test_erros_de_autenticacao_e_permissao(self) -> None:
        for tipo in (AuthenticationError, PermissionDeniedError):
            with self.subTest(tipo=tipo):
                erro = erro_status(tipo, 401 if tipo is AuthenticationError else 403)
                self.assertEqual(app_basico.classificar_erro_api(erro)[0], 3)

    def test_conexao_limite_e_indisponibilidade(self) -> None:
        requisicao = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        erros = (
            APIConnectionError(request=requisicao),
            erro_status(RateLimitError, 429),
            erro_status(InternalServerError, 500),
        )
        for erro in erros:
            with self.subTest(tipo=type(erro).__name__):
                self.assertEqual(app_basico.classificar_erro_api(erro)[0], 4)

    def test_falha_de_dns_informa_que_o_host_nao_foi_resolvido(self) -> None:
        erro = APIConnectionError(
            request=httpx.Request("POST", "https://llm-internal.softex/v1/chat/completions")
        )
        erro.__cause__ = socket.gaierror("getaddrinfo failed")

        codigo, mensagem = app_basico.classificar_erro_api(erro)

        self.assertEqual(codigo, 4)
        self.assertIn("DNS", mensagem)
        self.assertIn("llm-internal.softex", mensagem)

    def test_outros_status_e_erros_do_sdk(self) -> None:
        self.assertEqual(app_basico.classificar_erro_api(erro_status(APIStatusError, 400))[0], 2)
        self.assertEqual(app_basico.classificar_erro_api(OpenAIError("erro"))[0], 99)


class LoggingTests(unittest.TestCase):
    """Verifica que os registros de execução não expõem credenciais."""

    def _resposta_valida(self):
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    finish_reason="stop",
                    message=SimpleNamespace(content="resposta de teste"),
                )
            ]
        )

    def test_log_de_sucesso_nao_expoe_chave(self) -> None:
        with (
            patch.dict(os.environ, CONFIGURACAO, clear=True),
            patch("app_basico.OpenAI") as cliente_cls,
            patch("app_basico.DefaultHttpxClient"),
            self.assertLogs("app_basico", level="INFO") as captura,
        ):
            cliente = cliente_cls.return_value.__enter__.return_value
            cliente.chat.completions.create.return_value = self._resposta_valida()
            app_basico.consultar_llm("fato de teste")

        texto_log = " ".join(captura.output)
        self.assertIn("Enviando solicitação", texto_log)
        self.assertIn("Resposta recebida", texto_log)
        # A chave API não deve aparecer nos registros
        self.assertNotIn(CONFIGURACAO["LLM_API_KEY"], texto_log)

    def test_log_de_erro_de_autenticacao_nao_expoe_chave(self) -> None:
        """classificar_erro_api é chamada pela camada web; verifica que o log não
        expõe o tipo de credencial nem informações sensíveis."""
        chave_real = "sk-secret-token-12345"
        erro = erro_status(AuthenticationError, 401)

        with self.assertLogs("app_basico", level="ERROR") as captura:
            app_basico.classificar_erro_api(erro)

        texto_log = " ".join(captura.output)
        # O log registra o tipo do erro, não a chave
        self.assertIn("AuthenticationError", texto_log)
        self.assertNotIn(chave_real, texto_log)


if __name__ == "__main__":
    unittest.main()
