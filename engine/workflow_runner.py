# -*- coding: utf-8 -*-
"""
TuriBaixador - Workflow Runner
Downloads PDFs via HTTP requests with browser cookies.
"""

import json
import time
import threading
import os
import requests
import re
import keyboard
import pyperclip
from typing import List, Optional, Callable
from enum import Enum
from dataclasses import dataclass

from engine.devtools_injector import DevToolsInjector, find_devtools_window
from engine.window_manager import find_chrome_with_pje, focus_window, find_chrome_windows, get_all_windows
from utils.parser import parse_processo
from config import PROCESSOS_FILE, DOWNLOADS_DIR, SELECTORS, PJE_TRF1_URL, PJE_TRF3_URL, DEVTOOLS_TITLE_PATTERNS, CHROME_CLASS_NAMES
import win32gui


class ProcessStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCESS = "success"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass
class ProcessItem:
    numero: str
    status: ProcessStatus = ProcessStatus.PENDING
    error_message: str = ""
    attempts: int = 0


class WorkflowRunner:
    """Downloads PJe processes using HTTP requests with browser cookies."""
    
    # =====================================================
    # FASE 1: Página de Pesquisa (Setup + Fill + Search + Wait + Click)
    # =====================================================
    JS_PHASE1_SEARCH = '''
    (async function(numero, selectors) {{
        // Setup
        window._turiReady = true;
        window.confirm = function() {{ return true; }};
        window.alert = function() {{ return; }};
        
        console.log('[TuriBaixador] === FASE 1: PESQUISA ===' );
        
        // Step 1: Fill form fields
        console.log('[TuriBaixador] Preenchendo campos...');
        const clean = numero.replace(/[^0-9]/g, '');
        const fields = {{
            [selectors.sequencial]: clean.substring(0, 7),
            [selectors.digito]: clean.substring(7, 9),
            [selectors.ano]: clean.substring(9, 13),
            [selectors.justica]: clean.substring(13, 14).length > 0 ? clean.substring(13, 14) : '4',
            [selectors.tribunal]: clean.substring(14, 16).length > 0 ? clean.substring(14, 16) : '01',
            [selectors.orgao]: clean.substring(16, 20)
        }};
        for (const [sel, val] of Object.entries(fields)) {{
            const el = document.querySelector(sel);
            if (el) {{ 
                el.value = val; 
                el.dispatchEvent(new Event('input', {{bubbles:true}})); 
            }}
        }}
        console.log('[TuriBaixador] Campos preenchidos');
        
        // Step 2: Click search button
        await new Promise(r => setTimeout(r, 500));
        const btn = document.querySelector(selectors.search_button);
        if (!btn) {{
            console.error('[TuriBaixador] Botão de pesquisa não encontrado!');
            return false;
        }}
        console.log('[TuriBaixador] Clicando pesquisar...');
        btn.click();
        
        // Step 3: Wait for result to appear (up to 60s)
        console.log('[TuriBaixador] Aguardando resultado (até 60s)...');
        for (let i = 0; i < 120; i++) {{
            await new Promise(r => setTimeout(r, 500));
            const link = document.querySelector(selectors.result_link);
            if (link) {{
                console.log('[TuriBaixador] Resultado encontrado após ' + ((i+1)*0.5) + 's');
                
                // Step 4: Click the result
                await new Promise(r => setTimeout(r, 300));
                console.log('[TuriBaixador] Clicando no resultado...');
                link.click();
                console.log('[TuriBaixador] === FASE 1 COMPLETA ===');
                return true;
            }}
        }}
        
        console.error('[TuriBaixador] Timeout: resultado não encontrado');
        return false;
    }})('{numero}', {selectors_json});
    '''
    
    # =====================================================
    # FASE 2: Página do Processo (Setup + Verify + Wait Download + Click)
    # =====================================================
    JS_PHASE2_PROCESS = '''
    (async function(selectors) {{
        // Setup
        window._turiReady = true;
        window.confirm = function() {{ return true; }};
        window.alert = function() {{ return; }};
        
        console.log('[TuriBaixador] === FASE 2: PROCESSO ===');
        
        // Step 1: Wait for page to load
        console.log('[TuriBaixador] Aguardando página carregar...');
        for (let i = 0; i < 40; i++) {{
            await new Promise(r => setTimeout(r, 500));
            const btn = document.querySelector(selectors.download_button);
            if (btn) {{
                console.log('[TuriBaixador] Botão Download encontrado após ' + ((i+1)*0.5) + 's');
                btn.click();
                console.log('[TuriBaixador] === FASE 2 COMPLETA ===');
                return true;
            }}
            // Fallback for TRF3 which might need a menu click first if button not visible
            if (selectors.download_menu) {{
                const menu = document.querySelector(selectors.download_menu);
                if (menu) {{
                   console.log('[TuriBaixador] Menu detectado, clicando...');
                   menu.click();
                }}
            }}
        }}
        
        console.error('[TuriBaixador] Timeout: botão Download não encontrado');
        return false;
    }})({selectors_json});
    '''
    
    # =====================================================
    # FASE 3: Página do PDF (Setup + Extract Info to Clipboard)
    # =====================================================
    JS_PHASE3_PDF = '''
    (function() {
        // Setup
        window._turiReady = true;
        window.confirm = function() { return true; };
        window.alert = function() { return; };
        
        console.log('[TuriBaixador] === FASE 3: PDF ===');
        
        const info = {
            url: window.location.href,
            cookies: document.cookie,
            userAgent: navigator.userAgent
        };
        const json = JSON.stringify(info);
        
        // Create a temporary textarea, select its content and copy
        const textarea = document.createElement('textarea');
        textarea.value = json;
        textarea.style.position = 'fixed';
        textarea.style.left = '-9999px';
        document.body.appendChild(textarea);
        textarea.focus();
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
        
        console.log('[TuriBaixador] Info copiada para clipboard');
        console.log('[TuriBaixador] URL: ' + info.url);
        console.log('[TuriBaixador] === FASE 3 COMPLETA ===');
        return true;
    })();
    '''
    
    # =====================================================
    # Esperar página de pesquisa (volta)
    # =====================================================
    JS_WAIT_SEARCH_PAGE = '''
    (async function() {
        // Setup
        window._turiReady = true;
        window.confirm = function() { return true; };
        window.alert = function() { return; };
        
        console.log('[TuriBaixador] Aguardando página de pesquisa...');
        for (let i = 0; i < 60; i++) {
            await new Promise(r => setTimeout(r, 500));
            if (document.querySelector('#fPP\\\\:searchProcessos')) {
                console.log('[TuriBaixador] Página de pesquisa pronta');
                return true;
            }
        }
        return false;
    })();
    '''
    
    def __init__(self, logger=None, on_status_change: Optional[Callable] = None):
        self.logger = logger
        self.on_status_change = on_status_change
        self.injector = DevToolsInjector(logger=logger)
        self.session = requests.Session()
        
        self.queue: List[ProcessItem] = []
        self.current_index: int = 0
        self.is_running: bool = False
        self.is_paused: bool = False
        self.trf_type: str = "Auto"
        self._stop_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
    
    def _log(self, level: str, message: str):
        if self.logger:
            getattr(self.logger, level)(message)
        else:
            print(f"[{level.upper()}] {message}")
    
    def load_processos(self, file_path: str = PROCESSOS_FILE) -> bool:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                numeros = json.load(f)
            self.queue = [ProcessItem(numero=n) for n in numeros if parse_processo(n)]
            self._log("info", f"Carregados {len(self.queue)} processos")
            return True
        except Exception as e:
            self._log("error", f"Erro ao carregar processos: {e}")
            return False
    
    def _update_status(self, item: ProcessItem, status: ProcessStatus, error: str = ""):
        item.status = status
        item.error_message = error
        if self.on_status_change:
            self.on_status_change(item)
    
    def _remove_from_list(self, numero: str):
        """Remove processo from processos.json after successful download."""
        try:
            with open(PROCESSOS_FILE, 'r', encoding='utf-8') as f:
                processos = json.load(f)
            
            # Remove the processo from list
            processos = [p for p in processos if p != numero]
            
            with open(PROCESSOS_FILE, 'w', encoding='utf-8') as f:
                json.dump(processos, f, indent=4, ensure_ascii=False)
            
            self._log("info", f"Removido da lista: {numero}")
        except Exception as e:
            self._log("warning", f"Erro ao remover da lista: {e}")
    
    def _execute_step(self, script: str, description: str, wait_time: float = 0, skip_focus: bool = False) -> bool:
        self._log("info", description)
        if not self.injector.execute(script, skip_focus=skip_focus):
            self._log("error", f"FALHA: {description}")
            self._stop_event.set()
            return False
        if wait_time > 0:
            time.sleep(wait_time)
        return True
    
    def _detect_trf_type(self) -> str:
        """Detect TRF region from the Chrome window title."""
        if not self.injector.chrome_hwnd:
            return "TRF3" # Safe default
            
        title = win32gui.GetWindowText(self.injector.chrome_hwnd).lower()
        self._log("info", f"Detectando região pelo título: {title[:50]}...")
        
        if "trf1" in title or "1ª região" in title or "pje1g.trf1" in title:
            self._log("success", "Região detectada: TRF1")
            return "TRF1"
        elif "trf3" in title or "3ª região" in title or "pje1g.trf3" in title:
            self._log("success", "Região detectada: TRF3")
            return "TRF3"
            
        self._log("warning", "Região não identificada, usando TRF3 por padrão")
        return "TRF3"
        
    def _switch_devtools_to_current_tab(self, include_search_page: bool = False) -> bool:
        """Press F12 on Chrome to switch DevTools to current tab. Returns True if successful.
        
        Args:
            include_search_page: If True, also match the search page (for returning after cleanup)
        """
        self._log("info", "Trocando DevTools para aba atual...")
        
        chrome_found = False
        for hwnd, title in find_chrome_windows():
            title_lc = title.lower()
            # Exclude DevTools windows explicitly from being focused as the main browser
            is_devtools = any(p.lower() in title_lc for p in DEVTOOLS_TITLE_PATTERNS)
            if is_devtools:
                continue
                
            if ("pje" in title_lc or "processo" in title_lc or "federal" in title_lc or "download" in title_lc):
                # Skip the search page when looking for process/download tabs (unless include_search_page is True)
                if not include_search_page and "consulta" in title_lc and "detalhe" not in title_lc:
                    continue
                
                focus_window(hwnd)
                time.sleep(0.3)
                keyboard.press_and_release('f12')
                time.sleep(1.5)
                chrome_found = True
                break
        
        if not chrome_found:
            self._log("warning", "Nenhuma janela Chrome relevante encontrada")
            return False
        
        # CRITICAL: Update DevTools hwnd after F12 to ensure we inject in the correct window
        devtools_hwnd = find_devtools_window()
        if devtools_hwnd:
            self.injector.devtools_hwnd = devtools_hwnd
            self._log("success", "DevTools atualizado para aba atual")
            return True
        
        self._log("warning", "DevTools não encontrado após F12")
        return False
    
    def _press_enter_on_popup(self):
        """Press Enter to confirm popup - quick and efficient."""
        self._log("info", "Confirmando popup...")
        
        # Find and focus the Chrome window showing PJe
        for hwnd, title in find_chrome_windows():
            if "pje" in title.lower() or "consulta" in title.lower() or "processo" in title.lower():
                focus_window(hwnd)
                time.sleep(0.1)
                break
        
        # Press Enter 3 times quickly
        for i in range(3):
            keyboard.press_and_release('enter')
            time.sleep(0.1)
    
    def _close_extra_tabs_safely(self):
        """Close extra tabs but NEVER close the search page (Consulta Processos)."""
        SEARCH_PAGE_PATTERN = "consulta processos"
        
        # Close up to 3 extra tabs
        for _ in range(3):
            time.sleep(0.5)
            
            # Get the current foreground window title
            fg_hwnd = win32gui.GetForegroundWindow()
            title = win32gui.GetWindowText(fg_hwnd).lower()
            
            # If foreground window is the search page, we are done
            if SEARCH_PAGE_PATTERN in title:
                self._log("info", "Aba de pesquisa detectada - parando fechamento")
                break
            
            # If it's a Chrome window but NOT the search page, close it
            is_chrome = False
            for hwnd, _, class_name in get_all_windows():
                if hwnd == fg_hwnd and class_name in CHROME_CLASS_NAMES:
                    is_chrome = True
                    break
            
            if is_chrome:
                self._log("info", f"Fechando aba extra: {title[:40]}...")
                keyboard.press_and_release('ctrl+w')
            else:
                # If foreground is not Chrome, maybe wait or stop
                break
    
    def _download_pdf_via_requests(self, processo_numero: str) -> bool:
        """Download PDF using requests with browser cookies."""
        try:
            # Get clipboard content (should have PDF info from JS)
            time.sleep(1.0)
            clipboard_content = pyperclip.paste()
            
            try:
                info = json.loads(clipboard_content)
                url = info.get('url', '')
                cookies_str = info.get('cookies', '')
                user_agent = info.get('userAgent', '')
            except:
                self._log("error", "Falha ao parsear info do PDF")
                return False
            
            if not url or 'download' not in url.lower():
                self._log("error", f"URL inválida: {url[:50]}...")
                return False
            
            # Parse cookies
            cookies = {}
            for cookie in cookies_str.split('; '):
                if '=' in cookie:
                    key, value = cookie.split('=', 1)
                    cookies[key] = value
            
            headers = {
                'User-Agent': user_agent,
                'Accept': 'application/pdf,*/*',
                'Accept-Language': 'pt-BR,pt;q=0.9,en;q=0.8',
                'Referer': 'https://pje1g.trf3.jus.br/',
            }
            
            # Clean processo number for filename
            clean_numero = processo_numero.replace('.', '').replace('-', '').replace('/', '')
            filename = f"{processo_numero}.pdf"
            
            self._log("info", f"Baixando via HTTP: {filename}...")
            
            response = self.session.get(
                url,
                headers=headers,
                cookies=cookies,
                stream=True,
                timeout=120,
                verify=False  # Disable SSL verification for gov sites
            )
            
            if response.status_code != 200:
                self._log("error", f"Erro HTTP {response.status_code}")
                return False
            
            os.makedirs(DOWNLOADS_DIR, exist_ok=True)
            filepath = os.path.join(DOWNLOADS_DIR, filename)
            
            # Log the full path for debugging
            self._log("info", f"Salvando em: {filepath}")
            
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            size_mb = os.path.getsize(filepath) / (1024 * 1024)
            self._log("success", f"Baixado: {filename} ({size_mb:.2f} MB)")
            return True
            
        except Exception as e:
            self._log("error", f"Erro no download: {e}")
            return False
    
    def _process_single(self, item: ProcessItem) -> bool:
        self._log("info", f"Processando: {item.numero}")
        self._update_status(item, ProcessStatus.PROCESSING)
        
        # Auto-detect TRF if requested
        trf_to_use = self.trf_type
        if trf_to_use == "Auto":
            trf_to_use = self._detect_trf_type()
            
        try:
            # PHASE 1: Fill + Search + Click
            selectors = SELECTORS.get(trf_to_use, SELECTORS["TRF3"])
            selectors_json = json.dumps(selectors)
            
            search_script = self.JS_PHASE1_SEARCH.format(
                numero=item.numero, 
                selectors_json=selectors_json
            )
            
            if not self._execute_step(search_script, f"Fase 1: Pesquisa {trf_to_use}...", wait_time=2.0):
                raise Exception("Falha na pesquisa")
            
            if self._stop_event.is_set():
                return False
            
            # Wait for process tab to open
            self._log("info", "Aguardando aba do processo abrir...")
            process_tab_found = False
            for i in range(30):  # 30 * 0.1s = 3s
                time.sleep(0.1)
                for hwnd, title in find_chrome_windows():
                    title_lc = title.lower()
                    # Exclude DevTools windows
                    is_devtools = any(p.lower() in title_lc for p in DEVTOOLS_TITLE_PATTERNS)
                    if is_devtools:
                        continue
                        
                    if "autos" in title_lc or "processo" in title_lc or "federal" in title_lc or "detalhe" in title_lc:
                        if "consulta" not in title_lc or "detalhe" in title_lc:
                            process_tab_found = True
                            self._log("info", f"Aba do processo encontrada: {title[:50]}...")
                            focus_window(hwnd)
                            time.sleep(0.1)
                            break
                if process_tab_found: break
            
            time.sleep(0.5)
            if not process_tab_found:
                self._log("warning", "Aba do processo não detectada, tentando continuar...")
            
            if not self._switch_devtools_to_current_tab():
                raise Exception("Falha ao trocar DevTools")
            
            # PHASE 2: Process page (Click Download)
            process_script = self.JS_PHASE2_PROCESS.format(selectors_json=selectors_json)
            if not self._execute_step(process_script, "Fase 2: Download...", wait_time=2.0, skip_focus=True):
                raise Exception("Falha na página do processo")
            
            if trf_to_use == "TRF1":
                # TRF1 has direct download behavior
                self._log("info", "TRF1: Download iniciado. Aguardando 5s...")
                time.sleep(5.0)
                
                # Close the process tab and any other extra tabs to return to search
                self._close_extra_tabs_safely()
                time.sleep(1.0)
                
                # Re-focus DevTools on the search page for the next item
                if not self._switch_devtools_to_current_tab(include_search_page=True):
                    self._log("warning", "Falha ao voltar para pesquisa no TRF1")
                
                self._update_status(item, ProcessStatus.SUCCESS)
                self._log("success", f"Concluído (TRF1): {item.numero}")
                self._remove_from_list(item.numero)
                return True

            # TRF3 Specific: Phase 3 PDF extraction
            if self._stop_event.is_set(): return False
            
            self._log("info", "TRF3: Aguardando aba do PDF...")
            pdf_tab_found = False
            for i in range(120):
                time.sleep(0.5)
                for hwnd, title in find_chrome_windows():
                    title_lc = title.lower()
                    # Exclude DevTools windows
                    is_devtools = any(p.lower() in title_lc for p in DEVTOOLS_TITLE_PATTERNS)
                    if is_devtools:
                        continue
                        
                    if "download" in title_lc or "pdf" in title_lc:
                        pdf_tab_found = True
                        focus_window(hwnd)
                        break
                if pdf_tab_found: break
            
            if not self._switch_devtools_to_current_tab():
                self._log("warning", "Não conseguiu trocar para PDF tab")
            
            if not self._execute_step(self.JS_PHASE3_PDF, "Fase 3: PDF (extrair info)...", wait_time=1.0, skip_focus=True):
                self._log("warning", "Falha ao extrair info do PDF")
            
            if not self._download_pdf_via_requests(item.numero):
                self._log("warning", "Download HTTP falhou, tentando Ctrl+S...")
                keyboard.press_and_release('ctrl+s')
                time.sleep(2.0)
                keyboard.press_and_release('enter')
                time.sleep(2.0)
            
            self._close_extra_tabs_safely()
            time.sleep(1.0)
            if not self._switch_devtools_to_current_tab():
                raise Exception("Falha ao voltar para pesquisa")
            
            self._update_status(item, ProcessStatus.SUCCESS)
            self._log("success", f"Concluído: {item.numero}")
            self._remove_from_list(item.numero)
            return True
            
        except Exception as e:
            self._update_status(item, ProcessStatus.ERROR, str(e))
            self._log("error", f"Erro: {e}")
            self._log("error", "Parando automação")
            self._stop_event.set()
            return False
    
    def _worker(self):
        self._log("info", "Worker iniciado")
        
        if not self.injector.ensure_chrome_ready():
            self._log("error", "Chrome não encontrado")
            self.is_running = False
            return
        
        if not self.injector.open_devtools():
            self._log("error", "DevTools não aberto")
            self.is_running = False
            return
        
        while self.current_index < len(self.queue) and not self._stop_event.is_set():
            while self.is_paused and not self._stop_event.is_set():
                time.sleep(0.5)
            
            if self._stop_event.is_set():
                break
            
            item = self.queue[self.current_index]
            if item.status == ProcessStatus.PENDING:
                self._process_single(item)
            
            self.current_index += 1
        
        self.is_running = False
        self._log("info", "Worker finalizado")
    
    def start(self):
        if self.is_running:
            return
        if not self.queue:
            self._log("error", "Fila vazia")
            return
        
        self.is_running = True
        self.is_paused = False
        self._stop_event.clear()
        
        self._worker_thread = threading.Thread(target=self._worker, daemon=True)
        self._worker_thread.start()
        self._log("info", "Automação iniciada")
    
    def pause(self):
        if self.is_running:
            self.is_paused = True
            self._log("info", "Pausada")
    
    def resume(self):
        if self.is_running and self.is_paused:
            self.is_paused = False
            self._log("info", "Retomada")
    
    def stop(self):
        self._stop_event.set()
        self.is_running = False
        self.is_paused = False
        self._log("info", "Parada")
    
    def reset(self):
        self.stop()
        self.current_index = 0
        for item in self.queue:
            item.status = ProcessStatus.PENDING
            item.error_message = ""
        self._log("info", "Resetada")
    
    def get_stats(self) -> dict:
        stats = {"total": len(self.queue), "pending": 0, "processing": 0, "success": 0, "error": 0}
        for item in self.queue:
            if item.status == ProcessStatus.PENDING:
                stats["pending"] += 1
            elif item.status == ProcessStatus.PROCESSING:
                stats["processing"] += 1
            elif item.status == ProcessStatus.SUCCESS:
                stats["success"] += 1
            elif item.status == ProcessStatus.ERROR:
                stats["error"] += 1
        return stats
    
    def add_processo(self, numero: str) -> bool:
        if parse_processo(numero):
            self.queue.append(ProcessItem(numero=numero))
            return True
        return False
