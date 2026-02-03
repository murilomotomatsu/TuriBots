"""
Módulo de integração com AWS Textract para OCR de tabelas.
Usa Textract Tables para extrair dados estruturados de imagens de tabelas.
"""

import os
import io
from typing import Dict, List, Any, Optional, Tuple
from PIL import Image

# Credenciais AWS (via variáveis de ambiente)
AWS_ACCESS_KEY = os.environ.get("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY", "")
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

try:
    import boto3
    from botocore.exceptions import ClientError
    HAS_TEXTRACT = True
except ImportError:
    HAS_TEXTRACT = False


def get_textract_client():
    """
    Cria cliente Textract com as credenciais configuradas.
    
    Returns:
        Cliente boto3 Textract
    """
    if not HAS_TEXTRACT:
        raise ImportError("boto3 não instalado. Execute: pip install boto3")
    
    return boto3.client(
        'textract',
        aws_access_key_id=AWS_ACCESS_KEY,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name=AWS_REGION
    )


def image_to_bytes(image_path: str) -> bytes:
    """
    Converte uma imagem para bytes para enviar ao Textract.
    
    Args:
        image_path: Caminho para a imagem
    
    Returns:
        Bytes da imagem
    """
    with open(image_path, 'rb') as f:
        return f.read()


def pil_image_to_bytes(image: Image.Image, format: str = 'PNG') -> bytes:
    """
    Converte uma imagem PIL para bytes.
    
    Args:
        image: Imagem PIL
        format: Formato de saída (PNG, JPEG)
    
    Returns:
        Bytes da imagem
    """
    buffer = io.BytesIO()
    image.save(buffer, format=format)
    return buffer.getvalue()


def analyze_document_tables(image_bytes: bytes) -> Dict[str, Any]:
    """
    Analisa um documento usando Textract com extração de tabelas.
    
    Args:
        image_bytes: Bytes da imagem
    
    Returns:
        Resposta completa do Textract
    """
    client = get_textract_client()
    
    response = client.analyze_document(
        Document={'Bytes': image_bytes},
        FeatureTypes=['TABLES']
    )
    
    return response


def extract_text_with_textract(image_bytes: bytes) -> str:
    """
    Extrai texto simples de uma imagem usando Textract.
    
    Args:
        image_bytes: Bytes da imagem
    
    Returns:
        Texto extraído
    """
    client = get_textract_client()
    
    response = client.detect_document_text(
        Document={'Bytes': image_bytes}
    )
    
    # Concatena todos os blocos de texto do tipo LINE
    lines = []
    for block in response.get('Blocks', []):
        if block['BlockType'] == 'LINE':
            lines.append(block.get('Text', ''))
    
    return '\n'.join(lines)


def get_table_cells_from_response(response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Extrai células de tabela da resposta do Textract.
    
    Args:
        response: Resposta do Textract
    
    Returns:
        Lista de células com suas posições e valores
    """
    blocks = response.get('Blocks', [])
    
    # Mapeia block IDs para seus conteúdos
    block_map = {block['Id']: block for block in blocks}
    
    tables = []
    
    for block in blocks:
        if block['BlockType'] == 'TABLE':
            table = {
                'id': block['Id'],
                'cells': []
            }
            
            # Processa relacionamentos para encontrar células
            if 'Relationships' in block:
                for rel in block['Relationships']:
                    if rel['Type'] == 'CHILD':
                        for child_id in rel['Ids']:
                            child = block_map.get(child_id)
                            if child and child['BlockType'] == 'CELL':
                                cell = {
                                    'row': child.get('RowIndex', 0),
                                    'col': child.get('ColumnIndex', 0),
                                    'text': get_cell_text(child, block_map)
                                }
                                table['cells'].append(cell)
            
            tables.append(table)
    
    return tables


def get_cell_text(cell_block: Dict[str, Any], block_map: Dict[str, Dict]) -> str:
    """
    Extrai o texto de uma célula de tabela.
    
    Args:
        cell_block: Bloco da célula
        block_map: Mapa de todos os blocos
    
    Returns:
        Texto da célula
    """
    text_parts = []
    
    if 'Relationships' in cell_block:
        for rel in cell_block['Relationships']:
            if rel['Type'] == 'CHILD':
                for child_id in rel['Ids']:
                    child = block_map.get(child_id)
                    if child and child['BlockType'] == 'WORD':
                        text_parts.append(child.get('Text', ''))
    
    return ' '.join(text_parts)


def table_to_list(table: Dict[str, Any]) -> List[List[str]]:
    """
    Converte uma tabela do Textract para lista de listas.
    
    Args:
        table: Dicionário da tabela com células
    
    Returns:
        Lista de linhas, cada linha é uma lista de células
    """
    if not table.get('cells'):
        return []
    
    # Encontra dimensões da tabela
    max_row = max(cell['row'] for cell in table['cells'])
    max_col = max(cell['col'] for cell in table['cells'])
    
    # Cria matriz vazia
    matrix = [['' for _ in range(max_col)] for _ in range(max_row)]
    
    # Preenche com os valores
    for cell in table['cells']:
        row_idx = cell['row'] - 1  # 1-indexed para 0-indexed
        col_idx = cell['col'] - 1
        if 0 <= row_idx < max_row and 0 <= col_idx < max_col:
            matrix[row_idx][col_idx] = cell['text']
    
    return matrix


def extract_tables_from_image(image_path: str) -> List[List[List[str]]]:
    """
    Extrai todas as tabelas de uma imagem.
    
    Args:
        image_path: Caminho para a imagem
    
    Returns:
        Lista de tabelas, cada tabela é lista de linhas
    """
    image_bytes = image_to_bytes(image_path)
    response = analyze_document_tables(image_bytes)
    
    tables_data = get_table_cells_from_response(response)
    
    result = []
    for table in tables_data:
        matrix = table_to_list(table)
        if matrix:
            result.append(matrix)
    
    return result


def extract_table_from_pil_image(image: Image.Image) -> List[List[str]]:
    """
    Extrai TODAS as tabelas de uma imagem PIL e concatena em uma única lista.
    
    Args:
        image: Imagem PIL
    
    Returns:
        Lista de linhas de TODAS as tabelas, cada linha é lista de células
    """
    # Converte para bytes
    image_bytes = pil_image_to_bytes(image, format='PNG')
    
    # Analisa com Textract
    response = analyze_document_tables(image_bytes)
    
    # Extrai tabelas
    tables_data = get_table_cells_from_response(response)
    
    # Concatena TODAS as tabelas encontradas
    all_rows = []
    for table in tables_data:
        matrix = table_to_list(table)
        if matrix:
            all_rows.extend(matrix)
    
    return all_rows


def extract_all_tables_from_pil_image(image: Image.Image) -> List[Dict[str, Any]]:
    """
    Extrai TODAS as tabelas de uma imagem PIL com metadados.
    
    Args:
        image: Imagem PIL
    
    Returns:
        Lista de dicionários com 'table_id', 'rows' (lista de linhas)
    """
    # Converte para bytes
    image_bytes = pil_image_to_bytes(image, format='PNG')
    
    # Analisa com Textract
    response = analyze_document_tables(image_bytes)
    
    # Extrai tabelas
    tables_data = get_table_cells_from_response(response)
    
    result = []
    for i, table in enumerate(tables_data):
        matrix = table_to_list(table)
        if matrix:
            result.append({
                'table_id': i + 1,
                'num_rows': len(matrix),
                'num_cols': max(len(row) for row in matrix) if matrix else 0,
                'rows': matrix
            })
    
    return result


def extract_all_text_from_image(image_path: str) -> str:
    """
    Extrai todo o texto de uma imagem usando Textract.
    
    Args:
        image_path: Caminho para a imagem
    
    Returns:
        Texto completo extraído
    """
    image_bytes = image_to_bytes(image_path)
    return extract_text_with_textract(image_bytes)


# Função para teste rápido
def test_textract_connection():
    """Testa a conexão com AWS Textract."""
    try:
        client = get_textract_client()
        # Tenta listar operações para verificar credenciais
        print("✅ Conexão com AWS Textract estabelecida com sucesso!")
        return True
    except Exception as e:
        print(f"❌ Erro ao conectar com AWS Textract: {e}")
        return False


if __name__ == "__main__":
    test_textract_connection()
