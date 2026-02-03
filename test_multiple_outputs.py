"""
Script de teste para validar geração dos 4 arquivos de saída.
"""
import sys
import os

# Adiciona o diretório raiz ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from pdf_reader.json_extractor import JSONExtractor

def main():
    # PDF de teste
    pdf_path = r"c:\Users\murilinxD\OneDrive\Desktop\Turibot\output\KARINA_MARIA_DE_SOUZA\KARINA_MARIA_DE_SOUZA.pdf"
    
    # Cria extrator
    extractor = JSONExtractor(output_dir=r"c:\Users\murilinxD\OneDrive\Desktop\Turibot\output\KARINA_MARIA_DE_SOUZA")
    
    # Processa PDF
    print("🚀 Testando geração de 4 arquivos...")
    json_path, data = extractor.process_pdf_to_json(pdf_path, force_ocr=False)
    
    print("\n✅ Teste concluído!")
    print(f"📁 JSON principal: {json_path}")

if __name__ == "__main__":
    main()
