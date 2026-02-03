# Turibot - Sistema de Processamento de PDFs Previdenciários

Sistema automatizado para processamento de documentos previdenciários (CNIS + Receita Federal).

## 📋 Funcionalidades

✅ **Extração Inteligente**
- Busca automática por assinatura "TIAGO TOZZI NUNES"
- Extração de páginas CNIS (NIT + dados previdenciários)
- Extração de páginas da Receita Federal

✅ **Geração de Múltiplos Arquivos**
- `{NOME}_completo.json` - JSON completo com todos os dados
- `{NOME}_cnis.json` - Apenas dados do CNIS
- `{NOME}_receita.json` - Apenas dados da Receita Federal
- `{NOME}_explicacoes.txt` - Explicações em texto plano

✅ **Filtro Automático**
- PDFs sem "TIAGO" → movidos para `output/desclassificados/`
- Geração de log explicativo para cada arquivo desclassificado

✅ **Organização Automática**
- Criação de pasta por cliente
- Arquivos renomeados com nome do cliente
- Backup do PDF original

---

## 🚀 Como Usar

### Modo Python (Desenvolvimento)

```bash
# 1. Instalar dependências
pip install -r requirements.txt

# 2. Colocar PDFs na pasta input/
# 3. Executar
python -m pdf_reader.main
```

### Modo Executável (Distribuição)

```bash
# 1. Gerar executável
python build.py

# 2. Copiar Turibot.exe para onde quiser
# 3. Criar pasta 'input' ao lado do EXE
# 4. Colocar PDFs na pasta 'input'
# 5. Executar Turibot.exe
```

---

## 📁 Estrutura de Saída

```
output/
├── CLIENTE_1/
│   ├── CLIENTE_1.pdf                    # PDF consolidado
│   ├── CLIENTE_1_completo.json          # JSON completo
│   ├── CLIENTE_1_cnis.json              # Dados CNIS
│   ├── CLIENTE_1_receita.json           # Dados Receita
│   ├── CLIENTE_1_explicacoes.txt        # Explicações
│   └── ORIGINAL_CLIENTE_1.pdf           # Backup original
├── CLIENTE_2/
│   └── ...
└── desclassificados/
    ├── arquivo_sem_tiago.pdf
    └── arquivo_sem_tiago_motivo.txt
```

---

## ⚙️ Configuração

### AWS Textract (Recomendado)
Para melhor precisão na extração de tabelas:

1. Configure credenciais AWS:
```bash
aws configure
```

2. Permissões necessárias: `textract:DetectDocumentText`, `textract:AnalyzeDocument`

### Fallback (Tesseract)
Se AWS não estiver disponível, o sistema usa Tesseract automaticamente.

---

## 🔧 Build do Executável

O script `build.py` gera um executável único com TODAS as dependências:

```bash
python build.py
```

**Inclui automaticamente:**
- ✅ Poppler (conversão PDF para imagem)
- ✅ Tessdata (OCR português)
- ✅ Todas as bibliotecas Python

**Executável gerado:** `dist/Turibot.exe`

---

## 📊 Valores Calculados

A tabela da Receita Federal calcula automaticamente:

- ✅ `total_remuneracao_empregado` (coluna 7)
- ✅ `total_valor_retido` (coluna 10 - Total Contribuições)

---

## 🐛 Solução de Problemas

**Erro: "TIAGO TOZZI NUNES não encontrado"**
→ O PDF será movido automaticamente para `output/desclassificados/`

**Erro: "OCR não disponível"**
→ Configure AWS Textract ou instale Tesseract

**Executável muito grande**
→ Normal! Inclui Poppler (~100MB) e todas as dependências

---

## 📝 Logs

Logs são salvos em `logs/pdf_reader_YYYYMMDD_HHMMSS.log`

---

## 🏗️ Estrutura do Projeto

```
Turibot/
├── pdf_reader/
│   ├── main.py              # Ponto de entrada
│   ├── pdf_processor.py     # Processador principal
│   ├── json_extractor.py    # Extração para JSON
│   ├── textract_ocr.py      # OCR com AWS Textract
│   └── search_utils.py      # Utilitários de busca
├── poppler/                 # Binários Poppler
├── tessdata/                # Dados Tesseract (português)
├── input/                   # PDFs para processar
├── output/                  # Resultados
├── build.py                 # Script de build
└── requirements.txt         # Dependências
```

---

## 📄 Licença

Uso interno.
