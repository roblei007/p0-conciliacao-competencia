import logging
import os

from dotenv import load_dotenv
from flask import Flask, render_template, request
from openai import OpenAIError

from app_basico import (
    ConfigurationError,
    InvalidResponseError,
    classificar_erro_api,
    consultar_llm,
)

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def index() -> str | tuple[str, int]:
    fato = ""
    resposta = None
    erro = None
    status = 200

    if request.method == "POST":
        fato = request.form.get("fato", "").strip()
        if not fato:
            logger.warning("Envio recusado: fato operacional vazio.")
            erro = "Descreva o fato operacional."
            status = 400
        else:
            logger.info("Processando solicitação (tamanho da entrada: %d caracteres).", len(fato))
            try:
                resposta = consultar_llm(fato)
                logger.info("Sugestão gerada com sucesso.")
            except ConfigurationError as excecao:
                logger.error("Erro de configuração: %s", excecao)
                erro = f"Erro de configuração: {excecao}"
                status = 500
            except InvalidResponseError as excecao:
                logger.error("Resposta inválida da LLM: %s", excecao)
                erro = f"Erro na resposta da LLM: {excecao}"
                status = 502
            except OpenAIError as excecao:
                codigo, mensagem = classificar_erro_api(excecao)
                logger.error("Erro do serviço LLM (código %s): %s", codigo, mensagem)
                erro = f"Erro no serviço LLM: {mensagem}"
                status = 503 if codigo == 4 else 502

    return render_template("index.html", fato=fato, resposta=resposta, erro=erro), status


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
