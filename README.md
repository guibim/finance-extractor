# Finance Extractor

Aplicacao desktop/local para extrair dados financeiros de PDFs, imagens e arquivos textuais. O app roda em `localhost` com Flask, extrai texto com `pdfplumber`/EasyOCR e usa o Ollama local com o modelo `phi4-mini` para estruturar os dados em JSON.

## Recursos do MVP

- Upload de PDF, imagem (`jpg`, `jpeg`, `png`, `webp`) e arquivos textuais simples.
- Extracao de texto de PDF nativo com `pdfplumber`.
- OCR de imagens e PDFs escaneados com EasyOCR.
- Estruturacao offline via Ollama (`phi4-mini`).
- Tabela editavel no navegador.
- Destaque para linhas com baixa confianca.
- Exportacao em CSV e TSV para Google Sheets/Excel.

## Requisitos

- Windows 10/11.
- Python 3.11+.
- Ollama instalado.
- Modelo local:

```bat
ollama pull phi4-mini
```

## Rodar em modo desenvolvimento

Instale as dependencias:

```bat
cd "C:\Repo local\extractor"
python -m pip install -r requirements.txt
```

Inicie o Ollama:

```bat
ollama serve
```

Em outro terminal, rode o app:

```bat
python app\main.py
```

Acesse:

```text
http://localhost:5000
```

## Gerar o executavel

```bat
cd "C:\Repo local\extractor"
build.bat
```

O executavel sera gerado em:

```text
dist\Extractor.exe
```

## Uso diario

Depois de compilar:

```bat
iniciar.bat
```

O script tenta iniciar o Ollama, abre o Extractor e disponibiliza a interface em:

```text
http://localhost:5000
```

## Observacoes

- O processamento e local/offline; nao ha chamadas a APIs externas.
- O primeiro uso do OCR pode demorar porque o EasyOCR precisa carregar/baixar modelos.
- `dist/`, `build/` e arquivos exportados nao entram no Git porque sao gerados localmente.
