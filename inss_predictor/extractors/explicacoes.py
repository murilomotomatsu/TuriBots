# Explicações TXT Extractor
# Extrai reason_codes do arquivo *_explicacoes.txt

import re
from pathlib import Path
from typing import List, Dict, Any


class ExplicacoesExtractor:
    """Extrai reason codes do arquivo de explicações TXT."""
    
    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.text: str = ""
        self.warnings: List[str] = []
        
    def load(self) -> bool:
        """Carrega o arquivo TXT."""
        try:
            with open(self.filepath, 'r', encoding='utf-8') as f:
                self.text = f.read()
            return True
        except Exception as e:
            self.warnings.append(f"Erro ao carregar explicações: {e}")
            return False
    
    def extract_reason_codes(self) -> List[str]:
        """Extrai reason codes do texto."""
        codes: List[str] = []
        
        if not self.text:
            self.load()
        
        text = self.text.upper()
        
        # Padrões conhecidos
        patterns = [
            (r'CONTRIBUI[ÇC][AÃ]O.*ACIMA.*TETO', 'CONTRIB_ACIMA_TETO'),
            (r'M[UÚ]LTIPLAS?\s*FONTES?', 'MULTIPLAS_FONTES'),
            (r'CONTRIBUINTE\s*INDIVIDUAL', 'CI'),
            (r'AL[IÍ]QUOTA\s*11\s*%', 'ALIQUOTA_11'),
            (r'AL[IÍ]QUOTA\s*20\s*%', 'ALIQUOTA_20'),
            (r'FPAS\s*639', 'FPAS_639'),
            (r'REGIME\s*PR[OÓ]PRIO', 'RPPS'),
            (r'PRPPS', 'RPPS'),
            (r'EMPREGADO.*GERAL', 'EMPREGADO'),
            (r'CATEGORIA\s*\[?\s*1\s*,?\s*101\s*\]?', 'CAT_EMPREGADO'),
            (r'CATEGORIA\s*\[?\s*722\s*\]?', 'CAT_CI_722'),
            (r'LIMITE\s*M[AÁ]XIMO', 'LIMITE_MAXIMO'),
            (r'SAL[AÁ]RIO.*CONTRIBUI[ÇC][AÃ]O', 'SALARIO_CONTRIBUICAO'),
            (r'RESTIT[UÍ]I[ÇC][AÃ]O', 'RESTITUICAO'),
        ]
        
        for pattern, code in patterns:
            if re.search(pattern, text):
                if code not in codes:
                    codes.append(code)
        
        return codes
    
    def extract_fontes_pagadoras(self) -> List[Dict[str, str]]:
        """Extrai fontes pagadoras mencionadas no texto."""
        fontes = []
        
        if not self.text:
            self.load()
        
        # Padrão para tabela de fontes
        # Ex: "CLATA CLINICA... 02.873.946/0001-98 1.168.243.779-0 722"
        pattern = r'([A-Z\s\-\.]+)\s+(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})\s+([\d\.\-]+)\s+(\d+)'
        matches = re.findall(pattern, self.text)
        
        for match in matches:
            nome, cnpj, nit, categoria = match
            fontes.append({
                'nome': nome.strip(),
                'cnpj': cnpj,
                'nit': nit,
                'categoria': categoria,
            })
        
        return fontes
    
    def extract_periodo_analise(self) -> Dict[str, str]:
        """Extrai período mencionado nas explicações."""
        if not self.text:
            self.load()
        
        # Padrão: "competências de MM/AAAA a MM/AAAA"
        pattern = r'compet[eê]ncias?\s*de\s*(\d{2}/\d{4})\s*a\s*(\d{2}/\d{4})'
        match = re.search(pattern, self.text, re.IGNORECASE)
        
        if match:
            inicio_raw = match.group(1)
            fim_raw = match.group(2)
            return {
                "inicio": self._normalize_competencia(inicio_raw),
                "fim": self._normalize_competencia(fim_raw),
            }
        
        return {}
    
    def _normalize_competencia(self, comp: str) -> str:
        """Normaliza competência para formato YYYY-MM."""
        comp = str(comp).strip()
        if "/" in comp:
            parts = comp.split("/")
            if len(parts) == 2:
                if len(parts[0]) == 2:  # MM/YYYY
                    return f"{parts[1]}-{parts[0]}"
        return comp
    
    def extract_all(self) -> Dict[str, Any]:
        """Extrai todos os dados das explicações."""
        if not self.text:
            self.load()
        
        return {
            "reason_codes": self.extract_reason_codes(),
            "fontes_pagadoras": self.extract_fontes_pagadoras(),
            "periodo_analise": self.extract_periodo_analise(),
            "warnings": self.warnings,
        }
