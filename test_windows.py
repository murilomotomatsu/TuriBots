# -*- coding: utf-8 -*-
"""
Script de teste para identificar janelas do Chrome
Execute com: python test_windows.py
"""

import win32gui


def find_all_chrome_windows():
    """Find all Chrome windows and print their info."""
    chrome_class = "Chrome_WidgetWin_1"
    results = []
    
    def callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            cn = win32gui.GetClassName(hwnd)
            if cn == chrome_class:
                title = win32gui.GetWindowText(hwnd)
                if title:
                    results.append((hwnd, title))
        return True
    
    win32gui.EnumWindows(callback, None)
    return results


if __name__ == "__main__":
    print("=" * 60)
    print("🔍 Buscando janelas do Chrome...")
    print("=" * 60)
    print()
    
    windows = find_all_chrome_windows()
    
    if not windows:
        print("❌ Nenhuma janela do Chrome encontrada!")
    else:
        print(f"✅ Encontradas {len(windows)} janelas:\n")
        
        for hwnd, title in windows:
            # Check if looks like DevTools
            is_devtools = any(p.lower() in title.lower() for p in [
                "devtools", "developer tools", "ferramentas"
            ])
            indicator = "🔧 DevTools!" if is_devtools else ""
            
            print(f"  [{hwnd}] {title[:70]}")
            if is_devtools:
                print(f"         ^^^^ {indicator}")
            print()
    
    print("=" * 60)
    print("📌 Se o DevTools não aparece como janela separada:")
    print("   1. Abra o DevTools (F12)")
    print("   2. Clique nos 3 pontos verticais (menu)")
    print("   3. Escolha 'Undock into separate window'")
    print("=" * 60)
