# -*- coding: utf-8 -*-
"""
TuriBaixador - PDF Downloader
Downloads PDFs from PJe using requests with browser cookies.
"""

import requests
import os
import time
from typing import Optional
from config import DOWNLOADS_DIR


class PDFDownloader:
    """Downloads PDFs from PJe using extracted browser cookies."""
    
    def __init__(self, logger=None):
        self.logger = logger
        self.session = requests.Session()
        self.cookies = {}
        self.user_agent = ""
    
    def _log(self, level: str, message: str):
        if self.logger:
            getattr(self.logger, level)(message)
        else:
            print(f"[{level.upper()}] {message}")
    
    def set_cookies(self, cookies_str: str):
        """
        Set cookies from browser cookie string.
        
        Args:
            cookies_str: Cookie string from document.cookie
        """
        self.cookies = {}
        for cookie in cookies_str.split('; '):
            if '=' in cookie:
                key, value = cookie.split('=', 1)
                self.cookies[key] = value
        self._log("info", f"Cookies configurados: {len(self.cookies)} cookies")
    
    def set_user_agent(self, user_agent: str):
        """Set the user agent."""
        self.user_agent = user_agent
        self._log("info", f"User-Agent configurado")
    
    def download_pdf(self, url: str, filename: str) -> bool:
        """
        Download a PDF file.
        
        Args:
            url: URL of the PDF
            filename: Output filename (without path)
            
        Returns:
            True if successful
        """
        try:
            headers = {
                'User-Agent': self.user_agent or 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/pdf,*/*',
                'Accept-Language': 'pt-BR,pt;q=0.9,en;q=0.8',
            }
            
            self._log("info", f"Baixando: {filename}...")
            
            response = self.session.get(
                url,
                headers=headers,
                cookies=self.cookies,
                stream=True,
                timeout=120
            )
            
            if response.status_code != 200:
                self._log("error", f"Erro HTTP {response.status_code}")
                return False
            
            # Ensure downloads directory exists
            os.makedirs(DOWNLOADS_DIR, exist_ok=True)
            
            filepath = os.path.join(DOWNLOADS_DIR, filename)
            
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            size_mb = os.path.getsize(filepath) / (1024 * 1024)
            self._log("success", f"Baixado: {filename} ({size_mb:.2f} MB)")
            return True
            
        except requests.exceptions.Timeout:
            self._log("error", f"Timeout ao baixar {filename}")
            return False
        except Exception as e:
            self._log("error", f"Erro ao baixar: {e}")
            return False


# JavaScript to extract browser info
JS_GET_BROWSER_INFO = '''
(function() {
    const info = {
        cookies: document.cookie,
        userAgent: navigator.userAgent,
        url: window.location.href
    };
    console.log('__TURI_BROWSER_INFO__' + JSON.stringify(info));
    return info;
})();
'''

# JavaScript to get download URL after clicking download button
JS_INTERCEPT_DOWNLOAD = '''
(function() {
    // Override XMLHttpRequest to capture the download URL
    const originalXHR = window.XMLHttpRequest;
    window._turiDownloadUrl = null;
    
    window.XMLHttpRequest = function() {
        const xhr = new originalXHR();
        const originalOpen = xhr.open;
        
        xhr.open = function(method, url) {
            if (url && (url.includes('download') || url.includes('.pdf'))) {
                window._turiDownloadUrl = url;
                console.log('__TURI_DOWNLOAD_URL__' + url);
            }
            return originalOpen.apply(xhr, arguments);
        };
        
        return xhr;
    };
    
    console.log('[TuriBaixador] Interceptador de download ativado');
})();
'''

# JavaScript to get the session info needed for download
JS_GET_SESSION_INFO = '''
(function() {
    const info = {
        cookies: document.cookie,
        userAgent: navigator.userAgent,
        // Get any tokens from the page
        viewState: document.querySelector('input[name="javax.faces.ViewState"]')?.value || '',
        // Get the process ID from the current page
        processId: window.location.href.match(/idProcesso=(\d+)/)?.[1] || ''
    };
    console.log('__TURI_SESSION__' + JSON.stringify(info));
    return info;
})();
'''
