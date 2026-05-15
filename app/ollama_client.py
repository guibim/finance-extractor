from __future__ import annotations

import json
from json import JSONDecodeError
from typing import Any

import requests


OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_TAGS_URL = "http://localhost:11434/api/tags"
MODEL = "phi4-mini"
ITEM_KEYS = {"data", "descricao", "categoria", "valor", "tipo", "confianca"}

SYSTEM_PROMPT = """Voce e um extrator de dados financeiros.
Recebera texto bruto extraido de documentos (notas fiscais, extratos, recibos, boletos, contratos).
Sua tarefa e identificar todos os itens financeiros presentes e retornar SOMENTE um JSON valido.
Nao adicione explicacoes, markdown, ou qualquer texto fora do JSON.

O JSON deve seguir exatamente este formato:
{
  "itens": [
    {
      "data": "DD/MM/AAAA ou vazio se nao encontrado",
      "descricao": "descricao do item ou transacao",
      "categoria": "uma de: Receita | Despesa | Fornecedor | Servico | Imposto | Salario | Outros",
      "valor": 0.00,
      "tipo": "entrada ou saida",
      "confianca": 0.0
    }
  ],
  "documento": "tipo do documento identificado (ex: Nota Fiscal, Extrato Bancario, Recibo)",
  "observacoes": "qualquer informacao relevante que nao se encaixou nos itens"
}

Regras:
- a raiz do JSON deve sempre conter as chaves "itens", "documento" e "observacoes"
- nunca retorne um item financeiro diretamente na raiz do JSON
- cada recebimento, pagamento, taxa, imposto ou valor financeiro deve ser um objeto separado dentro de "itens"
- valor sempre como numero float, sem simbolo de moeda
- tipo: 'entrada' para recebimentos/receitas, 'saida' para pagamentos/despesas
- confianca: float de 0.0 a 1.0 indicando sua certeza sobre aquele item
- se nao encontrar nenhum item financeiro, retorne itens como lista vazia
- datas sempre no formato DD/MM/AAAA
- descricao em portugues, limpa e legivel
"""


def query_ollama(raw_text: str) -> dict[str, Any]:
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    "Extraia todos os dados financeiros do texto abaixo. "
                    "Crie um item separado para cada data, pagamento, recebimento, "
                    "fornecedor, imposto, taxa ou valor monetario identificado. "
                    "Nao resuma e nao omita valores.\n\n"
                    f"TEXTO:\n{raw_text}"
                ),
            },
        ],
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.1,
            "num_predict": 2048,
        },
    }

    response = requests.post(OLLAMA_URL, json=payload, timeout=120)
    response.raise_for_status()

    content = response.json()["message"]["content"].strip()
    return _parse_model_json(content)


def check_ollama_available() -> bool:
    try:
        response = requests.get(OLLAMA_TAGS_URL, timeout=3)
        return response.status_code == 200
    except requests.RequestException:
        return False


def _parse_model_json(content: str) -> dict[str, Any]:
    cleaned = _strip_markdown_fence(content)
    try:
        data = json.loads(cleaned)
    except JSONDecodeError as exc:
        try:
            data = _decode_first_json_object(cleaned)
        except ValueError:
            raise ValueError("O Ollama nao retornou JSON valido.") from exc

    if isinstance(data, list):
        data = {"itens": data, "documento": "", "observacoes": ""}

    if not isinstance(data, dict):
        raise ValueError("O Ollama retornou JSON em formato inesperado.")

    return _normalize_response(data)


def _strip_markdown_fence(content: str) -> str:
    if not content.startswith("```"):
        return content.strip()

    lines = content.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].startswith("```"):
        lines = lines[:-1]
    if lines and lines[0].strip().lower() == "json":
        lines = lines[1:]
    return "\n".join(lines).strip()


def _decode_first_json_object(content: str) -> Any:
    start = content.find("{")
    if start == -1:
        raise ValueError("O Ollama nao retornou JSON valido.")

    decoder = json.JSONDecoder()
    data, _ = decoder.raw_decode(content[start:])
    return data


def _normalize_response(data: dict[str, Any]) -> dict[str, Any]:
    itens = data.get("itens")

    if isinstance(itens, dict):
        itens = [itens]
    elif isinstance(itens, list):
        itens = itens
    elif ITEM_KEYS.intersection(data):
        itens = [_extract_item(data)]
    else:
        itens = []

    if not itens and ITEM_KEYS.intersection(data):
        itens = [_extract_item(data)]

    return {
        "itens": [item for item in itens if isinstance(item, dict)],
        "documento": str(data.get("documento", "")),
        "observacoes": str(data.get("observacoes", "")),
    }


def _extract_item(data: dict[str, Any]) -> dict[str, Any]:
    return {key: data.get(key, "") for key in ITEM_KEYS}
