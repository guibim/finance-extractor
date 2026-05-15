from __future__ import annotations

import csv
import os
from datetime import datetime
from pathlib import Path
from typing import Any


CAMPOS = ["data", "descricao", "categoria", "tipo", "valor", "confianca"]
CABECALHO = ["Data", "Descrição", "Categoria", "Tipo", "Valor (R$)", "Confiança"]
EXPORT_DIR = Path("exports")


def generate_csv(itens: list[dict[str, Any]]) -> str:
    EXPORT_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    caminho = EXPORT_DIR / f"extrato_{timestamp}.csv"

    with caminho.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=CAMPOS, extrasaction="ignore")
        writer.writerow(dict(zip(CAMPOS, CABECALHO)))
        writer.writerows(_normalize_items(itens))

    return os.fspath(caminho.resolve())


def generate_tsv(itens: list[dict[str, Any]]) -> str:
    """Retorna string TSV para colar direto no Google Sheets via Ctrl+V."""
    linhas = ["\t".join(CABECALHO)]
    for item in _normalize_items(itens):
        linha = [
            item["data"],
            item["descricao"],
            item["categoria"],
            item["tipo"],
            _format_number_br(item["valor"]),
            _format_confidence(item["confianca"]),
        ]
        linhas.append("\t".join(linha))
    return "\n".join(linhas)


def _normalize_items(itens: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized = []
    for item in itens:
        normalized.append(
            {
                "data": str(item.get("data", "")).strip(),
                "descricao": str(item.get("descricao", "")).strip(),
                "categoria": str(item.get("categoria", "")).strip(),
                "tipo": str(item.get("tipo", "")).strip(),
                "valor": _coerce_float(item.get("valor", 0)),
                "confianca": _coerce_float(item.get("confianca", 0)),
            }
        )
    return normalized


def _coerce_float(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)

    text = str(value or "0").strip().replace("R$", "").replace(" ", "")
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", ".")

    try:
        return float(text)
    except ValueError:
        return 0.0


def _format_number_br(value: Any) -> str:
    number = _coerce_float(value)
    return f"{number:.2f}".replace(".", ",")


def _format_confidence(value: Any) -> str:
    return f"{_coerce_float(value) * 100:.0f}%"
