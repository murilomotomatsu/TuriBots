# -*- coding: utf-8 -*-
"""
TuriBaixador - DevTools JavaScript Injector
Injects JavaScript code into Chrome DevTools console via win32gui.

O DevTools deve estar em janela separada (undocked) para funcionar corretamente.
"""

import time
from typing import Optional

import pyperclip
import keyboard  # Global keyboard control

from engine.window_manager import (
    find_chrome_with_pje,
    find_chrome_windows,
    focus_window,
    send_f12,
    send_string,
    send_enter,
    send_ctrl_v,
    wait_for_window,
    send_key,
    get_all_windows,
)
from config import TYPING_DELAY, STEP_TIMEOUT, POLL_INTERVAL, DEVTOOLS_TITLE_PATTERNS, CHROME_CLASS_NAMES
import win32con
import win32gui


def find_devtools_window() -> Optional[int]:
    """
    Find an open DevTools window (separate/undocked window).
    
    Returns:
        Window handle or None if not found
    """
    for hwnd, title, class_name in get_all_windows():
        if class_name in CHROME_CLASS_NAMES:
            title_lower = title.lower()
            for pattern in DEVTOOLS_TITLE_PATTERNS:
                if pattern.lower() in title_lower:
                    return hwnd
    return None


class DevToolsInjector:
    """
    Handles JavaScript injection into Chrome DevTools console.
    
    O DevTools deve estar configurado como janela separada (undocked).
    """
    
    def __init__(self, logger=None):
        """
        Initialize the injector.
        
        Args:
            logger: TuriLogger instance for logging
        """
        self.logger = logger
        self.chrome_hwnd: Optional[int] = None
        self.devtools_hwnd: Optional[int] = None
    
    def _log(self, level: str, message: str):
        """Log a message if logger is available."""
        if self.logger:
            getattr(self.logger, level)(message)
        else:
            print(f"[{level.upper()}] {message}")
    
    def ensure_chrome_ready(self) -> bool:
        """
        Ensure Chrome with PJe is open and accessible.
        
        Returns:
            True if Chrome is ready
        """
        self.chrome_hwnd = find_chrome_with_pje()
        if not self.chrome_hwnd:
            self._log("error", "Chrome com PJe não encontrado. Por favor, abra o navegador na página do PJe.")
            # Show all Chrome windows for debugging
            chrome_windows = find_chrome_windows()
            if chrome_windows:
                self._log("info", f"Janelas Chrome encontradas ({len(chrome_windows)}):")
                for hwnd, title in chrome_windows:
                    self._log("info", f"  - {title[:60]}...")
            return False
        
        title = win32gui.GetWindowText(self.chrome_hwnd)
        self._log("info", f"Chrome encontrado: {title[:50]}...")
        return True
    
    def open_devtools(self) -> bool:
        """
        Open/find DevTools window (must be undocked/separate window).
        
        Returns:
            True if DevTools window is found
        """
        # Check if already open
        self.devtools_hwnd = find_devtools_window()
        if self.devtools_hwnd:
            title = win32gui.GetWindowText(self.devtools_hwnd)
            self._log("success", f"DevTools encontrado: {title[:40]}...")
            return True
        
        # Try to open DevTools via F12
        if not self.chrome_hwnd:
            if not self.ensure_chrome_ready():
                return False
        
        self._log("info", "Abrindo DevTools (F12)...")
        focus_window(self.chrome_hwnd)
        time.sleep(0.5)
        
        # Send F12 using keyboard library (more reliable)
        keyboard.press_and_release('f12')
        time.sleep(2.0)  # Wait for DevTools to open
        
        # Check again for DevTools window
        self.devtools_hwnd = find_devtools_window()
        if self.devtools_hwnd:
            title = win32gui.GetWindowText(self.devtools_hwnd)
            self._log("success", f"DevTools aberto: {title[:40]}...")
            return True
        
        # If still not found, DevTools might be docked
        self._log("warning", "DevTools não encontrado como janela separada.")
        self._log("warning", "Por favor, desancore o DevTools: clique nos 3 pontos > 'Undock into separate window'")
        
        # List all Chrome windows for debugging
        self._log("info", "Janelas Chrome disponíveis:")
        for hwnd, title, cn in get_all_windows():
            if cn in CHROME_CLASS_NAMES:
                self._log("info", f"  [{hwnd}] {title[:60]}")
        
        return False
    
    def focus_console(self, skip_focus: bool = False) -> bool:
        """
        Focus the DevTools console panel.
        
        Args:
            skip_focus: If True, skip ALL focus logic (F12 already set up everything)
        
        Returns:
            True if console is focused
        """
        # When skip_focus=True, F12 already focused the correct DevTools - do nothing
        if skip_focus:
            return True
        
        if not self.devtools_hwnd:
            if not self.open_devtools():
                return False
        
        focus_window(self.devtools_hwnd)
        time.sleep(0.3)
        
        # Press Escape to close any dialogs/panels
        keyboard.press_and_release('escape')
        time.sleep(0.1)
        
        self._log("info", "Console focado")
        return True
    
    def inject_script(self, js_code: str, use_clipboard: bool = True, skip_focus: bool = False) -> bool:
        """
        Inject JavaScript code into the DevTools console.
        
        Args:
            js_code: JavaScript code to inject
            use_clipboard: Use clipboard for longer scripts (recommended)
            skip_focus: If True, skip focusing the window (already focused by F12)
            
        Returns:
            True if injection was attempted
        """
        if not self.focus_console(skip_focus=skip_focus):
            return False
        
        self._log("info", f"Injetando script ({len(js_code)} chars)...")
        
        # Small delay to ensure console is ready
        time.sleep(0.3)
        
        if use_clipboard:
            # Use clipboard for reliability with long scripts
            pyperclip.copy(js_code)
            time.sleep(0.1)
            
            # Ctrl+V to paste
            keyboard.press_and_release('ctrl+v')
            time.sleep(0.3)
        else:
            # Type the script (slower)
            keyboard.write(js_code, delay=TYPING_DELAY)
        
        return True
    
    def execute(self, js_code: str, skip_focus: bool = False) -> bool:
        """
        Inject JavaScript and execute it (press Enter).
        
        Args:
            js_code: JavaScript code to execute
            skip_focus: If True, skip focusing the window (already focused by F12)
            
        Returns:
            True if execution was triggered
        """
        if not self.inject_script(js_code, skip_focus=skip_focus):
            return False
        
        time.sleep(0.1)
        keyboard.press_and_release('enter')
        time.sleep(0.2)
        
        self._log("success", "Script executado")
        return True
    
    def execute_and_wait(
        self,
        js_code: str,
        wait_time: float = 2.0
    ) -> bool:
        """
        Execute JavaScript and wait a fixed time.
        
        Args:
            js_code: JavaScript code to execute
            wait_time: Time to wait after execution
            
        Returns:
            True if executed
        """
        if not self.execute(js_code):
            return False
        
        time.sleep(wait_time)
        return True
    
    def clear_console(self) -> bool:
        """
        Clear the DevTools console.
        
        Returns:
            True if successful
        """
        if self.devtools_hwnd:
            focus_window(self.devtools_hwnd)
            time.sleep(0.2)
            keyboard.press_and_release('ctrl+l')
            return True
        return False


# Convenience functions
def get_injector(logger=None) -> DevToolsInjector:
    """Create a new DevToolsInjector instance."""
    return DevToolsInjector(logger=logger)


if __name__ == "__main__":
    # Test the injector
    print("=" * 50)
    print("TuriBaixador - Teste do DevTools Injector")
    print("=" * 50)
    print()
    print("IMPORTANTE: O DevTools deve estar em JANELA SEPARADA!")
    print("Se estiver ancorado, clique nos 3 pontos > Undock into separate window")
    print()
    
    injector = DevToolsInjector()
    
    if injector.ensure_chrome_ready():
        print("✓ Chrome com PJe encontrado")
        
        if injector.open_devtools():
            print("✓ DevTools encontrado")
            
            input("\nPressione Enter para testar injeção de script...")
            
            # Test injection
            test_script = "console.log('🚀 TuriBaixador conectado!');"
            if injector.execute(test_script):
                print("✓ Script executado - verifique o console do DevTools")
            else:
                print("✗ Falha ao executar script")
        else:
            print("✗ DevTools não encontrado como janela separada")
    else:
        print("✗ Chrome com PJe não encontrado")
