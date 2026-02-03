# -*- coding: utf-8 -*-
"""
TuriBaixador - Configuration Constants
"""

import os
import sys

# Paths - handle PyInstaller frozen executable
if getattr(sys, 'frozen', False):
    # Running as PyInstaller bundle - use executable's directory
    BASE_DIR = os.path.dirname(sys.executable)
else:
    # Running as normal Python script
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
PROCESSOS_FILE = os.path.join(BASE_DIR, "processos.json")
LOG_FILE = os.path.join(BASE_DIR, "automation.log")

# Ensure downloads directory exists
os.makedirs(DOWNLOADS_DIR, exist_ok=True)

# Timeouts (in seconds)
STEP_TIMEOUT = 60  # 1 minute per step
POLL_INTERVAL = 0.5  # Check every 500ms
TYPING_DELAY = 0.02  # Delay between keystrokes

# Chrome Window Detection
CHROME_CLASS_NAMES = [
    "Chrome_WidgetWin_1",
    "Chrome_WidgetWin_0",
]

# DevTools detection - expanded patterns
DEVTOOLS_TITLE_PATTERNS = [
    "DevTools",
    "Developer Tools",
    "Ferramentas do desenvolvedor",
    "Ferramentas de desenvolvedor",
    "Ferramentas",
    "- DevTools",
    "Chrome DevTools",
]

# PJe URLs
PJE_TRF3_URL = "https://pje1g.trf3.jus.br/pje/Processo/ConsultaProcesso/listView.seam"
PJE_TRF1_URL = "https://pje1g.trf1.jus.br/pje/Processo/ConsultaProcesso/listView.seam"

# PJe Selectors (escaped for JavaScript)
SELECTORS = {
    "TRF3": {
        "sequencial": "#fPP\\:numeroProcesso\\:numeroSequencial",
        "digito": "#fPP\\:numeroProcesso\\:numeroDigitoVerificador",
        "ano": "#fPP\\:numeroProcesso\\:Ano",
        "justica": "#fPP\\:numeroProcesso\\:ramoJustica",
        "tribunal": "#fPP\\:numeroProcesso\\:respectivoTribunal",
        "orgao": "#fPP\\:numeroProcesso\\:NumeroOrgaoJustica",
        "search_button": "#fPP\\:searchProcessos",
        "result_link": "td.rich-table-cell a.btn-link",
        "download_menu": "a.btn-menu-abas.dropdown-toggle[title*='Download']",
        "download_button": "input[value='Download']",
    },
    "TRF1": {
        "sequencial": "#fPP\\:numeroProcesso\\:numeroSequencial",
        "digito": "#fPP\\:numeroProcesso\\:numeroDigitoVerificador",
        "ano": "#fPP\\:numeroProcesso\\:Ano",
        "justica": "#fPP\\:numeroProcesso\\:ramoJustica",
        "tribunal": "#fPP\\:numeroProcesso\\:respectivoTribunal",
        "orgao": "#fPP\\:numeroProcesso\\:NumeroOrgaoJustica",
        "search_button": "#fPP\\:searchProcessos",
        "result_link": "td.rich-table-cell a.btn-link",
        "download_button": "#navbar\\:downloadProcesso",
    }
}

# UI Colors
COLORS = {
    "bg": "#1a1a2e",
    "fg": "#eaeaea",
    "accent": "#4a90d9",
    "success": "#4ade80",
    "warning": "#fbbf24",
    "error": "#f87171",
    "pending": "#94a3b8",
    "processing": "#60a5fa",
}
