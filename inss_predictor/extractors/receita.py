# Receita JSON Extractor
# Extrai dados do arquivo *_receita.json incluindo TOTAL A RESTITUIR

import json
import re
from pathlib import Path
from typing import List, Dict, Any, Optional

from ..schemas.v1 import ContribuicaoReceita


class ReceitaExtractor:
    """Extrai dados do arquivo Receita JSON."""
    
    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.data: Dict[str, Any] = {}
        self.warnings: List[str] = []
        
    def load(self) -> bool:
        """Carrega o arquivo JSON."""
        try:
            with open(self.filepath, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            return True
        except Exception as e:
            self.warnings.append(f"Erro ao carregar Receita: {e}")
            return False
    
    def extract_total_restituir(self) -> Optional[float]:
        """Extrai o TOTAL A RESTITUIR do arquivo Receita."""
        # Busca em informacoes_prestadas.tabela_contribuicoes.cabecalhos
        info_prest = self.data.get('informacoes_prestadas', {})
        tabela = info_prest.get('tabela_contribuicoes', {})
        cabecalhos = tabela.get('cabecalhos', [])
        
        for cab in cabecalhos:
            if not isinstance(cab, list):
                continue
            for i, item in enumerate(cab):
                if item and 'RESTITUIR' in str(item).upper():
                    # Próximo item pode ser o valor
                    if i + 1 < len(cab):
                        valor_str = cab[i + 1]
                        valor = self._parse_valor(valor_str)
                        if valor is not None:
                            return valor
                # Ou pode ser "ORIGINAL" seguido do valor
                if item and 'ORIGINAL' in str(item).upper():
                    if i + 1 < len(cab):
                        valor_str = cab[i + 1]
                        valor = self._parse_valor(valor_str)
                        if valor is not None:
                            return valor
        
        # Fallback: soma das diferenças por competência
        total_diff = 0.0
        linhas = tabela.get('linhas_dados', [])
        for linha in linhas:
            if isinstance(linha, list) and len(linha) > 13:
                # Última coluna é DIFERENÇA
                diff = self._parse_valor(linha[-1])
                if diff:
                    total_diff += diff
        
        if total_diff > 0:
            return total_diff
        
        self.warnings.append("Não foi possível extrair TOTAL A RESTITUIR")
        return None
    
    def extract_contribuicoes(self) -> List[ContribuicaoReceita]:
        """Extrai contribuições da tabela da Receita."""
        contribuicoes: List[ContribuicaoReceita] = []
        
        info_prest = self.data.get('informacoes_prestadas', {})
        tabela = info_prest.get('tabela_contribuicoes', {})
        linhas = tabela.get('linhas_dados', [])
        
        # Pula a primeira linha (contratantes)
        for linha in linhas:
            if not isinstance(linha, list) or len(linha) < 10:
                continue
            
            # Primeira coluna é competência (formato MM/YYYY ou texto)
            comp_raw = str(linha[0]).strip()
            if not comp_raw or not re.match(r'\d{2}/\d{4}', comp_raw):
                continue  # Ignora linhas que não são competências
            
            competencia = self._normalize_competencia(comp_raw)
            
            # Estrutura da linha:
            # [0] Competência
            # [1] Rem NIT1 Cat722
            # [2] Val Retido NIT1
            # [3] Rem NIT1 Cat101
            # [4] Val Retido NIT1 Cat101
            # [5] Rem NIT2
            # [6] Val Retido NIT2
            # [7] Rem Empregado Total
            # [8] Remun (11%)
            # [9] Remun (20%)
            # [10] Contribuições Total
            # [11] Salário Contribuição
            # [12] Contribuição Máxima
            # [13] Diferença
            
            contrib = ContribuicaoReceita(
                competencia=competencia,
                total_remuneracao_empregado=self._parse_valor(linha[7]) if len(linha) > 7 else 0.0,
                total_remuneracao_ci_11=self._parse_valor(linha[8]) if len(linha) > 8 else 0.0,
                total_remuneracao_ci_20=self._parse_valor(linha[9]) if len(linha) > 9 else 0.0,
                total_contribuicoes=self._parse_valor(linha[10]) if len(linha) > 10 else 0.0,
                salario_contribuicao_maximo=self._parse_valor(linha[11]) if len(linha) > 11 else 0.0,
                contribuicao_maxima=self._parse_valor(linha[12]) if len(linha) > 12 else 0.0,
                diferenca_restituir=self._parse_valor(linha[13]) if len(linha) > 13 else 0.0,
            )
            
            # Adiciona detalhes por NIT/categoria
            nit_cats = []
            if len(linha) > 2:
                nit_cats.append({
                    'remuneracao': self._parse_valor(linha[1]),
                    'valor_retido': self._parse_valor(linha[2]),
                })
            if len(linha) > 4:
                nit_cats.append({
                    'remuneracao': self._parse_valor(linha[3]),
                    'valor_retido': self._parse_valor(linha[4]),
                })
            if len(linha) > 6:
                nit_cats.append({
                    'remuneracao': self._parse_valor(linha[5]),
                    'valor_retido': self._parse_valor(linha[6]),
                })
            contrib.nit_categorias = nit_cats
            
            contribuicoes.append(contrib)
        
        return contribuicoes
    
    def extract_dados_consolidados(self) -> Dict[str, str]:
        """Extrai dados consolidados (pessoa)."""
        return self.data.get('dados_consolidados', {})
    
    def extract_periodo_analise(self) -> Dict[str, str]:
        """Detecta período de análise baseado nas contribuições."""
        contribuicoes = self.extract_contribuicoes()
        if not contribuicoes:
            return {}
        
        competencias = [c.competencia for c in contribuicoes if c.competencia]
        competencias.sort()
        
        return {
            "inicio": competencias[0] if competencias else "",
            "fim": competencias[-1] if competencias else "",
        }
    
    def _parse_valor(self, valor: Any) -> float:
        """Converte valor para float."""
        if valor is None:
            return 0.0
        if isinstance(valor, (int, float)):
            return float(valor)
        
        s = str(valor).strip()
        if not s or s == '':
            return 0.0
        
        # Remove pontos de milhar, troca vírgula por ponto
        s = s.replace('.', '').replace(',', '.')
        
        try:
            return float(s)
        except:
            return 0.0
    
    def _normalize_competencia(self, comp: str) -> str:
        """Normaliza competência para formato YYYY-MM."""
        comp = str(comp).strip()
        if "/" in comp:
            parts = comp.split("/")
            if len(parts) == 2:
                if len(parts[0]) == 2:  # MM/YYYY
                    return f"{parts[1]}-{parts[0]}"
                else:  # YYYY/MM
                    return f"{parts[0]}-{parts[1]}"
        return comp
    
    def extract_all(self) -> Dict[str, Any]:
        """Extrai todos os dados da Receita."""
        if not self.data:
            self.load()
        
        return {
            "total_restituir": self.extract_total_restituir(),
            "contribuicoes": self.extract_contribuicoes(),
            "dados_consolidados": self.extract_dados_consolidados(),
            "periodo_analise": self.extract_periodo_analise(),
            "warnings": self.warnings,
        }
