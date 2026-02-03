# -*- coding: utf-8 -*-
"""
TuriBaixador - Window Manager
Win32 API functions for Chrome and DevTools window detection and control.
"""

import time
from typing import Optional, List, Tuple

import win32gui
import win32con
import win32api
import win32process

from config import CHROME_CLASS_NAMES, DEVTOOLS_TITLE_PATTERNS


def enum_windows_callback(hwnd: int, results: List[Tuple[int, str, str]]) -> bool:
    """
    Callback for EnumWindows that collects visible windows.
    
    Args:
        hwnd: Window handle
        results: List to append results to
        
    Returns:
        True to continue enumeration
    """
    if win32gui.IsWindowVisible(hwnd):
        title = win32gui.GetWindowText(hwnd)
        class_name = win32gui.GetClassName(hwnd)
        if title:  # Only include windows with titles
            results.append((hwnd, title, class_name))
    return True


def get_all_windows() -> List[Tuple[int, str, str]]:
    """
    Get all visible windows with their handles, titles, and class names.
    
    Returns:
        List of (hwnd, title, class_name) tuples
    """
    results = []
    win32gui.EnumWindows(enum_windows_callback, results)
    return results


def find_chrome_windows() -> List[Tuple[int, str]]:
    """
    Find all Chrome browser windows.
    
    Returns:
        List of (hwnd, title) tuples for Chrome windows
    """
    chrome_windows = []
    for hwnd, title, class_name in get_all_windows():
        if class_name in CHROME_CLASS_NAMES:
            chrome_windows.append((hwnd, title))
    return chrome_windows


def find_chrome_with_pje() -> Optional[int]:
    """
    Find Chrome window that has PJe open.
    
    Returns:
        Window handle or None if not found
    """
    for hwnd, title in find_chrome_windows():
        title_lc = title.lower()
        # Exclude DevTools windows explicitly
        is_devtools = any(p.lower() in title_lc for p in DEVTOOLS_TITLE_PATTERNS)
        if is_devtools:
            continue
            
        if "pje" in title_lc or "trf3" in title_lc or "1ª região" in title_lc or "justiça federal" in title_lc or "detalhe" in title_lc:
            return hwnd
    return None


def find_devtools_window() -> Optional[int]:
    """
    Find an open DevTools window.
    
    Returns:
        Window handle or None if not found
    """
    for hwnd, title, class_name in get_all_windows():
        if class_name in CHROME_CLASS_NAMES:
            for pattern in DEVTOOLS_TITLE_PATTERNS:
                if pattern.lower() in title.lower():
                    return hwnd
    return None


def focus_window(hwnd: int) -> bool:
    """
    Bring a window to the foreground and focus it.
    
    Args:
        hwnd: Window handle
        
    Returns:
        True if successful
    """
    try:
        # Check if window is minimized
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        
        # Bring to foreground
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.1)
        return True
    except Exception as e:
        print(f"Error focusing window: {e}")
        return False


def get_window_rect(hwnd: int) -> Tuple[int, int, int, int]:
    """
    Get window rectangle (left, top, right, bottom).
    
    Args:
        hwnd: Window handle
        
    Returns:
        Tuple of (left, top, right, bottom)
    """
    return win32gui.GetWindowRect(hwnd)


def send_key(hwnd: int, key_code: int, scan_code: int = 0):
    """
    Send a single key press to a window.
    
    Args:
        hwnd: Window handle
        key_code: Virtual key code
        scan_code: Scan code (optional)
    """
    # Key down
    lparam_down = (scan_code << 16) | 1
    win32api.PostMessage(hwnd, win32con.WM_KEYDOWN, key_code, lparam_down)
    time.sleep(0.05)
    
    # Key up
    lparam_up = (scan_code << 16) | 0xC0000001
    win32api.PostMessage(hwnd, win32con.WM_KEYUP, key_code, lparam_up)
    time.sleep(0.05)


def send_f12(hwnd: int):
    """
    Send F12 key to open DevTools.
    
    Args:
        hwnd: Window handle
    """
    send_key(hwnd, win32con.VK_F12, 0x58)


def send_char(hwnd: int, char: str):
    """
    Send a single character to a window via WM_CHAR.
    
    Args:
        hwnd: Window handle
        char: Character to send
    """
    win32api.PostMessage(hwnd, win32con.WM_CHAR, ord(char), 0)


def send_string(hwnd: int, text: str, delay: float = 0.01):
    """
    Send a string to a window character by character.
    
    Args:
        hwnd: Window handle
        text: String to send
        delay: Delay between characters in seconds
    """
    for char in text:
        send_char(hwnd, char)
        time.sleep(delay)


def send_enter(hwnd: int):
    """
    Send Enter key to a window.
    
    Args:
        hwnd: Window handle
    """
    send_key(hwnd, win32con.VK_RETURN, 0x1C)


def send_ctrl_v(hwnd: int):
    """
    Send Ctrl+V (paste) to a window.
    
    Args:
        hwnd: Window handle
    """
    # Ctrl down
    win32api.PostMessage(hwnd, win32con.WM_KEYDOWN, win32con.VK_CONTROL, 0)
    time.sleep(0.05)
    
    # V key
    send_key(hwnd, ord('V'), 0x2F)
    
    # Ctrl up
    win32api.PostMessage(hwnd, win32con.WM_KEYUP, win32con.VK_CONTROL, 0xC0000001)
    time.sleep(0.05)


def get_child_windows(hwnd: int) -> List[Tuple[int, str, str]]:
    """
    Get all child windows of a parent window.
    
    Args:
        hwnd: Parent window handle
        
    Returns:
        List of (child_hwnd, title, class_name) tuples
    """
    children = []
    
    def callback(child_hwnd, _):
        title = win32gui.GetWindowText(child_hwnd)
        class_name = win32gui.GetClassName(child_hwnd)
        children.append((child_hwnd, title, class_name))
        return True
    
    win32gui.EnumChildWindows(hwnd, callback, None)
    return children


def wait_for_window(
    finder_func,
    timeout: float = 60.0,
    poll_interval: float = 0.5
) -> Optional[int]:
    """
    Wait for a window to appear.
    
    Args:
        finder_func: Function that returns hwnd or None
        timeout: Maximum time to wait in seconds
        poll_interval: Time between checks in seconds
        
    Returns:
        Window handle or None if timeout
    """
    start_time = time.time()
    while time.time() - start_time < timeout:
        hwnd = finder_func()
        if hwnd:
            return hwnd
        time.sleep(poll_interval)
    return None


if __name__ == "__main__":
    # Test window detection
    print("=== Chrome Windows ===")
    for hwnd, title in find_chrome_windows():
        print(f"  {hwnd}: {title}")
    
    print("\n=== PJe Window ===")
    pje_hwnd = find_chrome_with_pje()
    if pje_hwnd:
        print(f"  Found: {pje_hwnd} - {win32gui.GetWindowText(pje_hwnd)}")
    else:
        print("  Not found")
    
    print("\n=== DevTools Window ===")
    devtools_hwnd = find_devtools_window()
    if devtools_hwnd:
        print(f"  Found: {devtools_hwnd} - {win32gui.GetWindowText(devtools_hwnd)}")
    else:
        print("  Not found")
