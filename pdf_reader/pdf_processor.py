"""
Processador principal de PDF.
Orquestra a busca e extração de páginas específicas.
"""

import os
from typing import List, Set, Optional
from datetime import datetime
from pypdf import PdfReader, PdfWriter
from .search_utils import (
    find_tiago_pages,
    find_informacao_page,
    find_nit_cnis_pages,
    get_page_range
)
from .logger_config import get_logger


class MissionAbortedError(Exception):
    """Exceção levantada quando a missão é abortada."""
    pass


class PDFProcessor:
    """
    Processador de PDFs para extração de páginas específicas.
    
    Busca por:
    1. TIAGO TOZZI NUNES e sua seção de Informação
    2. Páginas com NIT + CNIS
    """
    
    def __init__(self, output_dir: str = None):
        """
        Inicializa o processador.
        
        Args:
            output_dir: Diretório para salvar PDFs gerados
        """
        self.logger = get_logger()
        self.output_dir = output_dir or os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "output"
        )
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Páginas coletadas de todos os PDFs
        self.collected_pages: List[tuple] = []  # (pdf_path, page_index)
    
    def abort_mission(self, reason: str):
        """
        Aborta a missão com uma mensagem de erro.
        
        Args:
            reason: Motivo do aborto
        
        Raises:
            MissionAbortedError
        """
        self.logger.error(f"🚫 MISSÃO ABORTADA: {reason}")
        raise MissionAbortedError(reason)
    
    def process_single_pdf(self, pdf_path: str) -> Optional[Set[int]]:
        """
        Processa um único PDF.
        
        Args:
            pdf_path: Caminho para o arquivo PDF
        
        Returns:
            Set de índices de páginas a serem extraídas, ou None se não encontrou TIAGO
        
        Raises:
            MissionAbortedError se houver erro ao abrir PDF
        """
        self.logger.info(f"📄 Processando: {os.path.basename(pdf_path)}")
        
        try:
            pdf = PdfReader(pdf_path)
            total_pages = len(pdf.pages)
            self.logger.info(f"   📊 Total de páginas: {total_pages}")
        except Exception as e:
            self.abort_mission(f"Erro ao abrir PDF: {e}")
        
        pages_to_extract: Set[int] = set()
        
        # PASSO 1: Buscar TIAGO TOZZI NUNES
        tiago_pages = find_tiago_pages(pdf)
        if not tiago_pages:
            # Retorna None para indicar que não encontrou TIAGO (será desclassificado)
            self.logger.warning("⚠️ 'TIAGO TOZZI NUNES' não encontrado - será desclassificado")
            return None
        
        # PASSO 2: Para cada ocorrência de TIAGO, encontrar Informação acima
        for tiago_page in tiago_pages:
            info_page = find_informacao_page(pdf, tiago_page)
            if info_page is None:
                self.abort_mission(
                    f"Página 'Informação' não encontrada acima da página {tiago_page + 1}"
                )
            
            # Extrair páginas de Informação até TIAGO (inclusive)
            page_range = get_page_range(info_page, tiago_page)
            pages_to_extract.update(page_range)
            self.logger.info(
                f"   📑 Seção extraída: páginas {info_page + 1} a {tiago_page + 1}"
            )
        
        # PASSO 3: Buscar páginas com NIT + CNIS
        nit_cnis_pages = find_nit_cnis_pages(pdf)
        if not nit_cnis_pages:
            self.abort_mission("Nenhuma página encontrada com 'NIT' E 'CNIS'")
        
        pages_to_extract.update(nit_cnis_pages)
        
        # Armazenar páginas para extração
        for page_idx in sorted(pages_to_extract):
            self.collected_pages.append((pdf_path, page_idx))
        
        self.logger.info(
            f"   ✅ {len(pages_to_extract)} página(s) selecionadas para extração"
        )
        
        return pages_to_extract
    
    def sanitize_filename(self, name: str) -> str:
        """
        Sanitiza um nome para ser usado como nome de arquivo.
        
        Args:
            name: Nome original
        
        Returns:
            Nome sanitizado
        """
        import re
        import unicodedata
        
        # Remove acentos
        name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode('ascii')
        # Substitui espaços por underscores e remove caracteres não alfanuméricos
        name = re.sub(r'[^\w\s-]', '', name).strip().upper()
        name = re.sub(r'[-\s]+', '_', name)
        
        return name

    def process_single_file(self, pdf_path: str, extract_json: bool = True) -> str:
        """
        Processa um único arquivo PDF completamente.
        
        Args:
            pdf_path: Caminho para o arquivo PDF
            extract_json: Se True, extrai dados para JSON após gerar PDF
        
        Returns:
            Caminho do PDF gerado (no diretório do cliente, se identificado)
        
        Raises:
            MissionAbortedError se algum critério falhar
        """
        import shutil
        
        self.logger.info(f"🚀 Iniciando processamento de {os.path.basename(pdf_path)}")
        self.logger.info("-" * 40)
        
        # Limpa páginas coletadas para este arquivo
        self.collected_pages = []
        
        if not os.path.exists(pdf_path):
            self.abort_mission(f"Arquivo não encontrado: {pdf_path}")
        
        # Processa o PDF e coleta páginas
        pages_result = self.process_single_pdf(pdf_path)
        
        # Se retornou None, significa que não encontrou TIAGO - move para desclassificados
        if pages_result is None:
            self.logger.info("📦 Movendo para pasta de desclassificados...")
            
            # Cria pasta desclassificados
            desclassificados_dir = os.path.join(self.output_dir, "desclassificados")
            os.makedirs(desclassificados_dir, exist_ok=True)
            
            # Move arquivo para desclassificados
            dest_path = os.path.join(desclassificados_dir, os.path.basename(pdf_path))
            
            # Se já existe, sobrescreve
            if os.path.exists(dest_path):
                os.remove(dest_path)
            
            shutil.move(pdf_path, dest_path)
            
            # Cria arquivo de log explicando o motivo
            log_filename = os.path.splitext(os.path.basename(pdf_path))[0] + "_motivo.txt"
            log_path = os.path.join(desclassificados_dir, log_filename)
            
            with open(log_path, 'w', encoding='utf-8') as f:
                f.write(f"ARQUIVO DESCLASSIFICADO\n")
                f.write(f"="*50 + "\n\n")
                f.write(f"Arquivo: {os.path.basename(pdf_path)}\n")
                f.write(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                f.write(f"Motivo: Documento não contém 'TIAGO TOZZI NUNES'\n")
                f.write(f"\nEste arquivo foi movido para a pasta de desclassificados\n")
                f.write(f"porque não atende aos critérios de processamento.\n")
            
            self.logger.info(f"✅ Arquivo desclassificado: {os.path.basename(pdf_path)}")
            self.logger.info(f"📁 Movido para: {dest_path}")
            self.logger.info(f"📝 Log criado: {log_filename}")
            
            # Retorna None para indicar que não foi processado
            return None
        
        # Gera PDF consolidado
        output_pdf_path = self.generate_output_pdf()
        
        self.logger.info("-" * 40)
        self.logger.info(f"🎉 PDF GERADO COM SUCESSO!")
        
        # Extrai dados para JSON
        json_path = None
        data = None
        if extract_json:
            from .json_extractor import JSONExtractor
            extractor = JSONExtractor(self.output_dir)
            json_path, data = extractor.process_pdf_to_json(output_pdf_path, force_ocr=False)
        
        # Tenta obter o nome do cliente para criar a pasta e renomear
        client_name = data.get("dados_consolidados", {}).get("Nome") if data else None
        
        if client_name:
            sanitized_name = self.sanitize_filename(client_name)
            self.logger.info(f"👤 Cliente identificado: {client_name}")
            
            # Cria subdiretório do cliente
            client_dir = os.path.join(self.output_dir, sanitized_name)
            os.makedirs(client_dir, exist_ok=True)
            self.logger.info(f"📁 Criada pasta do cliente: {sanitized_name}")
            
            # Define novos caminhos dentro da pasta do cliente
            new_pdf_path = os.path.join(client_dir, f"{sanitized_name}.pdf")
            new_json_path = os.path.join(client_dir, f"{sanitized_name}.json")
            original_copy_path = os.path.join(client_dir, f"ORIGINAL_{sanitized_name}.pdf")
            
            try:
                # Move e renomeia o PDF consolidado
                if os.path.exists(output_pdf_path):
                    if os.path.exists(new_pdf_path):
                        os.remove(new_pdf_path)
                    os.rename(output_pdf_path, new_pdf_path)
                    output_pdf_path = new_pdf_path
                    self.logger.info(f"📝 PDF movido para pasta do cliente: {os.path.basename(new_pdf_path)}")
                
                # Move e renomeia todos os JSONs gerados (completo, cnis, receita) e o TXT (explicacoes)
                # O json_path aponta para o _completo.json
                if json_path and os.path.exists(json_path):
                    # Obter o nome base do arquivo JSON (sem _completo.json)
                    base_name = os.path.basename(json_path).replace("_completo.json", "")
                    output_dir_json = os.path.dirname(json_path)
                    
                    # Lista dos 4 arquivos que devem ser movidos
                    files_to_move = [
                        ("_completo.json", f"{sanitized_name}_completo.json"),
                        ("_cnis.json", f"{sanitized_name}_cnis.json"),
                        ("_receita.json", f"{sanitized_name}_receita.json"),
                        ("_explicacoes.txt", f"{sanitized_name}_explicacoes.txt")
                    ]
                    
                    for suffix, new_filename in files_to_move:
                        source_path = os.path.join(output_dir_json, f"{base_name}{suffix}")
                        dest_path = os.path.join(client_dir, new_filename)
                        
                        if os.path.exists(source_path):
                            if os.path.exists(dest_path):
                                os.remove(dest_path)
                            os.rename(source_path, dest_path)
                            self.logger.info(f"📝 {new_filename.split('_')[-1].upper().replace('.JSON', '').replace('.TXT', '')} movido: {new_filename}")
                    
                    # Atualiza o json_path para apontar para o novo local
                    json_path = os.path.join(client_dir, f"{sanitized_name}_completo.json")
                
                # Salva cópia do processo original na pasta do cliente
                if os.path.exists(pdf_path):
                    shutil.copy2(pdf_path, original_copy_path)
                    self.logger.info(f"📋 Cópia do processo original salva em: {original_copy_path}")
                    
                    # Remove do input
                    os.remove(pdf_path)
                    self.logger.info(f"🗑️ Arquivo original removido do input")
                    
            except Exception as e:
                self.logger.warning(f"⚠️ Erro ao organizar arquivos na pasta do cliente: {e}")
        else:
            self.logger.warning("⚠️ Não foi possível identificar o nome do cliente. Arquivos mantidos na raiz de output.")
            # Se não identificou o cliente, ainda move o original para output
            if os.path.exists(pdf_path):
                try:
                    dest_path = os.path.join(self.output_dir, os.path.basename(pdf_path))
                    shutil.copy2(pdf_path, dest_path)
                    os.remove(pdf_path)
                except:
                    pass

        self.last_pdf_path = output_pdf_path
        self.last_json_path = json_path
        
        return output_pdf_path

    def process_files(self, file_paths: List[str], extract_json: bool = True) -> str:
        """
        Processa múltiplos arquivos PDF (DEPRECATED - use process_single_file em loop).
        Mantido para compatibilidade - agora processa apenas o primeiro arquivo.
        
        Args:
            file_paths: Lista de caminhos para arquivos PDF
            extract_json: Se True, extrai dados para JSON após gerar PDF
        
        Returns:
            Caminho do PDF gerado
        
        Raises:
            MissionAbortedError se algum critério falhar
        """
        if not file_paths:
            self.abort_mission("Nenhum arquivo fornecido")
        
        # Processa apenas o primeiro arquivo (comportamento legacy)
        return self.process_single_file(file_paths[0], extract_json)
    
    def generate_output_pdf(self) -> str:
        """
        Gera o PDF consolidado com todas as páginas coletadas.
        
        Returns:
            Caminho do PDF gerado
        """
        self.logger.info("📝 Gerando PDF consolidado...")
        
        writer = PdfWriter()
        
        # Agrupar por PDF para eficiência
        current_pdf_path = None
        current_pdf = None
        
        for pdf_path, page_idx in self.collected_pages:
            if pdf_path != current_pdf_path:
                current_pdf_path = pdf_path
                current_pdf = PdfReader(pdf_path)
            
            writer.add_page(current_pdf.pages[page_idx])
        
        # Salvar PDF
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"extrato_tiago_{timestamp}.pdf"
        output_path = os.path.join(self.output_dir, output_filename)
        
        with open(output_path, "wb") as output_file:
            writer.write(output_file)
        
        self.logger.info(f"   ✅ {len(self.collected_pages)} página(s) salvas")
        
        return output_path
