# Baseline Predictor - Baseline determinístico
from typing import Dict, Any, List
from ..schemas.v1 import NormalizedCase


class BaselinePredictor:
    """Preditor baseline determinístico para TOTAL A RESTITUIR."""
    
    def __init__(self):
        self.name = "baseline_v1"
    
    def predict(self, case: NormalizedCase) -> float:
        """
        Prediz o valor a restituir usando regras determinísticas.
        
        Heurística:
        1. Soma as diferenças por competência quando disponíveis
        2. Se não disponível, calcula baseado em competências acima do teto
        """
        # Método 1: Soma das diferenças da tabela Receita
        if case.contribuicoes_receita:
            total_diff = sum(
                c.diferenca_restituir for c in case.contribuicoes_receita
            )
            if total_diff > 0:
                return total_diff
        
        # Método 2: Estimativa baseada em competências acima do teto
        total_estimado = 0.0
        for contrib in case.contribuicoes_cnis:
            if contrib.acima_teto and contrib.teto_vigente:
                excesso = contrib.remuneracao - contrib.teto_vigente
                if excesso > 0:
                    # Alíquota média de 11% sobre o excesso
                    total_estimado += excesso * 0.11
        
        return total_estimado
    
    def predict_with_features(self, features: Dict[str, Any]) -> float:
        """
        Prediz usando features calculadas.
        
        Features utilizadas:
        - num_competencias_acima_teto
        - total_remuneracao
        - mean_remuneracao
        """
        # Heurística simples baseada em features
        qtd_acima = features.get('qtd_competencias_acima_teto', 0)
        total_diff = features.get('total_diferenca_restituir', 0)
        
        if total_diff > 0:
            return total_diff
        
        # Estimativa: R$ 100-200 por competência acima do teto
        return qtd_acima * 150.0
    
    def evaluate(self, cases: List[NormalizedCase]) -> Dict[str, float]:
        """Avalia o baseline em uma lista de casos."""
        if not cases:
            return {'mae': 0, 'mape': 0, 'r2': 0}
        
        errors = []
        for case in cases:
            if case.total_restituir_receita is not None:
                pred = self.predict(case)
                actual = case.total_restituir_receita
                errors.append(abs(pred - actual))
        
        if not errors:
            return {'mae': 0, 'mape': 0, 'r2': 0}
        
        mae = sum(errors) / len(errors)
        
        return {
            'mae': mae,
            'n_cases': len(errors),
        }
