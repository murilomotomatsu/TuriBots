# Model Evaluator - Métricas e análise
from typing import Dict, Any, List


class ModelEvaluator:
    """Avalia modelos e gera métricas."""
    
    def __init__(self):
        self.metrics: Dict[str, float] = {}
    
    def evaluate(
        self, 
        y_true: List[float], 
        y_pred: List[float]
    ) -> Dict[str, float]:
        """Calcula métricas de avaliação."""
        if not y_true or not y_pred:
            return {}
        
        n = len(y_true)
        
        # MAE
        errors = [abs(t - p) for t, p in zip(y_true, y_pred)]
        mae = sum(errors) / n
        
        # RMSE
        sq_errors = [(t - p) ** 2 for t, p in zip(y_true, y_pred)]
        rmse = (sum(sq_errors) / n) ** 0.5
        
        # MAPE
        mape_errors = []
        for t, p in zip(y_true, y_pred):
            if t > 0:
                mape_errors.append(abs(t - p) / t)
        mape = (sum(mape_errors) / len(mape_errors) * 100) if mape_errors else 0
        
        # % within thresholds
        within_5 = sum(1 for t, p in zip(y_true, y_pred) if abs(t - p) <= t * 0.05) / n * 100
        within_10 = sum(1 for t, p in zip(y_true, y_pred) if abs(t - p) <= t * 0.10) / n * 100
        
        self.metrics = {
            'mae': mae,
            'rmse': rmse,
            'mape': mape,
            'within_5_percent': within_5,
            'within_10_percent': within_10,
            'n_samples': n,
        }
        
        return self.metrics
    
    def get_worst_cases(
        self,
        case_ids: List[str],
        y_true: List[float],
        y_pred: List[float],
        top_n: int = 10
    ) -> List[Dict[str, Any]]:
        """Retorna os N piores casos (maior erro)."""
        cases = []
        for cid, t, p in zip(case_ids, y_true, y_pred):
            error = abs(t - p)
            error_pct = (error / t * 100) if t > 0 else 0
            cases.append({
                'case_id': cid,
                'actual': t,
                'predicted': p,
                'error': error,
                'error_pct': error_pct,
            })
        
        cases.sort(key=lambda x: x['error'], reverse=True)
        return cases[:top_n]
    
    def segment_by_error(
        self,
        case_ids: List[str],
        y_true: List[float],
        y_pred: List[float],
        features: List[Dict[str, Any]] = None
    ) -> Dict[str, List[str]]:
        """Segmenta casos por faixa de erro."""
        segments = {
            'low_error': [],      # < 5%
            'medium_error': [],   # 5-10%
            'high_error': [],     # 10-20%
            'very_high_error': [], # > 20%
        }
        
        for cid, t, p in zip(case_ids, y_true, y_pred):
            error_pct = (abs(t - p) / t * 100) if t > 0 else 0
            
            if error_pct < 5:
                segments['low_error'].append(cid)
            elif error_pct < 10:
                segments['medium_error'].append(cid)
            elif error_pct < 20:
                segments['high_error'].append(cid)
            else:
                segments['very_high_error'].append(cid)
        
        return segments
