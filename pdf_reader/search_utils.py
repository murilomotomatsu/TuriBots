"""
Utilitários de busca para processamento de PDF.
Contém funções para encontrar páginas específicas baseado em critérios de texto.
"""

from typing import List, Tuple, Optional
from pypdf import PdfReader
from .logger_config import get_logger


def extract_text_from_page(page) -> str:
    """
    Extrai texto de uma página PDF.
    
    Args:
        page: Objeto de página do pypdf
    
    Returns:
        Texto extraído da página
    """
    try:
        text = page.extract_text() or ""
        return text
    except Exception:
        # Silencia erros de extração (comum em PDFs escaneados)
        return ""


def find_tiago_pages(pdf: PdfReader) -> List[int]:
    """
    Encontra todas as páginas que contêm "TIAGO TOZZI NUNES".
    
    Args:
        pdf: Objeto PdfReader
    
    Returns:
        Lista de índices de páginas (0-indexed)
    """
    logger = get_logger()
    tiago_pages = []
    search_term = "TIAGO TOZZI NUNES"
    
    logger.info(f"🔍 Buscando por '{search_term}'...")
    
    for i, page in enumerate(pdf.pages):
        text = extract_text_from_page(page)
        if search_term.upper() in text.upper():
            tiago_pages.append(i)
            logger.info(f"   ✓ Encontrado na página {i + 1}")
    
    if tiago_pages:
        logger.info(f"✅ Total: {len(tiago_pages)} página(s) com '{search_term}'")
    else:
        logger.warning(f"❌ '{search_term}' não encontrado em nenhuma página")
    
    return tiago_pages


def find_informacao_page(pdf: PdfReader, start_page: int) -> Optional[int]:
    """
    Busca por uma página que contenha "Informação", "Interessado" E "Assunto" juntas.
    Começa da mesma página do start_page e vai para trás.
    
    Args:
        pdf: Objeto PdfReader
        start_page: Página de início da busca (0-indexed, inclui esta página)
    
    Returns:
        Índice da página encontrada ou None
    """
    logger = get_logger()
    search_terms = ["Informação", "Interessado", "Assunto"]
    
    logger.info(f"🔍 Buscando página com 'Informação' + 'Interessado' + 'Assunto' (página {start_page + 1} ou acima)...")
    
    # Busca da mesma página (start_page) para trás
    for i in range(start_page, -1, -1):
        text = extract_text_from_page(pdf.pages[i]).upper()
        
        # Verifica se TODAS as 3 palavras estão presentes
        has_informacao = "INFORMAÇÃO" in text or "INFORMACAO" in text
        has_interessado = "INTERESSADO" in text
        has_assunto = "ASSUNTO" in text
        
        if has_informacao and has_interessado and has_assunto:
            logger.info(f"   ✓ Encontrado na página {i + 1} (Informação + Interessado + Assunto)")
            return i
    
    logger.warning(f"❌ Página com 'Informação' + 'Interessado' + 'Assunto' não encontrada")
    return None


def find_nit_cnis_pages(pdf: PdfReader) -> List[int]:
    """
    Encontra todas as páginas que contêm AMBAS as palavras "NIT" e "CNIS".
    
    Args:
        pdf: Objeto PdfReader
    
    Returns:
        Lista de índices de páginas (0-indexed)
    """
    logger = get_logger()
    matching_pages = []
    
    logger.info("🔍 Buscando páginas com 'NIT' E 'CNIS'...")
    
    for i, page in enumerate(pdf.pages):
        text = extract_text_from_page(page).upper()
        has_nit = "NIT" in text
        has_cnis = "CNIS" in text
        
        if has_nit and has_cnis:
            matching_pages.append(i)
            logger.info(f"   ✓ Encontrado na página {i + 1}")
    
    if matching_pages:
        logger.info(f"✅ Total: {len(matching_pages)} página(s) com 'NIT' + 'CNIS'")
    else:
        logger.warning("❌ Nenhuma página encontrada com 'NIT' E 'CNIS' juntos")
    
    return matching_pages


def get_page_range(start: int, end: int) -> List[int]:
    """
    Retorna uma lista de índices de páginas de start até end (inclusive).
    
    Args:
        start: Índice inicial (0-indexed)
        end: Índice final (0-indexed)
    
    Returns:
        Lista de índices de páginas
    """
    return list(range(start, end + 1))


def find_informacoes_prestadas_page(pdf: PdfReader) -> Optional[int]:
    """
    Encontra a página que contém "Estas são as informações a serem prestadas".
    
    Args:
        pdf: Objeto PdfReader
    
    Returns:
        Índice da página encontrada ou None
    """
    logger = get_logger()
    search_term = "Estas são as informações a serem prestadas"
    
    logger.info(f"🔍 Buscando página com '{search_term}'...")
    
    for i, page in enumerate(pdf.pages):
        text = extract_text_from_page(page)
        if search_term.upper() in text.upper():
            logger.info(f"   ✓ Encontrado na página {i + 1}")
            return i
    
    logger.warning(f"❌ Página com '{search_term}' não encontrada")
    return None

