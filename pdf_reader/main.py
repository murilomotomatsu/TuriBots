"""
Bot Leitor de PDF - Extrator TIAGO TOZZI NUNES

Este bot processa arquivos PDF para:
1. Encontrar páginas contendo "TIAGO TOZZI NUNES"
2. Extrair seções desde "Informação" até cada ocorrência de TIAGO
3. Encontrar páginas com "NIT" E "CNIS"
4. Gerar um PDF consolidado

Uso:
    python -m pdf_reader.main arquivo1.pdf arquivo2.pdf ...
    
    ou coloque os PDFs na pasta 'input/' e execute:
    python -m pdf_reader.main
"""

import os
import sys
import glob
from .pdf_processor import PDFProcessor, MissionAbortedError
from .logger_config import get_logger, setup_logger


def get_input_files(args: list) -> list:
    """
    Obtém a lista de arquivos PDF para processar.
    Ignora arquivos com prefixo [ERRO].
    
    Args:
        args: Argumentos da linha de comando
    
    Returns:
        Lista de caminhos de arquivos PDF
    """
    logger = get_logger()
    
    if args:
        # Arquivos passados como argumentos
        files = []
        for arg in args:
            if os.path.isfile(arg) and arg.lower().endswith('.pdf'):
                # Ignora arquivos com [ERRO]
                if not os.path.basename(arg).startswith("[ERRO]"):
                    files.append(os.path.abspath(arg))
            elif os.path.isdir(arg):
                # Se for diretório, buscar PDFs dentro
                pdfs = glob.glob(os.path.join(arg, "*.pdf"))
                # Filtra arquivos com [ERRO]
                files.extend([os.path.abspath(p) for p in pdfs 
                             if not os.path.basename(p).startswith("[ERRO]")])
            else:
                logger.warning(f"⚠️ Ignorando: {arg} (não é PDF ou não existe)")
        return files
    else:
        # Buscar na pasta input/
        input_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "input")
        if os.path.exists(input_dir):
            files = glob.glob(os.path.join(input_dir, "*.pdf"))
            # Filtra arquivos com [ERRO]
            return [os.path.abspath(f) for f in files 
                   if not os.path.basename(f).startswith("[ERRO]")]
        return []


def main():
    """Função principal do bot."""
    # Inicializa o logger
    logger = setup_logger()
    
    logger.info("=" * 60)
    logger.info("🤖 BOT LEITOR DE PDF - EXTRATOR TIAGO TOZZI NUNES")
    logger.info("=" * 60)
    
    # Obtém arquivos para processar
    args = sys.argv[1:]
    files = get_input_files(args)
    
    if not files:
        logger.error("❌ Nenhum arquivo PDF encontrado!")
        logger.info("💡 Uso: python -m pdf_reader.main arquivo1.pdf arquivo2.pdf")
        logger.info("💡 Ou coloque os PDFs na pasta 'input/'")
        sys.exit(1)
    
    logger.info(f"📂 Arquivos encontrados: {len(files)}")
    for f in files:
        logger.info(f"   • {os.path.basename(f)}")
    logger.info("")
    
    # Processa cada arquivo INDIVIDUALMENTE (um por vez)
    processor = PDFProcessor()
    
    resultados = {
        "sucesso": [],
        "erro": []
    }
    
    for i, pdf_path in enumerate(files, 1):
        logger.info("")
        logger.info("=" * 60)
        logger.info(f"📋 PROCESSANDO ARQUIVO {i}/{len(files)}")
        logger.info(f"📄 {os.path.basename(pdf_path)}")
        logger.info("=" * 60)
        
        try:
            output_path = processor.process_single_file(pdf_path)
            resultados["sucesso"].append({
                "arquivo": os.path.basename(pdf_path),
                "output": output_path
            })
            logger.info(f"✅ Sucesso: {os.path.basename(pdf_path)}")
            
        except MissionAbortedError as e:
            logger.error(f"💀 Missão abortada para {os.path.basename(pdf_path)}: {e}")
            resultados["erro"].append({
                "arquivo": os.path.basename(pdf_path),
                "erro": str(e)
            })
            # Continua para o próximo arquivo
            continue
            
        except Exception as e:
            logger.error(f"💥 Erro inesperado em {os.path.basename(pdf_path)}: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            resultados["erro"].append({
                "arquivo": os.path.basename(pdf_path),
                "erro": str(e)
            })
            # Continua para o próximo arquivo
            continue
    
    # Resumo final
    logger.info("")
    logger.info("=" * 60)
    logger.info("📊 RESUMO DO PROCESSAMENTO")
    logger.info("=" * 60)
    logger.info(f"✅ Sucesso: {len(resultados['sucesso'])} arquivo(s)")
    logger.info(f"❌ Erro: {len(resultados['erro'])} arquivo(s)")
    
    if resultados["sucesso"]:
        logger.info("")
        logger.info("📁 Arquivos gerados:")
        for r in resultados["sucesso"]:
            logger.info(f"   • {r['arquivo']} → {r['output']}")
    
    if resultados["erro"]:
        logger.info("")
        logger.info("⚠️ Arquivos com erro:")
        for r in resultados["erro"]:
            logger.info(f"   • {r['arquivo']}: {r['erro']}")
    
    return resultados


if __name__ == "__main__":
    main()
