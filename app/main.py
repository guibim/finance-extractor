from __future__ import annotations

import os
import sys
import threading
import uuid
import webbrowser
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from exporter import generate_csv, generate_tsv
from extractor import (
    SUPPORTED_IMAGE_EXTENSIONS,
    SUPPORTED_TEXT_EXTENSIONS,
    extract_text,
)
from ollama_client import MODEL, check_ollama_available, query_ollama


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


configure_stdio()

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = Path.cwd()
UPLOAD_FOLDER = PROJECT_DIR / "uploads"
EXPORT_FOLDER = PROJECT_DIR / "exports"
APP_HOST = "127.0.0.1"
APP_PORT = int(os.environ.get("PORT", "5000"))
APP_URL = f"http://localhost:{APP_PORT}"
ALLOWED_EXTENSIONS = {
    "pdf",
    *(extension.lstrip(".") for extension in SUPPORTED_IMAGE_EXTENSIONS),
    *(extension.lstrip(".") for extension in SUPPORTED_TEXT_EXTENSIONS),
}


def resource_path(relative_path: str) -> str:
    if getattr(sys, "frozen", False):
        base_path = Path(getattr(sys, "_MEIPASS"))
        return os.fspath(base_path / relative_path)
    return os.fspath(BASE_DIR / relative_path)


app = Flask(
    __name__,
    template_folder=resource_path("templates"),
    static_folder=resource_path("static"),
)
app.config["UPLOAD_FOLDER"] = os.fspath(UPLOAD_FOLDER)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024


def ensure_runtime_dirs() -> None:
    UPLOAD_FOLDER.mkdir(exist_ok=True)
    EXPORT_FOLDER.mkdir(exist_ok=True)


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.errorhandler(RequestEntityTooLarge)
def handle_large_file(_: RequestEntityTooLarge):
    return jsonify({"erro": "Arquivo maior que 20 MB. Envie um arquivo menor."}), 413


@app.route("/")
def index():
    return render_template(
        "index.html",
        ollama_ok=check_ollama_available(),
        model=MODEL,
        allowed_extensions=sorted(ALLOWED_EXTENSIONS),
    )


@app.route("/status")
def status():
    return jsonify({"ollama_ok": check_ollama_available(), "model": MODEL})


@app.route("/extrair", methods=["POST"])
def extrair():
    if not check_ollama_available():
        return (
            jsonify(
                {
                    "erro": (
                        "Ollama offline. Abra o iniciar.bat ou execute 'ollama serve' "
                        "antes de extrair."
                    )
                }
            ),
            503,
        )

    if "arquivo" not in request.files:
        return jsonify({"erro": "Nenhum arquivo enviado."}), 400

    file = request.files["arquivo"]
    if not file or not file.filename:
        return jsonify({"erro": "Nenhum arquivo selecionado."}), 400

    if not allowed_file(file.filename):
        return jsonify({"erro": "Tipo de arquivo nao suportado."}), 400

    original_name = secure_filename(file.filename)
    filename = secure_filename(f"{uuid.uuid4()}_{original_name}")
    filepath = UPLOAD_FOLDER / filename
    file.save(filepath)

    try:
        raw_text = extract_text(os.fspath(filepath))
        if not raw_text.strip():
            return jsonify({"erro": "Nao foi possivel extrair texto do arquivo."}), 422

        resultado = query_ollama(raw_text)
        return jsonify(resultado)

    except Exception as exc:
        return jsonify({"erro": str(exc)}), 500

    finally:
        if filepath.exists():
            filepath.unlink()


@app.route("/exportar/csv", methods=["POST"])
def exportar_csv():
    payload = request.get_json(silent=True) or {}
    dados = payload.get("itens", [])
    caminho = generate_csv(dados)
    return send_file(
        caminho,
        as_attachment=True,
        download_name="extrato_financeiro.csv",
        mimetype="text/csv",
    )


@app.route("/exportar/tsv", methods=["POST"])
def exportar_tsv():
    payload = request.get_json(silent=True) or {}
    dados = payload.get("itens", [])
    tsv_string = generate_tsv(dados)
    return jsonify({"tsv": tsv_string})


def open_browser() -> None:
    webbrowser.open_new(APP_URL)


if __name__ == "__main__":
    ensure_runtime_dirs()
    threading.Timer(1.0, open_browser).start()
    app.run(host=APP_HOST, port=APP_PORT, debug=False)
