# Dataset Builder - Gera cases.csv e competences.csv
import json
from pathlib import Path
from typing import List, Dict, Any
import csv
from collections import defaultdict

from ..schemas.v1 import NormalizedCase
from ..config import OUTPUT_DIR, SCHEMA_VERSION, get_teto_for_competencia


class DatasetBuilder:
    """Gera datasets a partir dos casos normalizados."""
    
    def __init__(self, normalized_dir: Path = None):
        self.normalized_dir = normalized_dir or OUTPUT_DIR / 'normalized' / SCHEMA_VERSION
        self.cases: List[NormalizedCase] = []
    
    def load_cases(self):
        """Carrega todos os casos normalizados."""
        self.cases = []
        
        if not self.normalized_dir.exists():
            return
        
        for filepath in self.normalized_dir.glob('*.json'):
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                case = NormalizedCase(**data)
                self.cases.append(case)
            except Exception as e:
                print(f"Erro ao carregar {filepath}: {e}")
    
    def calculate_features(self, case: NormalizedCase) -> Dict[str, Any]:
        """Calcula features agregadas para um caso."""
        features = {}
        
        # Fontes pagadoras
        features['num_fontes_pagadoras'] = len(case.fontes_pagadoras)
        
        # Contribuições CNIS
        contribuicoes = case.contribuicoes_cnis
        features['num_competencias_cnis'] = len(contribuicoes)
        
        if contribuicoes:
            remuneracoes = [c.remuneracao for c in contribuicoes]
            features['max_remuneracao'] = max(remuneracoes)
            features['min_remuneracao'] = min(remuneracoes)
            features['mean_remuneracao'] = sum(remuneracoes) / len(remuneracoes)
            features['total_remuneracao'] = sum(remuneracoes)
            features['qtd_competencias_acima_teto'] = sum(1 for c in contribuicoes if c.acima_teto)
            
            # Cálculo de proporções baseadas no CNIS (sem usar dados da Receita/Target)
            # Precisamos identificar o tipo de cada contribuição para calcular proporções reais
            total_rem_emp = 0.0
            total_rem_ci_11 = 0.0
            total_rem_ci_20 = 0.0
            
            from inss_predictor.config import CATEGORIA_EMPREGADO, CATEGORIA_CI_11_PERCENT, CATEGORIA_CI_20_PERCENT
            
            for c in contribuicoes:
                if c.categoria in CATEGORIA_EMPREGADO:
                    total_rem_emp += c.remuneracao
                elif c.categoria in CATEGORIA_CI_11_PERCENT:
                    total_rem_ci_11 += c.remuneracao
                elif c.categoria in CATEGORIA_CI_20_PERCENT:
                    total_rem_ci_20 += c.remuneracao
                else:
                    # Heurística se categoria for nula:
                    if c.fpas == 639: # Entidades beneficentes costumam ser empregados
                        total_rem_emp += c.remuneracao
                    else:
                        # Se não soubermos, distribuímos proporcionalmente ou ignoramos para a feature
                        pass
            
            total_rem = total_rem_emp + total_rem_ci_11 + total_rem_ci_20
            features['prop_rem_empregado'] = total_rem_emp / total_rem if total_rem > 0 else 0
            features['prop_rem_ci_11'] = total_rem_ci_11 / total_rem if total_rem > 0 else 0
            features['prop_rem_ci_20'] = total_rem_ci_20 / total_rem if total_rem > 0 else 0
        else:
            features['max_remuneracao'] = 0
            features['min_remuneracao'] = 0
            features['mean_remuneracao'] = 0
            features['total_remuneracao'] = 0
            features['qtd_competencias_acima_teto'] = 0
            features['prop_rem_empregado'] = 0
            features['prop_rem_ci_11'] = 0
            features['prop_rem_ci_20'] = 0
        
        # Flags de categorias
        reason_codes = set(case.reason_codes)
        features['has_CI'] = 'CI' in reason_codes or features['prop_rem_ci_11'] > 0 or features['prop_rem_ci_20'] > 0
        features['has_empregado'] = 'EMPREGADO' in reason_codes or features['prop_rem_empregado'] > 0
        features['has_aliquota_20'] = 'ALIQUOTA_20' in reason_codes or features['prop_rem_ci_20'] > 0
        features['has_fpas_639'] = 'FPAS_639' in reason_codes
        features['has_rpps'] = 'RPPS' in reason_codes
        features['has_multiplas_fontes'] = 'MULTIPLAS_FONTES' in reason_codes or features['num_fontes_pagadoras'] > 1
        
        # FPAS 639 (se disponível nas fontes)
        fpas_639_count = sum(1 for f in case.fontes_pagadoras if f.fpas == 639)
        features['num_fontes_fpas_639'] = fpas_639_count
        
        # Qualidade
        features['parse_quality'] = case.parse_quality
        features['num_warnings'] = len(case.warnings)
        
        return features
    
    def build_cases_csv(self) -> Path:
        """Gera cases.csv (wide format)."""
        output_dir = OUTPUT_DIR / 'datasets' / SCHEMA_VERSION
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / 'cases.csv'
        
        if not self.cases:
            self.load_cases()
        
        if not self.cases:
            return output_file
        
        # Calcula features para todos os casos
        rows = []
        for case in self.cases:
            features = self.calculate_features(case)
            row = {
                'case_id': case.case_id,
                'cpf': case.pessoa.cpf if case.pessoa else '',
                'nome': case.pessoa.nome if case.pessoa else '',
                'total_restituir_receita': case.total_restituir_receita or 0,
                'total_restituir_baseline': case.total_restituir_estimado_baseline or 0,
                **features
            }
            rows.append(row)
        
        # Escreve CSV
        if rows:
            fieldnames = list(rows[0].keys())
            with open(output_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
        
        return output_file
    
    def build_competences_csv(self) -> Path:
        """Gera competences.csv (long format)."""
        output_dir = OUTPUT_DIR / 'datasets' / SCHEMA_VERSION
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / 'competences.csv'
        
        if not self.cases:
            self.load_cases()
        
        rows = []
        for case in self.cases:
            # Contribuições do CNIS
            for contrib in case.contribuicoes_cnis:
                rows.append({
                    'case_id': case.case_id,
                    'competencia': contrib.competencia,
                    'fonte': 'cnis',
                    'remuneracao': contrib.remuneracao,
                    'valor_retido': contrib.valor_retido or 0,
                    'teto_vigente': contrib.teto_vigente or 0,
                    'acima_teto': contrib.acima_teto,
                    'fpas': contrib.fpas or '',
                    'categoria': contrib.categoria or '',
                })
            
            # Contribuições da Receita
            for contrib in case.contribuicoes_receita:
                rows.append({
                    'case_id': case.case_id,
                    'competencia': contrib.competencia,
                    'fonte': 'receita',
                    'remuneracao': contrib.total_remuneracao_empregado + 
                                   contrib.total_remuneracao_ci_11 +
                                   contrib.total_remuneracao_ci_20,
                    'valor_retido': contrib.total_contribuicoes,
                    'teto_vigente': contrib.salario_contribuicao_maximo,
                    'acima_teto': contrib.diferenca_restituir > 0,
                    'fpas': '',
                    'categoria': '',
                    'diferenca_restituir': contrib.diferenca_restituir,
                })
        
        # Escreve CSV
        if rows:
            fieldnames = ['case_id', 'competencia', 'fonte', 'remuneracao', 
                         'valor_retido', 'teto_vigente', 'acima_teto', 
                         'fpas', 'categoria', 'diferenca_restituir']
            with open(output_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
                writer.writeheader()
                writer.writerows(rows)
        
        return output_file
    
    def build_all(self) -> Dict[str, Path]:
        """Gera todos os datasets."""
        return {
            'cases': self.build_cases_csv(),
            'competences': self.build_competences_csv(),
        }
