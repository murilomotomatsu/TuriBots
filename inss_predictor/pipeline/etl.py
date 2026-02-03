# ETL Pipeline - Orquestra extração e normalização
from pathlib import Path
from typing import List, Dict, Any, Optional
import json

from ..schemas.v1 import (
    NormalizedCase,
    Pessoa,
    FontePagadora,
    Contribuicao,
    TipoFiliado,
)
from ..extractors import CNISExtractor, ReceitaExtractor, ExplicacoesExtractor
from ..config import OUTPUT_DIR, SCHEMA_VERSION


class ETLPipeline:
    """Pipeline ETL que processa um caso."""
    
    def __init__(self, case_dir: Path):
        self.case_dir = case_dir
        self.case_id = case_dir.name
        self.warnings: List[str] = []
        
        # Detecta arquivos disponíveis
        self.cnis_file = self._find_file('*_cnis.json')
        self.receita_file = self._find_file('*_receita.json')
        self.explicacoes_file = self._find_file('*_explicacoes.txt')
        self.completo_file = self._find_file('*_completo.json')
        self.normalizado_file = self._find_file('*_normalizado.json')
    
    def _find_file(self, pattern: str) -> Optional[Path]:
        """Encontra arquivo pelo padrão."""
        files = list(self.case_dir.glob(pattern))
        return files[0] if files else None
    
    def process(self) -> NormalizedCase:
        """Processa o caso e retorna estrutura normalizada."""
        # Extrai dados de cada fonte
        cnis_data = self._extract_cnis()
        receita_data = self._extract_receita()
        explicacoes_data = self._extract_explicacoes()
        
        # Monta pessoa (prioriza receita, depois cnis)
        pessoa = self._build_pessoa(cnis_data, receita_data)
        
        # Monta período de análise
        periodo = self._build_periodo(cnis_data, receita_data, explicacoes_data)
        
        # Monta fontes pagadoras
        fontes = self._build_fontes(cnis_data, explicacoes_data)
        
        # Monta contribuições
        contribuicoes_cnis = cnis_data.get('contribuicoes', [])
        contribuicoes_receita = receita_data.get('contribuicoes', [])
        
        # Monta reason codes
        reason_codes = explicacoes_data.get('reason_codes', [])
        
        # Total a restituir
        total_restituir = receita_data.get('total_restituir')
        
        # Raw refs
        raw_refs = {}
        if self.cnis_file:
            raw_refs['cnis'] = str(self.cnis_file)
        if self.receita_file:
            raw_refs['receita'] = str(self.receita_file)
        if self.explicacoes_file:
            raw_refs['explicacoes'] = str(self.explicacoes_file)
        
        # Calcula qualidade do parse
        parse_quality = self._calculate_parse_quality(
            cnis_data, receita_data, explicacoes_data
        )
        
        # Junta warnings
        all_warnings = (
            cnis_data.get('warnings', []) +
            receita_data.get('warnings', []) +
            explicacoes_data.get('warnings', []) +
            self.warnings
        )
        
        return NormalizedCase(
            case_id=self.case_id,
            pessoa=pessoa,
            periodo_analise=periodo,
            fontes_pagadoras=fontes,
            contribuicoes_cnis=contribuicoes_cnis,
            contribuicoes_receita=contribuicoes_receita,
            total_restituir_receita=total_restituir,
            reason_codes=reason_codes,
            parse_quality=parse_quality,
            warnings=all_warnings,
            raw_refs=raw_refs,
        )
    
    def _extract_cnis(self) -> Dict[str, Any]:
        """Extrai dados do CNIS."""
        if not self.cnis_file:
            self.warnings.append("Arquivo CNIS não encontrado")
            return {'warnings': []}
        
        extractor = CNISExtractor(self.cnis_file)
        extractor.load()
        return extractor.extract_all()
    
    def _extract_receita(self) -> Dict[str, Any]:
        """Extrai dados da Receita."""
        if not self.receita_file:
            self.warnings.append("Arquivo Receita não encontrado")
            return {'warnings': []}
        
        extractor = ReceitaExtractor(self.receita_file)
        extractor.load()
        return extractor.extract_all()
    
    def _extract_explicacoes(self) -> Dict[str, Any]:
        """Extrai dados das explicações."""
        if not self.explicacoes_file:
            return {'warnings': []}
        
        extractor = ExplicacoesExtractor(self.explicacoes_file)
        extractor.load()
        return extractor.extract_all()
    
    def _build_pessoa(
        self, 
        cnis_data: Dict[str, Any], 
        receita_data: Dict[str, Any]
    ) -> Pessoa:
        """Constrói dados da pessoa."""
        # Prioriza dados consolidados da Receita
        dados_consolidados = receita_data.get('dados_consolidados', {})
        cnis_pessoa = cnis_data.get('pessoa')
        
        nome = dados_consolidados.get('Nome', '')
        cpf = dados_consolidados.get('CPF', '')
        nit = dados_consolidados.get('NIT', '')
        data_nasc = dados_consolidados.get('Data de Nascimento', '')
        
        # Fallback para CNIS
        if not cpf and cnis_pessoa:
            cpf = cnis_pessoa.cpf
        if not nome and cnis_pessoa:
            nome = cnis_pessoa.nome
        if not nit and cnis_pessoa:
            nit = cnis_pessoa.nit
        if not data_nasc and cnis_pessoa:
            data_nasc = cnis_pessoa.data_nascimento
        
        return Pessoa(
            nome=nome or self.case_id,
            cpf=cpf or '',
            nit=nit,
            data_nascimento=data_nasc,
        )
    
    def _build_periodo(
        self,
        cnis_data: Dict[str, Any],
        receita_data: Dict[str, Any],
        explicacoes_data: Dict[str, Any]
    ) -> Dict[str, str]:
        """Constrói período de análise."""
        # Prioriza explicações (definição oficial), depois receita, depois cnis
        periodo = explicacoes_data.get('periodo_analise', {})
        if not periodo:
            periodo = receita_data.get('periodo_analise', {})
        if not periodo:
            periodo = cnis_data.get('periodo_analise', {})
        return periodo
    
    def _build_fontes(
        self,
        cnis_data: Dict[str, Any],
        explicacoes_data: Dict[str, Any]
    ) -> List[FontePagadora]:
        """Constrói lista de fontes pagadoras."""
        fontes_cnis = cnis_data.get('fontes_pagadoras', [])
        fontes_exp = explicacoes_data.get('fontes_pagadoras', [])
        
        # Combina, usando CNPJ como chave
        fontes_dict: Dict[str, FontePagadora] = {}
        
        for f in fontes_cnis:
            if isinstance(f, FontePagadora):
                fontes_dict[f.cnpj_cpf] = f
            elif isinstance(f, dict):
                cnpj = f.get('cnpj', f.get('cnpj_cpf', ''))
                if cnpj:
                    fontes_dict[cnpj] = FontePagadora(
                        cnpj_cpf=cnpj,
                        nome=f.get('nome'),
                        categoria=int(f.get('categoria', 0)) if f.get('categoria') else None,
                    )
        
        for f in fontes_exp:
            cnpj = f.get('cnpj', '')
            if cnpj and cnpj not in fontes_dict:
                fontes_dict[cnpj] = FontePagadora(
                    cnpj_cpf=cnpj,
                    nome=f.get('nome'),
                    nit=f.get('nit'),
                    categoria=int(f['categoria']) if f.get('categoria') else None,
                )
        
        return list(fontes_dict.values())
    
    def _calculate_parse_quality(
        self,
        cnis_data: Dict[str, Any],
        receita_data: Dict[str, Any],
        explicacoes_data: Dict[str, Any]
    ) -> float:
        """Calcula score de qualidade do parse (0.0 a 1.0)."""
        score = 1.0
        
        # Penaliza warnings
        total_warnings = (
            len(cnis_data.get('warnings', [])) +
            len(receita_data.get('warnings', [])) +
            len(explicacoes_data.get('warnings', [])) +
            len(self.warnings)
        )
        score -= min(0.3, total_warnings * 0.05)
        
        # Penaliza se faltam arquivos essenciais
        if not self.cnis_file:
            score -= 0.2
        if not self.receita_file:
            score -= 0.3
        
        # Penaliza se não conseguiu extrair total a restituir
        if not receita_data.get('total_restituir'):
            score -= 0.2
        
        return max(0.0, min(1.0, score))
    
    def save(self, normalized: NormalizedCase) -> Path:
        """Salva caso normalizado."""
        output_dir = OUTPUT_DIR / 'normalized' / SCHEMA_VERSION
        output_dir.mkdir(parents=True, exist_ok=True)
        
        output_file = output_dir / f"{self.case_id}.json"
        output_file.write_text(normalized.to_json(), encoding='utf-8')
        
        return output_file
