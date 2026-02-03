"""
Script de build para gerar executável do Turibot com GUI.
Cria um pacote ZIP completo pronto para distribuição.
"""

import os
import sys
import shutil
import zipfile
from datetime import datetime
import PyInstaller.__main__

def build_exe():
    """Gera o executável do Turibot com GUI."""
    
    print("=" * 60)
    print("🔧 TURIBOT - BUILD DO EXECUTÁVEL (com GUI)")
    print("=" * 60)
    
    # Diretório raiz do projeto
    project_root = os.path.dirname(os.path.abspath(__file__))
    
    # Diretórios importantes
    pdf_reader_dir = os.path.join(project_root, "pdf_reader")
    poppler_dir = os.path.join(project_root, "poppler")
    tessdata_dir = os.path.join(project_root, "tessdata")
    
    # Arquivo principal (GUI)
    main_file = os.path.join(pdf_reader_dir, "gui.py")
    
    if not os.path.exists(main_file):
        print(f"❌ Erro: Arquivo GUI não encontrado: {main_file}")
        sys.exit(1)
    
    print(f"📁 Projeto: {project_root}")
    print(f"📄 Main (GUI): {main_file}")
    
    # Limpa builds anteriores
    dist_dir = os.path.join(project_root, "dist")
    build_dir = os.path.join(project_root, "build")
    
    if os.path.exists(dist_dir):
        print("🗑️  Limpando dist/ anterior...")
        shutil.rmtree(dist_dir)
    
    if os.path.exists(build_dir):
        print("🗑️  Limpando build/ anterior...")
        shutil.rmtree(build_dir)
    
    # Configuração do PyInstaller
    pyinstaller_args = [
        main_file,
        '--name=Turibot',
        '--onefile',
        '--windowed',  # Modo GUI (sem console)
        '--icon=NONE',
        f'--add-data={poppler_dir};poppler',
        f'--add-data={tessdata_dir};tessdata',
        '--hidden-import=pypdf',
        '--hidden-import=pytesseract',
        '--hidden-import=pdf2image',
        '--hidden-import=PIL',
        '--hidden-import=boto3',
        '--hidden-import=botocore',
        '--hidden-import=tkinter',
        '--collect-all=pypdf',
        '--collect-all=PIL',
        '--collect-all=tkinter',
        '--clean',
        '--noconfirm'
    ]
    
    print("\n🔨 Iniciando build com PyInstaller...")
    
    try:
        PyInstaller.__main__.run(pyinstaller_args)
        
        # Localização do executável
        exe_path = os.path.join(project_root, "dist", "Turibot.exe")
        
        if not os.path.exists(exe_path):
            print(f"\n⚠️ Executável não encontrado em: {exe_path}")
            sys.exit(1)
        
        size_mb = os.path.getsize(exe_path) / (1024 * 1024)
        print(f"\n✅ Executável gerado: {size_mb:.2f} MB")
        
        # Criar estrutura do pacote
        print("\n📦 Criando pacote de distribuição...")
        
        package_name = f"Turibot_v{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        package_dir = os.path.join(project_root, "dist", package_name)
        
        os.makedirs(package_dir, exist_ok=True)
        os.makedirs(os.path.join(package_dir, "input"), exist_ok=True)
        os.makedirs(os.path.join(package_dir, "output"), exist_ok=True)
        
        # Copia executável
        shutil.copy2(exe_path, os.path.join(package_dir, "Turibot.exe"))
        
        # Cria README
        readme_content = """
# Turibot - Processador de PDFs Previdenciários

## Como Usar

1. Execute Turibot.exe
2. A interface gráfica será aberta
3. Clique em "📂 Abrir Input" para abrir a pasta de entrada
4. Coloque os PDFs na pasta "input"
5. Clique em "▶️ Iniciar Processamento"
6. Os resultados aparecerão na pasta "output"

## Estrutura

- **input/** - Coloque os PDFs aqui
- **output/** - Resultados processados
- **logs/** - Logs detalhados de processamento

## Funcionalidades

✅ Interface gráfica intuitiva
✅ Processamento de múltiplos PDFs
✅ Extração automática de dados CNIS
✅ Extração de tabelas da Receita Federal
✅ Geração de 4 arquivos por cliente:
   - {NOME}_completo.json
   - {NOME}_cnis.json
   - {NOME}_receita.json
   - {NOME}_explicacoes.txt

## Filtro Automático

PDFs sem "TIAGO TOZZI NUNES" são automaticamente movidos para:
output/desclassificados/

---

Desenvolvido para processamento interno.
"""
        
        with open(os.path.join(package_dir, "LEIA-ME.txt"), 'w', encoding='utf-8') as f:
            f.write(readme_content)
        
        # Cria arquivo ZIP
        zip_path = os.path.join(project_root, "dist", f"{package_name}.zip")
        
        print(f"📦 Compactando em ZIP: {package_name}.zip")
        
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(package_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, os.path.dirname(package_dir))
                    zipf.write(file_path, arcname)
        
        zip_size_mb = os.path.getsize(zip_path) / (1024 * 1024)
        
        print("\n" + "=" * 60)
        print("✅ BUILD CONCLUÍDO COM SUCESSO!")
        print("=" * 60)
        print(f"\n📦 Pacote gerado:")
        print(f"   Nome: {package_name}.zip")
        print(f"   Tamanho: {zip_size_mb:.2f} MB")
        print(f"   Localização: {zip_path}")
        print(f"\n📋 Conteúdo do pacote:")
        print(f"   - Turibot.exe (interface gráfica)")
        print(f"   - Pastas input/ e output/")
        print(f"   - LEIA-ME.txt com instruções")
        print(f"\n🎉 Pronto para distribuição!")
        print(f"   1. Extraia o ZIP")
        print(f"   2. Execute Turibot.exe")
        print(f"   3. Use a interface gráfica")
        
    except Exception as e:
        print(f"\n❌ ERRO NO BUILD: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    build_exe()
