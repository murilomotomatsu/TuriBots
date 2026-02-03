# CNIS JSON Extractor
# Extrai dados do arquivo *_cnis.json

import json
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

from ..schemas.v1 import (
    Pessoa,
    FontePagadora,
    Contribuicao,
    TipoFiliado,
)
from ..config import get_teto_for_competencia


class CNISExtractor:
    """Extrai dados do arquivo CNIS JSON."""
    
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
            self.warnings.append(f"Erro ao carregar CNIS: {e}")
            return False
    
    def extract_pessoa(self) -> Optional[Pessoa]:
        """Extrai dados da pessoa do CNIS."""
        paginas = self.data.get('paginas', [])
        if not paginas:
            return None
        
        # Pega dados da primeira página que tenha
        for pagina in paginas:
            dados = pagina.get('dados_extraidos', {})
            if dados:
                nome = dados.get('Nome', '')
                # Limpa nome se tiver quebra de linha
                if '\n' in nome:
                    nome = nome.split('\n')[0].strip()
                
                cpf = dados.get('CPF', '')
                nit = dados.get('NIT', '')
                data_nasc = dados.get('Data de Nascimento', '')
                
                if cpf:
                    return Pessoa(
                        nome=nome,
                        cpf=cpf,
                        nit=nit,
                        data_nascimento=data_nasc,
                    )
        
        self.warnings.append("Não foi possível extrair dados da pessoa do CNIS")
        return None
    
    def extract_fontes_pagadoras(self) -> List[FontePagadora]:
        """Extrai fontes pagadoras do texto do CNIS."""
        fontes: Dict[str, FontePagadora] = {}
        
        paginas = self.data.get('paginas', [])
        for pagina in paginas:
            texto = pagina.get('texto_completo', '')
            
            # Padrão para encontrar CNPJs
            cnpjs = re.findall(r'\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}', texto)
            for cnpj in cnpjs:
                cnpj_limpo = re.sub(r'[^\d]', '', cnpj)
                if cnpj_limpo not in fontes:
                    # Detecta tipo de filiado
                    tipo = TipoFiliado.DESCONHECIDO
                    if 'Contribuinte Individual' in texto:
                        tipo = TipoFiliado.CONTRIBUINTE_INDIVIDUAL
                    elif 'Empregado' in texto:
                        tipo = TipoFiliado.EMPREGADO
                    elif 'PRPPS' in texto:
                        tipo = TipoFiliado.RPPS
                    
                    fontes[cnpj_limpo] = FontePagadora(
                        cnpj_cpf=cnpj_limpo,
                        tipo_filiado=tipo,
                    )
        
        return list(fontes.values())
    
    def extract_contribuicoes(self) -> List[Contribuicao]:
        """Extrai contribuições das páginas do CNIS."""
        contribuicoes: List[Contribuicao] = []
        
        paginas = self.data.get('paginas', [])
        for pagina in paginas:
            contribs = pagina.get('contribuicoes', [])
            if not contribs:
                continue
            
            for contrib in contribs:
                competencia_raw = contrib.get('competencia', '')
                remuneracao = contrib.get('remuneracao', 0.0)
                
                if not competencia_raw or remuneracao is None:
                    continue
                
                # Normaliza competência
                competencia = self._normalize_competencia(competencia_raw)
                
                # Verifica se está acima do teto
                teto = get_teto_for_competencia(competencia)
                acima_teto = remuneracao > teto if teto else False
                
                contribuicoes.append(Contribuicao(
                    competencia=competencia,
                    competencia_raw=competencia_raw,
                    remuneracao=float(remuneracao),
                    teto_vigente=teto,
                    acima_teto=acima_teto,
                ))
        
        return contribuicoes
    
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
    
    def extract_all(self) -> Dict[str, Any]:
        """Extrai todos os dados do CNIS."""
        if not self.data:
            self.load()
        
        return {
            "pessoa": self.extract_pessoa(),
            "fontes_pagadoras": self.extract_fontes_pagadoras(),
            "contribuicoes": self.extract_contribuicoes(),
            "periodo_analise": self.extract_periodo_analise(),
            "warnings": self.warnings,
        }
