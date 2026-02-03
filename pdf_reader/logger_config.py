"""
Configuração de logging para o bot leitor de PDF.
Logs são exibidos no console e salvos em arquivo.
"""

import logging
import os
from datetime import datetime
from colorama import init, Fore, Style

# Inicializa colorama para Windows
init(autoreset=True)

# Callback global para GUI (se estiver rodando)
_gui_log_callback = None


def set_gui_log_callback(callback):
    """Define callback para enviar logs para GUI."""
    global _gui_log_callback
    _gui_log_callback = callback


def get_gui_log_callback():
    """Retorna o callback de GUI se existir."""
    global _gui_log_callback
    return _gui_log_callback


class GUIHandler(logging.Handler):
    """Handler que envia logs para a GUI via callback."""
    
    def emit(self, record):
        callback = get_gui_log_callback()
        if callback:
            try:
                # Formata a mensagem
                timestamp = datetime.now().strftime('%H:%M:%S')
                message = record.getMessage()
                
                # Determina o nível
                level = 'info'
                if record.levelno >= logging.ERROR:
                    level = 'error'
                elif record.levelno >= logging.WARNING:
                    level = 'warning'
                
                # Envia para a GUI
                callback(f"[{timestamp}] {message}", level)
            except Exception:
                pass  # Ignora erros no handler de GUI


class ColoredFormatter(logging.Formatter):
    """Formatter customizado com cores para o console."""
    
    COLORS = {
        logging.DEBUG: Fore.CYAN,
        logging.INFO: Fore.GREEN,
        logging.WARNING: Fore.YELLOW,
        logging.ERROR: Fore.RED,
        logging.CRITICAL: Fore.RED + Style.BRIGHT,
    }
    
    def format(self, record):
        color = self.COLORS.get(record.levelno, Fore.WHITE)
        
        # Formata a mensagem base
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        level = record.levelname
        message = record.getMessage()
        
        # Aplica cor
        formatted = f"{Fore.BLUE}[{timestamp}]{Style.RESET_ALL} {color}[{level}]{Style.RESET_ALL} {message}"
        return formatted


class FileFormatter(logging.Formatter):
    """Formatter para arquivo (sem cores)."""
    
    def format(self, record):
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        level = record.levelname
        message = record.getMessage()
        return f"[{timestamp}] [{level}] {message}"


def setup_logger(name: str = "PDFReader", log_dir: str = None) -> logging.Logger:
    """
    Configura e retorna um logger com handlers para console e arquivo.
    
    Args:
        name: Nome do logger
        log_dir: Diretório para salvar logs (padrão: ./logs)
    
    Returns:
        Logger configurado
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    
    # Remove handlers existentes para evitar duplicação
    logger.handlers.clear()
    
    # Handler para console
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(ColoredFormatter())
    logger.addHandler(console_handler)
    
    # Handler para GUI (se callback estiver definido)
    gui_handler = GUIHandler()
    gui_handler.setLevel(logging.INFO)
    logger.addHandler(gui_handler)
    
    # Handler para arquivo
    if log_dir is None:
        log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
    
    os.makedirs(log_dir, exist_ok=True)
    
    log_filename = datetime.now().strftime("pdf_reader_%Y%m%d_%H%M%S.log")
    log_path = os.path.join(log_dir, log_filename)
    
    file_handler = logging.FileHandler(log_path, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(FileFormatter())
    logger.addHandler(file_handler)
    
    logger.info(f"📁 Log salvo em: {log_path}")
    
    return logger


# Logger global para uso em todo o projeto
logger = None


def get_logger() -> logging.Logger:
    """Retorna o logger global, criando-o se necessário."""
    global logger
    if logger is None:
        logger = setup_logger()
    return logger

