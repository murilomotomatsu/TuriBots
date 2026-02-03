# -*- coding: utf-8 -*-
"""
Test script to diagnose DevTools injection issues.
"""

import time
import ctypes
from ctypes import wintypes
import win32gui
import win32con
import win32api
import pyperclip

# ===== Window Detection =====
CHROME_CLASS_NAMES = ["Chrome_WidgetWin_1", "Chrome_WidgetWin_0"]

def get_all_windows():
    """Get all visible windows."""
    results = []
    def callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            class_name = win32gui.GetClassName(hwnd)
            if title:
                results.append((hwnd, title, class_name))
        return True
    win32gui.EnumWindows(callback, None)
    return results

def find_devtools_window():
    """Find DevTools window."""
    for hwnd, title, class_name in get_all_windows():
        if class_name in CHROME_CLASS_NAMES:
            if title.lower().startswith("devtools"):
                return hwnd, title
    return None, None

# ===== SendInput Structures =====
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002

class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))
    ]

class INPUT(ctypes.Structure):
    class _INPUT(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT)]
    _fields_ = [
        ("type", wintypes.DWORD),
        ("_input", _INPUT)
    ]

def send_key_input(vk_code, key_up=False):
    """Send a key using SendInput."""
    extra = ctypes.pointer(ctypes.c_ulong(0))
    inp = INPUT(type=INPUT_KEYBOARD, _input=INPUT._INPUT(
        ki=KEYBDINPUT(
            wVk=vk_code,
            wScan=0,
            dwFlags=KEYEVENTF_KEYUP if key_up else 0,
            time=0,
            dwExtraInfo=extra
        )
    ))
    result = ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))
    return result

def test_sendinput_paste():
    """Test Ctrl+V using SendInput."""
    print("\n=== Testando Ctrl+V com SendInput ===")
    
    # Find DevTools
    hwnd, title = find_devtools_window()
    if not hwnd:
        print("❌ DevTools não encontrado!")
        print("\nJanelas Chrome encontradas:")
        for h, t, c in get_all_windows():
            if c in CHROME_CLASS_NAMES:
                print(f"  - {h}: {t[:60]}")
        return
    
    print(f"✓ DevTools encontrado: {hwnd}")
    print(f"  Título: {title}")
    
    # Focus DevTools
    print("\n[1] Focando janela do DevTools...")
    try:
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.3)
        
        # Verify focus
        focused = win32gui.GetForegroundWindow()
        if focused == hwnd:
            print("✓ Janela focada com sucesso")
        else:
            focused_title = win32gui.GetWindowText(focused)
            print(f"⚠ Janela focada diferente: {focused_title}")
    except Exception as e:
        print(f"❌ Erro ao focar: {e}")
        return
    
    # Copy test text to clipboard
    test_text = "console.log('TESTE SENDINPUT!');"
    print(f"\n[2] Copiando para clipboard: {test_text}")
    pyperclip.copy(test_text)
    time.sleep(0.1)
    
    # Verify clipboard
    clipboard_content = pyperclip.paste()
    print(f"  Clipboard contém: {clipboard_content[:50]}")
    
    # Send Ctrl+V
    print("\n[3] Enviando Ctrl+V via SendInput...")
    
    # Press Ctrl
    r1 = send_key_input(win32con.VK_CONTROL)
    print(f"  Ctrl down: {r1}")
    time.sleep(0.05)
    
    # Press V
    r2 = send_key_input(ord('V'))
    print(f"  V down: {r2}")
    time.sleep(0.05)
    
    # Release V
    r3 = send_key_input(ord('V'), key_up=True)
    print(f"  V up: {r3}")
    time.sleep(0.05)
    
    # Release Ctrl
    r4 = send_key_input(win32con.VK_CONTROL, key_up=True)
    print(f"  Ctrl up: {r4}")
    
    time.sleep(0.5)
    
    # Send Enter
    print("\n[4] Enviando Enter...")
    r5 = send_key_input(win32con.VK_RETURN)
    print(f"  Enter down: {r5}")
    time.sleep(0.05)
    r6 = send_key_input(win32con.VK_RETURN, key_up=True)
    print(f"  Enter up: {r6}")
    
    print("\n✓ Teste concluído. Verifique o console do DevTools.")
    print("  Se nada apareceu, o problema é com SendInput não funcionando.")

def test_wm_paste():
    """Test using WM_PASTE message."""
    print("\n=== Testando WM_PASTE (método alternativo) ===")
    
    hwnd, title = find_devtools_window()
    if not hwnd:
        print("❌ DevTools não encontrado!")
        return
    
    print(f"✓ DevTools: {hwnd}")
    
    # Focus
    win32gui.SetForegroundWindow(hwnd)
    time.sleep(0.3)
    
    # Copy to clipboard
    test_text = "console.log('TESTE WM_PASTE!');"
    pyperclip.copy(test_text)
    
    # Try WM_PASTE
    WM_PASTE = 0x0302
    print("Enviando WM_PASTE...")
    win32api.SendMessage(hwnd, WM_PASTE, 0, 0)
    
    time.sleep(0.5)
    print("Verifique o DevTools.")

def test_keybd_event():
    """Test using keybd_event (older API)."""
    print("\n=== Testando keybd_event (API legada) ===")
    
    hwnd, title = find_devtools_window()
    if not hwnd:
        print("❌ DevTools não encontrado!")
        return
    
    print(f"✓ DevTools: {hwnd}")
    
    # Focus
    win32gui.SetForegroundWindow(hwnd)
    time.sleep(0.3)
    
    # Copy to clipboard
    test_text = "console.log('TESTE KEYBD_EVENT!');"
    pyperclip.copy(test_text)
    time.sleep(0.1)
    
    print("Enviando Ctrl+V via keybd_event...")
    
    # Ctrl down
    ctypes.windll.user32.keybd_event(win32con.VK_CONTROL, 0, 0, 0)
    time.sleep(0.05)
    
    # V down
    ctypes.windll.user32.keybd_event(ord('V'), 0, 0, 0)
    time.sleep(0.05)
    
    # V up
    ctypes.windll.user32.keybd_event(ord('V'), 0, 2, 0)  # KEYEVENTF_KEYUP = 2
    time.sleep(0.05)
    
    # Ctrl up
    ctypes.windll.user32.keybd_event(win32con.VK_CONTROL, 0, 2, 0)
    time.sleep(0.3)
    
    print("Enviando Enter...")
    ctypes.windll.user32.keybd_event(win32con.VK_RETURN, 0, 0, 0)
    time.sleep(0.05)
    ctypes.windll.user32.keybd_event(win32con.VK_RETURN, 0, 2, 0)
    
    print("✓ Verifique o DevTools.")

if __name__ == "__main__":
    print("=" * 60)
    print("TESTE DE INJEÇÃO NO DEVTOOLS")
    print("=" * 60)
    print("\nPré-requisitos:")
    print("1. Chrome aberto com PJe")
    print("2. DevTools aberto como JANELA SEPARADA")
    print("3. Console do DevTools selecionado")
    print("\nO teste vai focar o DevTools e tentar colar um comando.")
    
    input("\nPressione Enter para iniciar o teste com SendInput...")
    test_sendinput_paste()
    
    input("\nPressione Enter para testar com keybd_event...")
    test_keybd_event()
    
    print("\n" + "=" * 60)
    print("TESTES CONCLUÍDOS")
    print("=" * 60)
