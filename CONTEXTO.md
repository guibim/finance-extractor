# CONTEXTO.md — Extrator Financeiro Local

## Visão geral

Aplicação desktop de uso interno para extração de dados financeiros a partir de arquivos PDF ou imagem (JPG, PNG, WEBP). O usuário faz upload do arquivo via interface web local (Flask rodando em localhost), o sistema extrai o texto bruto (pdfplumber para PDF nativo, EasyOCR para imagem/PDF escaneado) e envia esse texto para um modelo local via Ollama, que retorna os dados estruturados em JSON. O resultado é exibido em uma tabela editável no browser, com opção de exportar CSV ou copiar TSV para colar diretamente no Google Sheets.

Não há chamadas a APIs externas. Tudo roda offline na máquina local.

---

## Stack

| Camada | Tecnologia |
|---|---|
| Interface | Flask + HTML/CSS/JS (Jinja2 templates) |
| Extração PDF texto nativo | pdfplumber |
| OCR (imagem / PDF escaneado) | EasyOCR |
| Modelo de linguagem local | Ollama — modelo phi4-mini |
| Comunicação com Ollama | requests (HTTP para localhost:11434) |
| Exportação | csv (stdlib) + clipboard via JS |
| Empacotamento | PyInstaller (.exe) |
| Inicialização | .bat (sobe Ollama + abre o .exe) |

---

## Estrutura de pastas

```
extrator-financeiro/
├── app/
│   ├── main.py                  # entrypoint Flask
│   ├── extractor.py             # lógica de extração (pdfplumber + EasyOCR)
│   ├── ollama_client.py         # chamadas HTTP para Ollama local
│   ├── exporter.py              # geração de CSV e TSV
│   └── templates/
│       └── index.html           # interface única (upload + tabela)
│   └── static/
│       └── style.css
├── uploads/                     # pasta temporária para arquivos recebidos (gitignored)
├── exports/                     # CSVs gerados
├── requirements.txt
├── build.bat                    # compila o .exe com PyInstaller
├── iniciar.bat                  # sobe Ollama + abre o app
└── CONTEXTO.md                  # este arquivo
```

---

## Fluxo de execução

### 1. Inicialização (`iniciar.bat`)

```bat
@echo off
echo Iniciando Ollama...
start "" ollama serve

echo Aguardando Ollama carregar...
timeout /t 5 /nobreak > nul

echo Iniciando aplicacao...
start "" extrator-financeiro.exe

echo Tudo pronto. Acesse http://localhost:5000 no browser.
```

O `.bat` faz três coisas: sobe o servidor Ollama em background, aguarda 5 segundos para o modelo estar disponível, e abre o `.exe` da aplicação Flask.

### 2. Fluxo da aplicação

```
[Usuário abre http://localhost:5000]
        ↓
[Faz upload de PDF ou imagem]
        ↓
[Backend detecta o tipo do arquivo]
        ├── PDF com texto nativo → pdfplumber extrai texto
        └── Imagem ou PDF escaneado → EasyOCR extrai texto
        ↓
[Texto bruto enviado para Ollama (phi4-mini)]
[Prompt estruturado solicita JSON com campos financeiros]
        ↓
[Ollama retorna JSON com lista de itens]
        ↓
[Frontend renderiza tabela editável]
        ↓
[Usuário revisa e corrige campos se necessário]
        ↓
[Exporta CSV ou copia TSV para colar no Google Sheets]
```

---

## Detecção de tipo de arquivo

```python
# extractor.py

import fitz  # PyMuPDF — usado apenas para checar se o PDF tem texto nativo
import pdfplumber
import easyocr
from pathlib import Path

SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

def extract_text(filepath: str) -> str:
    path = Path(filepath)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        text = extract_from_pdf(filepath)
        if len(text.strip()) > 50:
            return text
        else:
            # PDF provavelmente escaneado — usa OCR
            return extract_from_pdf_ocr(filepath)

    elif suffix in SUPPORTED_IMAGE_EXTENSIONS:
        return extract_from_image(filepath)

    else:
        raise ValueError(f"Tipo de arquivo não suportado: {suffix}")


def extract_from_pdf(filepath: str) -> str:
    """Extrai texto de PDF com texto nativo via pdfplumber."""
    text_parts = []
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)


def extract_from_image(filepath: str) -> str:
    """Extrai texto de imagem via EasyOCR."""
    reader = easyocr.Reader(["pt", "en"], gpu=False)
    results = reader.readtext(filepath, detail=0, paragraph=True)
    return "\n".join(results)


def extract_from_pdf_ocr(filepath: str) -> str:
    """Converte páginas do PDF em imagem e aplica EasyOCR."""
    import fitz
    doc = fitz.open(filepath)
    reader = easyocr.Reader(["pt", "en"], gpu=False)
    all_text = []
    for page in doc:
        pix = page.get_pixmap(dpi=200)
        img_bytes = pix.tobytes("png")
        results = reader.readtext(img_bytes, detail=0, paragraph=True)
        all_text.append("\n".join(results))
    return "\n\n".join(all_text)
```

---

## Prompt para o Ollama

O prompt é enviado como mensagem `user` com o texto extraído embutido. O modelo deve retornar **apenas JSON válido**, sem nenhum texto antes ou depois.

```python
# ollama_client.py

import requests
import json

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "phi4-mini"

SYSTEM_PROMPT = """Você é um extrator de dados financeiros. 
Receberá texto bruto extraído de documentos (notas fiscais, extratos, recibos, boletos, contratos).
Sua tarefa é identificar todos os itens financeiros presentes e retornar SOMENTE um JSON válido.
Não adicione explicações, markdown, ou qualquer texto fora do JSON.

O JSON deve seguir exatamente este formato:
{
  "itens": [
    {
      "data": "DD/MM/AAAA ou vazio se não encontrado",
      "descricao": "descrição do item ou transação",
      "categoria": "uma de: Receita | Despesa | Fornecedor | Serviço | Imposto | Salário | Outros",
      "valor": 0.00,
      "tipo": "entrada ou saida",
      "confianca": 0.0
    }
  ],
  "documento": "tipo do documento identificado (ex: Nota Fiscal, Extrato Bancário, Recibo)",
  "observacoes": "qualquer informação relevante que não se encaixou nos itens"
}

Regras:
- valor sempre como número float, sem símbolo de moeda
- tipo: 'entrada' para recebimentos/receitas, 'saida' para pagamentos/despesas
- confianca: float de 0.0 a 1.0 indicando sua certeza sobre aquele item
- se não encontrar nenhum item financeiro, retorne itens como lista vazia
- datas sempre no formato DD/MM/AAAA
- descricao em português, limpa e legível
"""

def query_ollama(raw_text: str) -> dict:
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Extraia os dados financeiros do seguinte texto:\n\n{raw_text}"}
        ],
        "stream": False,
        "options": {
            "temperature": 0.1,      # baixo — queremos consistência, não criatividade
            "num_predict": 2048
        }
    }

    response = requests.post(OLLAMA_URL, json=payload, timeout=120)
    response.raise_for_status()

    content = response.json()["message"]["content"].strip()

    # Remove possíveis blocos markdown que o modelo adicione por engano
    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]

    return json.loads(content)


def check_ollama_available() -> bool:
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=3)
        return r.status_code == 200
    except Exception:
        return False
```

---

## Backend Flask

```python
# main.py

import os
import uuid
from flask import Flask, request, jsonify, render_template, send_file
from werkzeug.utils import secure_filename
from extractor import extract_text
from ollama_client import query_ollama, check_ollama_available
from exporter import generate_csv, generate_tsv

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = "uploads"
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB
ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png", "webp"}

os.makedirs("uploads", exist_ok=True)
os.makedirs("exports", exist_ok=True)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def index():
    ollama_ok = check_ollama_available()
    return render_template("index.html", ollama_ok=ollama_ok)


@app.route("/extrair", methods=["POST"])
def extrair():
    if "arquivo" not in request.files:
        return jsonify({"erro": "Nenhum arquivo enviado"}), 400

    file = request.files["arquivo"]
    if not file or not allowed_file(file.filename):
        return jsonify({"erro": "Tipo de arquivo não suportado"}), 400

    filename = secure_filename(f"{uuid.uuid4()}_{file.filename}")
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)

    try:
        raw_text = extract_text(filepath)
        if not raw_text.strip():
            return jsonify({"erro": "Não foi possível extrair texto do arquivo"}), 422

        resultado = query_ollama(raw_text)
        return jsonify(resultado)

    except Exception as e:
        return jsonify({"erro": str(e)}), 500

    finally:
        # Remove o arquivo após processamento
        if os.path.exists(filepath):
            os.remove(filepath)


@app.route("/exportar/csv", methods=["POST"])
def exportar_csv():
    dados = request.json.get("itens", [])
    caminho = generate_csv(dados)
    return send_file(caminho, as_attachment=True, download_name="extrato_financeiro.csv")


@app.route("/exportar/tsv", methods=["POST"])
def exportar_tsv():
    dados = request.json.get("itens", [])
    tsv_string = generate_tsv(dados)
    return jsonify({"tsv": tsv_string})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
```

---

## Exportação

```python
# exporter.py

import csv
import io
import os
from datetime import datetime

CAMPOS = ["data", "descricao", "categoria", "tipo", "valor", "confianca"]
CABECALHO = ["Data", "Descrição", "Categoria", "Tipo", "Valor (R$)", "Confiança"]


def generate_csv(itens: list) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    caminho = os.path.join("exports", f"extrato_{timestamp}.csv")
    with open(caminho, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=CAMPOS, extrasaction="ignore")
        writer.writerow(dict(zip(CAMPOS, CABECALHO)))
        writer.writerows(itens)
    return caminho


def generate_tsv(itens: list) -> str:
    """Retorna string TSV para colar direto no Google Sheets via Ctrl+V."""
    linhas = ["\t".join(CABECALHO)]
    for item in itens:
        linha = [
            str(item.get("data", "")),
            str(item.get("descricao", "")),
            str(item.get("categoria", "")),
            str(item.get("tipo", "")),
            str(item.get("valor", "")).replace(".", ","),  # formato BR para Sheets
            f"{float(item.get('confianca', 0)) * 100:.0f}%"
        ]
        linhas.append("\t".join(linha))
    return "\n".join(linhas)
```

---

## Interface (index.html)

A interface deve ser uma página única com três seções em sequência:

### Seção 1 — Upload
- Área de drag-and-drop para o arquivo (PDF, JPG, PNG, WEBP)
- Indicador de status do Ollama (verde = disponível, vermelho = offline)
- Botão "Extrair dados" que dispara o POST para `/extrair`
- Loading spinner enquanto processa

### Seção 2 — Tabela de resultados
- Aparece após extração bem-sucedida
- Colunas: Data | Descrição | Categoria | Tipo | Valor | Confiança
- Todos os campos editáveis diretamente na tabela (inputs inline)
- Linhas com confiança < 0.75 destacadas em amarelo claro (requer revisão)
- Botão para deletar linha
- Botão para adicionar linha manualmente
- Cards de resumo acima da tabela: total de entradas, total de saídas, saldo

### Seção 3 — Exportação
- Botão "Copiar TSV" — chama `/exportar/tsv` e copia para clipboard via `navigator.clipboard.writeText()`
- Botão "Baixar CSV" — chama `/exportar/csv` e faz download do arquivo
- Instrução visual: "Cole no Google Sheets com Ctrl+V"

### Comportamento JS
- Ao clicar "Extrair dados": desabilita o botão, exibe spinner, faz fetch POST para `/extrair`
- Se retornar erro: exibe mensagem de erro amigável com o motivo
- Tabela é gerenciada como array JS em memória — edições na tabela atualizam o array
- Ao exportar: serializa o array atual (com edições) e envia para o backend

---

## requirements.txt

```
flask>=3.0.0
pdfplumber>=0.11.0
easyocr>=1.7.0
PyMuPDF>=1.24.0
requests>=2.31.0
werkzeug>=3.0.0
```

---

## build.bat — Compilar o .exe

```bat
@echo off
echo Instalando dependencias...
pip install -r requirements.txt
pip install pyinstaller

echo Compilando .exe...
pyinstaller --onefile ^
  --name extrator-financeiro ^
  --add-data "app/templates;templates" ^
  --add-data "app/static;static" ^
  --hidden-import easyocr ^
  --hidden-import pdfplumber ^
  app/main.py

echo Concluido. O .exe esta em dist/extrator-financeiro.exe
pause
```

---

## iniciar.bat — Uso diário

```bat
@echo off
echo Iniciando Ollama com phi4-mini...
start "" ollama serve

echo Aguardando Ollama inicializar (5s)...
timeout /t 5 /nobreak > nul

echo Iniciando Extrator Financeiro...
start "" dist\extrator-financeiro.exe

echo.
echo Acesse: http://localhost:5000
echo Para encerrar: feche a janela do app e execute "ollama stop" no terminal.
```

---

## Configurações do Ollama

Antes do primeiro uso, baixar o modelo uma vez:

```bash
ollama pull phi4-mini
```

O modelo ocupa ~2.5 GB em disco. Na inicialização, o Ollama carrega o modelo na RAM (~2.5 GB de DDR5). Com 64 GB disponíveis, o impacto é irrelevante.

Para encerrar o Ollama ao fim do trabalho:

```bash
ollama stop phi4-mini
# ou simplesmente fechar o processo ollama no Gerenciador de Tarefas
```

---

## Tipos de documento suportados (casos de uso prioritários)

O sistema deve funcionar bem com os seguintes documentos, sem necessidade de templates específicos:

- Notas fiscais eletrônicas (NF-e) — PDF gerado pelo sistema fiscal
- Recibos e comprovantes de pagamento — PDF ou foto
- Extratos bancários — PDF gerado pelo banco
- Boletos — PDF ou imagem
- Contratos com valores — PDF texto nativo
- Planilhas impressas em PDF com dados financeiros

---

## Limitações conhecidas e comportamento esperado

| Situação | Comportamento |
|---|---|
| PDF com texto nativo | Extração perfeita via pdfplumber, Ollama estrutura com alta confiança |
| Imagem com boa iluminação e texto nítido | EasyOCR extrai bem, Ollama estrutura com confiança média-alta |
| Imagem torta, baixa resolução ou fundo complexo | OCR pode errar — campos ficam com confiança baixa, destacados para revisão manual |
| Documento sem dados financeiros identificáveis | Ollama retorna lista vazia, app exibe aviso |
| Ollama offline no momento do upload | App exibe banner de erro antes de tentar, orientando a verificar se o bat foi executado |
| Arquivo > 20 MB | Bloqueado no backend com mensagem clara |

---

## Instruções para o Codex

Implemente todos os arquivos descritos acima. Siga rigorosamente:

1. A estrutura de pastas definida na seção "Estrutura de pastas"
2. O código Python de `extractor.py`, `ollama_client.py`, `exporter.py` e `main.py` conforme especificado — adapte apenas onde necessário para compatibilidade de versão de biblioteca
3. O `index.html` deve ser uma página única, sem frameworks JS externos — apenas HTML, CSS e JavaScript vanilla
4. O CSS deve ser limpo, profissional e funcional — sem dependências externas
5. A tabela de resultados deve ser 100% editável inline antes da exportação
6. Linhas com `confianca < 0.75` devem ter fundo `#FFFBEA` (amarelo claro) como indicador visual de revisão necessária
7. O `build.bat` e o `iniciar.bat` devem funcionar em Windows 10/11 sem modificações
8. Não use banco de dados — estado em memória no frontend (array JS) é suficiente
9. Não use Docker, virtualenv obrigatório, ou qualquer dependência que não seja pip-instalável
10. O `.exe` gerado deve abrir o browser automaticamente em `http://localhost:5000` ao iniciar
