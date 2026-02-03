"""
Extrator de dados do PDF para JSON.
Extrai texto de páginas e usa OCR para ler imagens e tabelas.
Agora usa AWS Textract para melhor precisão em tabelas numéricas.
"""

import os
import sys
import json
import re
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

# Configura o caminho do Tesseract no Windows (fallback)
TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
# Poppler instalado localmente no projeto
POPPLER_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 
                            "poppler", "poppler-24.02.0", "Library", "bin")

# Tenta importar AWS Textract primeiro
try:
    from .textract_ocr import (
        HAS_TEXTRACT,
        extract_table_from_pil_image,
        pil_image_to_bytes,
        extract_text_with_textract,
        analyze_document_tables,
        get_table_cells_from_response,
        table_to_list
    )
except ImportError:
    HAS_TEXTRACT = False

try:
    from pdf2image import convert_from_path
    import pytesseract
    from PIL import Image, ImageEnhance, ImageFilter
    
    # Configura o caminho do Tesseract
    if os.path.exists(TESSERACT_PATH):
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH
    
    # Configura tessdata local (português BR)
    TESSDATA_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "tessdata")
    if os.path.exists(TESSDATA_PATH):
        os.environ['TESSDATA_PREFIX'] = TESSDATA_PATH
    
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

from pypdf import PdfReader
from .logger_config import get_logger


class JSONExtractor:
    """
    Extrai dados de um PDF e converte para JSON.
    Suporta texto direto e OCR para imagens e tabelas.
    """
    
    def __init__(self, output_dir: str = None):
        """
        Inicializa o extrator.
        
        Args:
            output_dir: Diretório para salvar JSONs gerados
        """
        self.logger = get_logger()
        self.output_dir = output_dir or os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "output"
        )
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Verifica disponibilidade de OCR (Textract preferido)
        if HAS_TEXTRACT:
            self.logger.info("✅ OCR disponível (AWS Textract - alta precisão para tabelas)")
            self.use_textract = True
        elif HAS_OCR:
            self.logger.warning("⚠️ AWS Textract não disponível, usando Tesseract (fallback)")
            self.use_textract = False
        else:
            self.logger.warning("⚠️ OCR não disponível. Instale: pip install boto3 pytesseract pdf2image Pillow")
            self.use_textract = False
    
    def extract_text_from_page(self, page) -> str:
        """Extrai texto de uma página PDF."""
        try:
            text = page.extract_text() or ""
            return text.strip()
        except Exception as e:
            self.logger.warning(f"⚠️ Erro ao extrair texto: {e}")
            return ""
    
    def preprocess_image_for_ocr(self, image: Image.Image) -> Image.Image:
        """
        Pré-processa a imagem para melhorar a extração OCR.
        
        Args:
            image: Imagem PIL
        
        Returns:
            Imagem processada
        """
        # Converte para RGB se necessário
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Aumenta levemente o contraste (sem exagerar)
        enhancer = ImageEnhance.Contrast(image)
        image = enhancer.enhance(1.5)
        
        # Aumenta a nitidez levemente
        enhancer = ImageEnhance.Sharpness(image)
        image = enhancer.enhance(1.2)
        
        # NÃO fazer binarização - o Tesseract lida melhor com escala de cinza
        return image
    
    def extract_text_with_ocr(self, pdf_path: str, page_num: int, force_ocr: bool = False) -> str:
        """
        Usa OCR para extrair texto de uma página (para imagens).
        Usa AWS Textract se disponível, senão usa Tesseract.
        
        Args:
            pdf_path: Caminho do PDF
            page_num: Número da página (1-indexed)
            force_ocr: Força OCR mesmo se houver texto
        
        Returns:
            Texto extraído via OCR
        """
        if not HAS_OCR and not HAS_TEXTRACT:
            return ""
        
        try:
            # Converte página para imagem com alta resolução
            images = convert_from_path(
                pdf_path, 
                first_page=page_num, 
                last_page=page_num,
                dpi=300,
                poppler_path=POPPLER_PATH
            )
            
            if not images:
                return ""
            
            image = images[0]
            
            # Usa AWS Textract se disponível (melhor precisão para tabelas)
            if self.use_textract and HAS_TEXTRACT:
                try:
                    image_bytes = pil_image_to_bytes(image, format='PNG')
                    text = extract_text_with_textract(image_bytes)
                    if text:
                        return text.strip()
                except Exception as e:
                    self.logger.warning(f"⚠️ Erro no Textract, tentando Tesseract: {e}")
            
            # Fallback para Tesseract
            if HAS_OCR:
                processed = self.preprocess_image_for_ocr(image)
                custom_config = r'--oem 3 --psm 4 -c preserve_interword_spaces=1'
                text = pytesseract.image_to_string(processed, lang='por', config=custom_config)
                return text.strip()
                
        except Exception as e:
            self.logger.warning(f"⚠️ Erro no OCR página {page_num}: {e}")
        
        return ""
    
    def extract_table_from_image(self, pdf_path: str, page_num: int) -> List[List[str]]:
        """
        Extrai dados de tabela de uma página como imagem.
        Usa AWS Textract se disponível (muito melhor para tabelas).
        
        Args:
            pdf_path: Caminho do PDF
            page_num: Número da página (1-indexed)
        
        Returns:
            Lista de linhas, cada linha é uma lista de células
        """
        if not HAS_OCR and not HAS_TEXTRACT:
            return []
        
        try:
            # Converte página para imagem
            images = convert_from_path(
                pdf_path, 
                first_page=page_num, 
                last_page=page_num,
                dpi=300,
                poppler_path=POPPLER_PATH
            )
            
            if not images:
                return []
            
            image = images[0]
            
            # Usa AWS Textract se disponível (MUITO melhor para tabelas)
            if self.use_textract and HAS_TEXTRACT:
                try:
                    table_data = extract_table_from_pil_image(image)
                    if table_data:
                        self.logger.info(f"      ✅ Textract extraiu tabela {len(table_data)} linhas")
                        return table_data
                except Exception as e:
                    self.logger.warning(f"⚠️ Erro no Textract Tables, tentando Tesseract: {e}")
            
            # Fallback para Tesseract
            if HAS_OCR:
                processed = self.preprocess_image_for_ocr(image)
                custom_config = r'--oem 3 --psm 4 -c preserve_interword_spaces=1'
                data = pytesseract.image_to_data(processed, lang='por', config=custom_config, output_type=pytesseract.Output.DICT)
                
                # Agrupa por linha, filtrando confiança baixa
                lines = {}
                for i, text in enumerate(data['text']):
                    conf = int(data['conf'][i]) if data['conf'][i] != '-1' else 0
                    if text.strip() and conf > 30:
                        line_num = data['line_num'][i]
                        if line_num not in lines:
                            lines[line_num] = []
                        lines[line_num].append(text.strip())
                
                table_data = [lines[k] for k in sorted(lines.keys())]
                return table_data
                
        except Exception as e:
            self.logger.warning(f"⚠️ Erro ao extrair tabela página {page_num}: {e}")
        
        return []
    
    def parse_contribution_table(self, text: str) -> List[Dict[str, Any]]:
        """
        Extrai dados de tabela de contribuições previdenciárias do CNIS.
        O formato típico é: MM/AAAA valor [INDICADOR] MM/AAAA valor [INDICADOR]
        
        Args:
            text: Texto contendo a tabela
        
        Returns:
            Lista de registros de contribuição com competência, remuneração e indicador
        """
        contributions = []
        seen = set()  # Para evitar duplicatas exatas
        
        # Padrão: competência (MM/AAAA) seguida de valor e opcionalmente indicador
        # Captura: competência, valor, e texto até próxima competência ou fim
        pattern = r'(\d{2}/\d{4})\s+([\d\.]+,\d{2})(?:\s+([A-Z][A-Z\-]+))?'
        
        matches = re.findall(pattern, text)
        for match in matches:
            competencia = match[0]
            valor_str = match[1]
            indicador = match[2] if len(match) > 2 and match[2] else None
            
            # Valida competência (mês 01-12 ou 13 para 13º, ano 2000-2030)
            try:
                mes, ano = competencia.split('/')
                if not (1 <= int(mes) <= 13 and 2000 <= int(ano) <= 2030):
                    continue
            except:
                continue
            
            # Converte valor para float
            try:
                valor = float(valor_str.replace('.', '').replace(',', '.'))
            except:
                continue
            
            # Ignora valores zerados
            if valor == 0:
                continue
            
            # Chave única para evitar duplicatas exatas
            key = f"{competencia}_{valor}_{indicador or ''}"
            if key in seen:
                continue
            seen.add(key)
            
            registro = {
                "competencia": competencia,
                "remuneracao": valor
            }
            if indicador:
                registro["indicador"] = indicador
            
            contributions.append(registro)
        
        # Ordena por competência
        contributions.sort(key=lambda x: (
            int(x["competencia"].split('/')[1]),  # ano
            int(x["competencia"].split('/')[0])   # mês
        ))
        
        return contributions

    def parse_consolidated_values(self, text: str) -> Dict[str, Any]:
        """
        Extrai tabela de Valores Consolidados por Ano Civil.
        Formato: Ano Jan Fev Mar Abr Mai Jun Jul Ago Set Out Nov Dez
        
        Args:
            text: Texto contendo a tabela
        
        Returns:
            Dicionário com valores por ano e mês
        """
        result = {}
        
        # Primeiro tenta por linhas
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Procura linhas que começam com ano (2019, 2020, etc)
            match = re.match(r'^(20\d{2})\s+(.+)$', line)
            if not match:
                continue
            
            ano = match.group(1)
            resto = match.group(2)
            
            # Extrai valores no formato brasileiro (pode ter * no final)
            valores = re.findall(r'([\d\.]+,\d{2})\s*\*?', resto)
            
            if valores:
                meses = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 
                         'jul', 'ago', 'set', 'out', 'nov', 'dez']
                ano_data = {}
                for i, valor_str in enumerate(valores):
                    if i < 12:
                        try:
                            valor = float(valor_str.replace('.', '').replace(',', '.'))
                            if valor > 0:
                                ano_data[meses[i]] = valor
                        except:
                            continue
                
                if ano_data:
                    result[ano] = ano_data
        
        # Se não encontrou nada, tenta buscar padrões no texto completo
        if not result:
            # Padrão para extrair blocos: ano seguido de até 12 valores
            pattern = r'(20\d{2})\s+((?:[\d\.]+,\d{2}\s*\*?\s*)+)'
            matches = re.findall(pattern, text)
            
            for ano, valores_str in matches:
                valores = re.findall(r'([\d\.]+,\d{2})', valores_str)
                if valores:
                    meses = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 
                             'jul', 'ago', 'set', 'out', 'nov', 'dez']
                    ano_data = {}
                    for i, valor_str in enumerate(valores[:12]):
                        try:
                            valor = float(valor_str.replace('.', '').replace(',', '.'))
                            if valor > 0:
                                ano_data[meses[i]] = valor
                        except:
                            continue
                    
                    if ano_data:
                        result[ano] = ano_data
        
        return result

    def parse_detailed_table(self, text: str) -> List[Dict[str, Any]]:
        """
        Extrai dados detalhados de tabela de remunerações.
        
        Args:
            text: Texto da tabela
        
        Returns:
            Lista de registros
        """
        records = []
        lines = text.split('\n')
        
        current_record = {}
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Detecta linhas com competência (MM/AAAA)
            comp_match = re.search(r'(\d{2}/\d{4})', line)
            if comp_match:
                # Extrai todos os números da linha
                numbers = re.findall(r'[\d\.,]+', line)
                
                if len(numbers) >= 2:
                    record = {
                        "competencia": comp_match.group(1),
                        "valores": numbers
                    }
                    records.append(record)
        
        return records

    def parse_textract_table(self, table_data: List[List[str]]) -> Dict[str, Any]:
        """
        Parseia uma tabela estruturada do AWS Textract preservando TODOS os dados.
        Não filtra colunas - captura tudo fielmente.
        
        Args:
            table_data: Lista de linhas, cada linha é lista de células
        
        Returns:
            Dicionário com dados estruturados da tabela (preservando todos os dados)
        """
        result = {
            "cabecalhos": [],
            "linhas_dados": [],
            "registros": [],
            "tabela_bruta": [],
            "resumo": {
                "total_linhas": 0,
                "total_colunas": 0,
                "total_competencias": 0,
                "periodo_inicio": None,
                "periodo_fim": None,
                "total_remuneracao_empregado": 0.0,
                "total_valor_retido": 0.0
            }
        }
        
        if not table_data:
            return result
        
        # Função para converter valor para float (suporta formato BR e US)
        def to_float(val):
            if not val: return 0.0
            s = str(val).strip().replace(' ', '')
            # Remove caracteres não numéricos exceto , e . e -
            s = re.sub(r'[^\d\.,\-]', '', s)
            if not s: return 0.0
            
            # Detecta formato americano (ex: 1,234.56 - vírgula como milhar, ponto como decimal)
            # Padrão americano: vírgula seguida de 3 dígitos E ponto depois
            if re.match(r'^\d{1,3}(,\d{3})+\.\d{2}$', s):
                # É formato americano - converte para brasileiro primeiro
                # Remove vírgulas de milhar e mantém ponto decimal
                s = s.replace(',', '')
            elif ',' in s and '.' in s:
                # Tem ambos separadores - precisa detectar qual é qual
                last_comma = s.rfind(',')
                last_dot = s.rfind('.')
                
                if last_dot > last_comma:
                    # Ponto após vírgula = formato americano (1,234.56)
                    s = s.replace(',', '')
                else:
                    # Vírgula após ponto = formato brasileiro (1.234,56)
                    parts = s.rsplit(',', 1)
                    if len(parts) == 2 and len(parts[1]) <= 2:
                        integer_part = parts[0].replace('.', '').replace(',', '')
                        s = integer_part + '.' + parts[1]
                    else:
                        s = s.replace('.', '').replace(',', '')
            elif ',' in s:
                # Só tem vírgula - formato brasileiro (1234,56 ou 1.234,56)
                parts = s.rsplit(',', 1)
                if len(parts) == 2 and len(parts[1]) <= 2:
                    integer_part = parts[0].replace('.', '').replace(',', '')
                    s = integer_part + '.' + parts[1]
                else:
                    s = s.replace('.', '').replace(',', '')
            # Se só tem ponto, já está no formato correto para float
            
            try:
                return float(s)
            except:
                return 0.0
        
        # Função para normalizar texto numérico para formato brasileiro (1.234,56)
        def to_br_format(val):
            if not val: return val
            s = str(val).strip()
            # Só processa se parecer um número
            if not re.match(r'^[\d\.,\-\s]+$', s):
                return s
            
            s = s.replace(' ', '')
            
            # Detecta formato americano (ex: 1,234.56 - vírgula como milhar, ponto como decimal)
            if re.match(r'^\d{1,3}(,\d{3})+\.\d{2}$', s):
                # É formato americano - converte para brasileiro
                # 1,234.56 -> 1.234,56
                parts = s.rsplit('.', 1)
                if len(parts) == 2:
                    integer_part = parts[0].replace(',', '.')  # vírgulas de milhar viram pontos
                    return integer_part + ',' + parts[1]
            elif ',' in s and '.' in s:
                # Tem ambos separadores - detecta qual é qual
                last_comma = s.rfind(',')
                last_dot = s.rfind('.')
                
                if last_dot > last_comma:
                    # Ponto após vírgula = formato americano (1,234.56)
                    parts = s.rsplit('.', 1)
                    if len(parts) == 2 and len(parts[1]) <= 2:
                        integer_part = parts[0].replace(',', '.')
                        return integer_part + ',' + parts[1]
                # Vírgula após ponto = já está em formato brasileiro
            elif '.' in s and ',' not in s:
                # Só tem ponto - pode ser formato americano sem milhar (ex: 458.67)
                parts = s.rsplit('.', 1)
                if len(parts) == 2 and len(parts[1]) == 2:
                    # Parece decimal - converte ponto para vírgula
                    return parts[0] + ',' + parts[1]
            
            return s
        
        # Preserva tabela bruta completa (normalizada para formato BR)
        result["tabela_bruta"] = [[to_br_format(str(c).strip()) for c in row] for row in table_data]
        result["resumo"]["total_linhas"] = len(table_data)
        if table_data:
            result["resumo"]["total_colunas"] = max(len(row) for row in table_data)
        
        # Detecta linhas de cabeçalho (geralmente as primeiras linhas sem competência)
        header_rows = []
        data_rows = []
        
        for row in table_data:
            # Verifica se a linha contém competência (MM/AAAA)
            has_competencia = False
            for cell in row:
                if re.search(r'\d{2}/\d{4}', str(cell)):
                    has_competencia = True
                    break
            
            if has_competencia:
                data_rows.append(row)
            else:
                # Pode ser cabeçalho ou linha de texto
                row_text = ' '.join(str(c).upper() for c in row if c)
                if any(keyword in row_text for keyword in ['COMPET', 'REMUN', 'LIMITE', 'CONTRIBU', 'DIFERENÇA', 'MÁXIM']):
                    header_rows.append(row)
                elif not any(c.strip() for c in row):
                    continue  # Pula linhas vazias
                else:
                    header_rows.append(row)
        
        result["cabecalhos"] = header_rows
        result["linhas_dados"] = data_rows
        
        # Processa linhas de dados para extrair registros estruturados
        competencias_encontradas = []
        
        for row in data_rows:
            # Encontra a competência na linha
            competencia = None
            comp_idx = -1
            
            for idx, cell in enumerate(row):
                match = re.search(r'(\d{2}/\d{4})', str(cell))
                if match:
                    competencia = match.group(1)
                    comp_idx = idx
                    break
            
            if not competencia:
                continue
            
            # Valida competência
            try:
                mes, ano = competencia.split('/')
                if not (1 <= int(mes) <= 13 and 1900 <= int(ano) <= 2100):
                    continue
            except:
                continue
            
            competencias_encontradas.append(competencia)
            
            # Captura TODOS os valores da linha (não filtra colunas!)
            valores_linha = []
            for idx, cell in enumerate(row):
                cell_str = str(cell).strip()
                if cell_str:
                    # Normaliza para formato brasileiro
                    cell_br = to_br_format(cell_str)
                    # Tenta converter para número se parecer numérico
                    if re.match(r'^[\d\.,\-]+$', cell_str.replace(' ', '')):
                        valores_linha.append({
                            "coluna": idx,
                            "valor_texto": cell_br,
                            "valor_numerico": to_float(cell_str)
                        })
                    else:
                        valores_linha.append({
                            "coluna": idx,
                            "valor_texto": cell_br,
                            "valor_numerico": None
                        })
            
            # Cria registro com TODOS os dados da linha (normalizado para BR)
            registro = {
                "competencia": competencia,
                "linha_completa": [to_br_format(str(c).strip()) for c in row],
                "valores": valores_linha
            }
            
            # Tenta extrair colunas específicas pela posição (última coluna = diferença, etc.)
            # Extrai valores numéricos da linha
            valores_numericos = []
            for cell in row:
                val = to_float(cell)
                if val != 0.0:
                    valores_numericos.append(val)
            
            # Atribui valores comuns se encontrados
            if len(valores_numericos) >= 1:
                registro["primeiro_valor"] = valores_numericos[0]
            if len(valores_numericos) >= 2:
                registro["segundo_valor"] = valores_numericos[1]
            if len(valores_numericos) >= 3:
                registro["terceiro_valor"] = valores_numericos[2]
            # Último valor geralmente é diferença ou valor importante
            if valores_numericos:
                registro["ultimo_valor"] = valores_numericos[-1]
            
            result["registros"].append(registro)
        
        # Calcula resumo
        if result["registros"]:
            result["resumo"]["total_competencias"] = len(result["registros"])
            
            # Período
            if competencias_encontradas:
                sorted_comps = sorted(competencias_encontradas, 
                                     key=lambda x: (int(x.split('/')[1]), int(x.split('/')[0])))
                result["resumo"]["periodo_inicio"] = sorted_comps[0]
                result["resumo"]["periodo_fim"] = sorted_comps[-1]
            
            # Soma da remuneração do empregado (coluna 7 - "Rem Empregado")
            # Coluna 7 = índice de valores 7 (0-indexed)
            total_remun_empregado = 0.0
            for r in result["registros"]:
                valores = r.get("valores", [])
                # Procura o valor na coluna 7
                for v in valores:
                    if v.get("coluna") == 7 and v.get("valor_numerico") is not None:
                        total_remun_empregado += v.get("valor_numerico", 0)
                        break
            result["resumo"]["total_remuneracao_empregado"] = total_remun_empregado
            
            # Soma dos valores retidos (coluna 10 - "TOTAL Contribuições")
            # Coluna 10 = índice de valores 10 (0-indexed)
            total_valor_retido = 0.0
            for r in result["registros"]:
                valores = r.get("valores", [])
                # Procura o valor na coluna 10
                for v in valores:
                    if v.get("coluna") == 10 and v.get("valor_numerico") is not None:
                        total_valor_retido += v.get("valor_numerico", 0)
                        break
            result["resumo"]["total_valor_retido"] = total_valor_retido
        
        return result

    def parse_informacoes_prestadas_table(self, ocr_text: str) -> Dict[str, Any]:
        """
        Parseia a tabela da página "Estas são as informações a serem prestadas".
        Extrai dados estruturados de contribuições por competência.
        
        Args:
            ocr_text: Texto OCR da página
        
        Returns:
            Dicionário com dados estruturados da tabela
        """
        result = {
            "registros": [],
            "resumo": {
                "total_competencias": 0,
                "periodo_inicio": None,
                "periodo_fim": None,
                "total_remuneracao_empregado": 0.0,
                "total_valor_retido": 0.0
            }
        }
        
        # Processa linha a linha
        lines = ocr_text.split('\n')
        
        for line in lines:
            # Busca padrão: competência MM/YYYY seguida de valores
            # Pattern: 10/2020   9.075,61   713,08|   ...   6.101,06
            match = re.search(r'(\d{2}/\d{4})\s+', line)
            if not match:
                continue
            
            competencia = match.group(1)
            
            # Pega apenas a parte da linha APÓS a competência
            resto_linha = line[match.end():]
            
            # Extrai valores no formato brasileiro (1.234,56 ou 1234,56)
            # Mínimo de 3 dígitos para evitar pegar ruído
            valores = re.findall(r'(\d{1,3}(?:\.\d{3})*,\d{2})', resto_linha)
            
            if not valores:
                continue
            
            # Converte para float
            valores_float = []
            for v in valores:
                try:
                    valor_float = float(v.replace('.', '').replace(',', '.'))
                    valores_float.append(valor_float)
                except:
                    continue
            
            if len(valores_float) < 2:
                continue
            
            # Filtra valores muito pequenos (provavelmente ruído do OCR)
            # Valores de contribuição geralmente são > 100
            valores_significativos = [v for v in valores_float if v >= 100]
            
            if len(valores_significativos) < 2:
                # Usa valores originais se filtro removeu demais
                valores_significativos = valores_float
            
            # Estrutura típica da tabela:
            # remuneracao | valor_retido | ... | remun_empregado | ... | limite_maximo
            remuneracao = valores_significativos[0] if len(valores_significativos) > 0 else 0.0
            valor_retido = valores_significativos[1] if len(valores_significativos) > 1 else 0.0
            
            # Limite máximo - procura valor entre 5000 e 9000 no final
            limite_maximo = 0.0
            for v in reversed(valores_significativos):
                if 5000 <= v <= 9000:
                    limite_maximo = v
                    break
            
            # Se não encontrou, usa a remuneração como fallback
            if limite_maximo == 0.0:
                limite_maximo = remuneracao
            
            # Remun_empregado - usa remuneração como fallback se não encontrar
            remun_empregado = remuneracao
            if len(valores_significativos) >= 3:
                for v in reversed(valores_significativos[:-1]):
                    if v > 1000:
                        remun_empregado = v
                        break
            
            # Registro com TODOS os campos sempre preenchidos
            registro = {
                "competencia": competencia,
                "remuneracao": remuneracao,
                "valor_retido": valor_retido,
                "limite_maximo": limite_maximo,
                "remun_empregado": remun_empregado
            }
            
            result["registros"].append(registro)
        
        # Calcula resumo
        if result["registros"]:
            competencias = [r["competencia"] for r in result["registros"]]
            # Filtra competências válidas (mês entre 01-13, ano entre 2015-2030)
            competencias_validas = []
            for c in competencias:
                try:
                    mes, ano = c.split('/')
                    if 1 <= int(mes) <= 13 and 2015 <= int(ano) <= 2030:
                        competencias_validas.append(c)
                except:
                    continue
            
            if competencias_validas:
                competencias_ordenadas = sorted(competencias_validas, key=lambda x: (int(x.split('/')[1]), int(x.split('/')[0])))
                result["resumo"]["periodo_inicio"] = competencias_ordenadas[0]
                result["resumo"]["periodo_fim"] = competencias_ordenadas[-1]
            
            result["resumo"]["total_competencias"] = len(result["registros"])
            result["resumo"]["total_remuneracao_empregado"] = sum(r.get("remun_empregado", r.get("remuneracao", 0)) for r in result["registros"])
            result["resumo"]["total_valor_retido"] = sum(r.get("valor_retido", 0) for r in result["registros"])
        
        return result

    def parse_key_value_pairs(self, text: str) -> Dict[str, str]:
        """
        Tenta extrair pares chave-valor do texto.
        
        Args:
            text: Texto bruto
        
        Returns:
            Dicionário com pares encontrados
        """
        data = {}
        
        # Padrões comuns em documentos legais/previdenciários
        patterns = [
            # NIT específico
            (r'NIT[:\s]+([\d\.\-/]+)', 'NIT'),
            # CPF
            (r'CPF[:\s]+(\d{3}\.?\d{3}\.?\d{3}-?\d{2})', 'CPF'),
            # Data de nascimento
            (r'(?:Data\s+(?:de\s+)?Nascimento|Nascimento)[:\s]+(\d{2}[/\-]\d{2}[/\-]\d{4})', 'Data de Nascimento'),
            # Nome (captura até quebra de linha ou fim do padrão)
            (r'(?:Nome|Interessado)[:\s]+([A-ZÀ-Ú][A-ZÀ-Ú\s]{3,50})', 'Nome'),
            # Processo
            (r'(?:Processo|Número)[:\s]+(\d[\d\.\-/]+)', 'Processo'),
            # Limite/Teto
            (r'(?:Limite|Teto)[:\s]+([\d\.,]+)', 'Limite Contribuicao'),
            # Remuneração
            (r'(?:Remuneração|Remunera[çc][ãa]o)[:\s]+([\d\.,]+)', 'Remuneracao'),
            # Contribuição
            (r'(?:Contribuição|Contribui[çc][ãa]o)[:\s]+([\d\.,]+)', 'Contribuicao'),
            # Diferença
            (r'(?:Diferença|Diferen[çc]a)[:\s]+([\d\.,]+)', 'Diferenca'),
        ]
        
        for pattern, key in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                if isinstance(match, tuple):
                    data[key] = match[0].strip()
                else:
                    data[key] = match.strip()
                break  # Pega só o primeiro match de cada padrão
        
        return data
    
    def extract_from_pdf(self, pdf_path: str, force_ocr_all: bool = False) -> Dict[str, Any]:
        """
        Extrai todos os dados de um PDF.
        
        Args:
            pdf_path: Caminho do PDF
            force_ocr_all: Se True, força OCR em todas as páginas. Se False, aplica OCR
                          apenas na página de "informações a serem prestadas"
        
        Returns:
            Dicionário com todos os dados extraídos
        """
        self.logger.info(f"📊 Extraindo dados para JSON: {os.path.basename(pdf_path)}")
        
        pdf = PdfReader(pdf_path)
        total_pages = len(pdf.pages)
        
        # Encontra a página de "informações a serem prestadas" para OCR
        informacoes_page = None
        search_term = "Estas são as informações a serem prestadas"
        
        if not force_ocr_all:
            self.logger.info(f"🔍 Buscando página de '{search_term[:40]}...'")
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                if search_term.upper() in text.upper():
                    informacoes_page = i
                    self.logger.info(f"   ✓ Página de informações encontrada: {i + 1}")
                    break
        
        result = {
            "metadata": {
                "arquivo_origem": os.path.basename(pdf_path),
                "total_paginas": total_pages,
                "data_extracao": datetime.now().isoformat(),
                "pagina_informacoes_ocr": informacoes_page + 1 if informacoes_page is not None else None,
            },
            "paginas": [],
            "tabelas_contribuicao": [],
            "valores_consolidados_ano": {},  # Valores Consolidados por Ano Civil
            "dados_consolidados": {},
            "informacoes_prestadas": {}  # Dados extraídos da página OCR
        }
        
        all_data = {}
        all_contributions = []
        
        for i, page in enumerate(pdf.pages):
            page_num = i + 1
            self.logger.info(f"   📄 Processando página {page_num}/{total_pages}")
            
            # Extrai texto normal
            text = self.extract_text_from_page(page)
            
            # Aplica OCR apenas se:
            # 1. force_ocr_all é True, ou
            # 2. É a página de informações a serem prestadas
            ocr_text = ""
            table_data = []
            should_ocr = force_ocr_all or (informacoes_page is not None and i == informacoes_page)
            
            if should_ocr and (HAS_OCR or HAS_TEXTRACT):
                if i == informacoes_page:
                    self.logger.info(f"      🔍 Aplicando OCR na página de informações ({page_num})...")
                else:
                    self.logger.info(f"      🔍 Aplicando OCR na página {page_num}...")
                    
                ocr_text = self.extract_text_with_ocr(pdf_path, page_num)
                if ocr_text:
                    self.logger.info(f"      ✓ OCR extraiu {len(ocr_text)} caracteres")
                
                # Extrai tabela estruturada apenas se aplicou OCR
                table_data = self.extract_table_from_image(pdf_path, page_num)
                if table_data:
                    self.logger.info(f"      ✓ Tabela extraída: {len(table_data)} linhas")
                
                # Se é a página de informações, armazena dados especiais
                if i == informacoes_page:
                    # Prioriza tabela estruturada do Textract (muito mais precisa)
                    if table_data and self.use_textract:
                        self.logger.info(f"      📊 Usando parser Textract para tabela estruturada")
                        tabela_estruturada = self.parse_textract_table(table_data)
                    else:
                        # Fallback para parser de texto
                        combined = f"{text}\n{ocr_text}" if text else ocr_text
                        tabela_estruturada = self.parse_informacoes_prestadas_table(combined)
                    
                    # Mantém apenas tabela_contribuicoes (sem dados_extraidos extra)
                    result["informacoes_prestadas"] = {
                        "pagina": page_num,
                        "tabela_contribuicoes": tabela_estruturada
                    }
            
            # Combina textos
            combined_text = text
            if ocr_text:
                combined_text = f"{text}\n{ocr_text}" if text else ocr_text
            
            # Extrai pares chave-valor
            page_data = self.parse_key_value_pairs(combined_text)
            
            # Extrai contribuições se houver tabela
            contributions = self.parse_contribution_table(combined_text)
            if contributions:
                all_contributions.extend(contributions)
            
            # Extrai valores consolidados por ano (se houver tabela "Valores Consolidados")
            if "Valores Consolidados" in combined_text or "Ano Civil" in combined_text:
                valores_ano = self.parse_consolidated_values(combined_text)
                if valores_ano:
                    result["valores_consolidados_ano"].update(valores_ano)
            
            # Atualiza dados consolidados
            all_data.update(page_data)
            
            # Adiciona página ao resultado (sem tabela_estruturada bruta)
            page_info = {
                "numero": page_num,
                "texto_completo": combined_text,
                "dados_extraidos": page_data,
                "usou_ocr": bool(ocr_text),
                "contribuicoes": contributions if contributions else None
            }
            result["paginas"].append(page_info)
        
        # Limpa dados consolidados para ter apenas campos úteis
        dados_limpos = {}
        campos_importantes = ['NIT', 'CPF', 'Data de Nascimento', 'Nome', 'Processo']
        for campo in campos_importantes:
            if campo in all_data:
                valor = all_data[campo]
                # Limpa quebras de linha e espaços extras
                if isinstance(valor, str):
                    valor = ' '.join(valor.split())
                    # Remove "Assunto" e textos indesejados do Nome
                    if campo == 'Nome':
                        valor = re.sub(r'\s*(Assunto|Data de nascimento).*$', '', valor, flags=re.IGNORECASE).strip()
                dados_limpos[campo] = valor
        
        result["dados_consolidados"] = dados_limpos
        result["tabelas_contribuicao"] = all_contributions
        
        self.logger.info(f"   ✅ Extração concluída: {len(all_data)} campos, {len(all_contributions)} contribuições")
        
        return result
    
    def save_json_cnis(self, data: Dict[str, Any], output_name: str) -> str:
        """
        Salva apenas os dados do CNIS (extrato previdenciário).
        
        Args:
            data: Dados completos extraídos
            output_name: Nome base do arquivo
        
        Returns:
            Caminho do arquivo JSON gerado
        """
        cnis_data = {
            "metadata": data.get("metadata", {}),
            "paginas": data.get("paginas", []),
            "tabelas_contribuicao": data.get("tabelas_contribuicao", []),
            "valores_consolidados_ano": data.get("valores_consolidados_ano", {}),
            "dados_consolidados": data.get("dados_consolidados", {})
        }
        
        # Remove informações da Receita
        output_path = os.path.join(self.output_dir, f"{output_name}_cnis.json")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(cnis_data, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"💾 JSON CNIS salvo: {output_path}")
        return output_path
    
    def save_json_receita(self, data: Dict[str, Any], output_name: str) -> str:
        """
        Salva apenas os dados da Receita Federal (tabela detalhada).
        
        Args:
            data: Dados completos extraídos
            output_name: Nome base do arquivo
        
        Returns:
            Caminho do arquivo JSON gerado
        """
        receita_data = {
            "metadata": data.get("metadata", {}),
            "dados_consolidados": data.get("dados_consolidados", {}),
            "informacoes_prestadas": data.get("informacoes_prestadas", {})
        }
        
        output_path = os.path.join(self.output_dir, f"{output_name}_receita.json")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(receita_data, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"💾 JSON Receita salvo: {output_path}")
        return output_path
    
    def save_txt_explicacoes(self, data: Dict[str, Any], output_name: str) -> str:
        """
        Salva o texto das explicações da Receita Federal em arquivo TXT.
        
        Args:
            data: Dados completos extraídos
            output_name: Nome base do arquivo
        
        Returns:
            Caminho do arquivo TXT gerado
        """
        output_path = os.path.join(self.output_dir, f"{output_name}_explicacoes.txt")
        
        # Busca nas páginas o texto que contém explicações da Receita
        explicacoes = []
        
        # Procura nas páginas por textos relevantes
        for pagina in data.get("paginas", []):
            texto = pagina.get("texto_completo", "")
            
            # Identifica páginas com explicações da Receita
            if any(keyword in texto for keyword in [
                "Estas são as informações a serem prestadas",
                "AUDITOR FISCAL DA RECEITA FEDERAL",
                "Instrução Normativa RFB",
                "Lei nº. 8.212",
                "salário de contribuição",
                "limite máximo"
            ]):
                explicacoes.append(f"{'='*80}")
                explicacoes.append(f"PÁGINA {pagina.get('numero')}")
                explicacoes.append(f"{'='*80}")
                explicacoes.append(texto)
                explicacoes.append("\n")
        
        # Se não encontrou nada específico, inclui texto de todas as páginas OCR
        if not explicacoes:
            for pagina in data.get("paginas", []):
                if pagina.get("usou_ocr"):
                    explicacoes.append(f"{'='*80}")
                    explicacoes.append(f"PÁGINA {pagina.get('numero')} (OCR)")
                    explicacoes.append(f"{'='*80}")
                    explicacoes.append(pagina.get("texto_completo", ""))
                    explicacoes.append("\n")
        
        texto_final = "\n".join(explicacoes) if explicacoes else "Nenhuma explicação encontrada."
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(texto_final)
        
        self.logger.info(f"💾 TXT Explicações salvo: {output_path}")
        return output_path
    
    def save_json(self, data: Dict[str, Any], output_name: str = None) -> str:
        """
        Salva os dados extraídos em um arquivo JSON.
        
        Args:
            data: Dados a serem salvos
            output_name: Nome do arquivo (opcional)
        
        Returns:
            Caminho do arquivo JSON gerado
        """
        if output_name is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_name = f"extrato_dados_{timestamp}.json"
        
        if not output_name.endswith('.json'):
            output_name += '.json'
        
        output_path = os.path.join(self.output_dir, output_name)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"💾 JSON salvo: {output_path}")
        
        return output_path
    
    def process_pdf_to_json(self, pdf_path: str, force_ocr: bool = False) -> tuple[str, Dict[str, Any]]:
        """
        Processa um PDF e gera 4 arquivos de saída:
        1. JSON completo (todos os dados)
        2. JSON CNIS (dados previdenciários)
        3. JSON Receita (tabela da Receita Federal)
        4. TXT Explicações (texto das explicações)
        
        Args:
            pdf_path: Caminho do PDF
            force_ocr: Força OCR em todas as páginas
        
        Returns:
            Tupla (caminho do JSON completo gerado, dados extraídos)
        """
        self.logger.info("=" * 60)
        self.logger.info("📋 INICIANDO EXTRAÇÃO PARA JSON")
        self.logger.info("=" * 60)
        
        # Extrai dados
        data = self.extract_from_pdf(pdf_path, force_ocr_all=force_ocr)
        
        # Gera nome base (sem extensão)
        base_name = os.path.splitext(os.path.basename(pdf_path))[0]
        
        # Salva os 4 arquivos
        self.logger.info("\n💾 Gerando arquivos de saída...")
        
        # 1. JSON Completo (compatibilidade)
        json_completo = self.save_json(data, f"{base_name}_completo.json")
        
        # 2. JSON CNIS (dados previdenciários)
        json_cnis = self.save_json_cnis(data, base_name)
        
        # 3. JSON Receita (tabela da Receita Federal)
        json_receita = self.save_json_receita(data, base_name)
        
        # 4. TXT Explicações (texto das explicações)
        txt_explicacoes = self.save_txt_explicacoes(data, base_name)
        
        self.logger.info("=" * 60)
        self.logger.info("✅ EXTRAÇÃO JSON CONCLUÍDA!")
        self.logger.info(f"📊 Campos extraídos: {len(data['dados_consolidados'])}")
        self.logger.info(f"📊 Contribuições: {len(data['tabelas_contribuicao'])}")
        self.logger.info(f"\n📁 Arquivos gerados:")
        self.logger.info(f"   1. Completo: {os.path.basename(json_completo)}")
        self.logger.info(f"   2. CNIS: {os.path.basename(json_cnis)}")
        self.logger.info(f"   3. Receita: {os.path.basename(json_receita)}")
        self.logger.info(f"   4. Explicações: {os.path.basename(txt_explicacoes)}")
        
        return json_completo, data

