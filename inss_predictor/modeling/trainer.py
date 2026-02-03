# Model Trainer - Treino ML com LightGBM
import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import csv

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

from ..config import OUTPUT_DIR, SCHEMA_VERSION


class ModelTrainer:
    """Treina modelo ML para prever TOTAL A RESTITUIR."""
    
    # Features a usar no modelo
    FEATURE_COLS = [
        'num_fontes_pagadoras',
        'num_competencias_cnis',
        'max_remuneracao',
        'mean_remuneracao',
        'total_remuneracao',
        'qtd_competencias_acima_teto',
        'prop_rem_empregado',
        'prop_rem_ci_11',
        'prop_rem_ci_20',
        'has_CI',
        'has_empregado',
        'has_aliquota_20',
        'has_fpas_639',
        'has_rpps',
        'has_multiplas_fontes',
        'num_fontes_fpas_639',
        'parse_quality',
    ]
    
    TARGET_COL = 'total_restituir_receita'
    
    def __init__(self):
        self.model = None
        self.feature_importance: Dict[str, float] = {}
        self.metrics: Dict[str, float] = {}
    
    def load_data(self, csv_path: Optional[Path] = None) -> Tuple[list, list, list]:
        """Carrega dados do CSV."""
        if csv_path is None:
            csv_path = OUTPUT_DIR / 'datasets' / SCHEMA_VERSION / 'cases.csv'
        
        if not csv_path.exists():
            return [], [], []
        
        X = []
        y = []
        case_ids = []
        
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                target = float(row.get(self.TARGET_COL, 0) or 0)
                if target <= 0:
                    continue  # Skip casos sem target
                
                features = []
                for col in self.FEATURE_COLS:
                    val = row.get(col, 0)
                    if isinstance(val, str):
                        if val.lower() in ('true', '1'):
                            val = 1.0
                        elif val.lower() in ('false', '0', ''):
                            val = 0.0
                        else:
                            try:
                                val = float(val)
                            except:
                                val = 0.0
                    features.append(float(val or 0))
                
                X.append(features)
                y.append(target)
                case_ids.append(row.get('case_id', ''))
        
        return X, y, case_ids
    
    def train(self, X: list, y: list) -> Dict[str, float]:
        """
        Treina modelo. 
        Usa regressão linear simples se não tiver sklearn/lightgbm.
        """
        if len(X) < 2:
            return {'error': 'Dados insuficientes para treino'}
        
        # Tenta usar sklearn/lightgbm
        try:
            return self._train_with_sklearn(X, y)
        except ImportError:
            return self._train_simple(X, y)
    
    def _train_with_sklearn(self, X: list, y: list) -> Dict[str, float]:
        """Treina com sklearn."""
        from sklearn.model_selection import cross_val_score, KFold
        from sklearn.ensemble import GradientBoostingRegressor
        from sklearn.linear_model import ElasticNet
        import numpy as np
        
        X = np.array(X)
        y = np.array(y)
        
        # Modelo: Gradient Boosting (funciona sem LightGBM)
        self.model = GradientBoostingRegressor(
            n_estimators=100,
            max_depth=4,
            learning_rate=0.1,
            random_state=42
        )
        
        # Cross-validation
        kfold = KFold(n_splits=min(5, len(X)), shuffle=True, random_state=42)
        
        # MAE
        mae_scores = cross_val_score(self.model, X, y, cv=kfold, scoring='neg_mean_absolute_error')
        mae = -mae_scores.mean()
        
        # Treina modelo final
        self.model.fit(X, y)
        
        # Feature importance
        if hasattr(self.model, 'feature_importances_'):
            for i, col in enumerate(self.FEATURE_COLS):
                self.feature_importance[col] = float(self.model.feature_importances_[i])
        
        # Predições
        y_pred = self.model.predict(X)
        
        # Métricas
        mape = np.mean(np.abs((y - y_pred) / np.clip(y, 1, None))) * 100
        within_5 = np.mean(np.abs(y - y_pred) <= (y * 0.05)) * 100
        within_10 = np.mean(np.abs(y - y_pred) <= (y * 0.10)) * 100
        
        self.metrics = {
            'mae': float(mae),
            'mape': float(mape),
            'within_5_percent': float(within_5),
            'within_10_percent': float(within_10),
            'n_samples': len(y),
        }
        
        return self.metrics
    
    def _train_simple(self, X: list, y: list) -> Dict[str, float]:
        """Treino simples sem sklearn (fallback)."""
        # Usa média como predição simples
        mean_y = sum(y) / len(y)
        
        errors = [abs(yi - mean_y) for yi in y]
        mae = sum(errors) / len(errors)
        
        self.metrics = {
            'mae': mae,
            'method': 'mean_baseline',
            'n_samples': len(y),
        }
        
        return self.metrics
    
    def predict(self, features: List[float]) -> float:
        """Faz predição para um caso."""
        if self.model is None:
            return 0.0
        
        try:
            import numpy as np
            pred = self.model.predict(np.array([features]))
            return float(pred[0])
        except:
            return 0.0
    
    def get_low_confidence_cases(
        self, 
        X: list, 
        y: list, 
        case_ids: list,
        threshold: float = 0.2
    ) -> List[Dict[str, Any]]:
        """Identifica casos de baixa confiança (erro alto)."""
        if self.model is None or not X:
            return []
        
        try:
            import numpy as np
            y_pred = self.model.predict(np.array(X))
            
            low_conf = []
            for i, (pred, actual, cid) in enumerate(zip(y_pred, y, case_ids)):
                error_pct = abs(pred - actual) / max(actual, 1)
                if error_pct > threshold:
                    low_conf.append({
                        'case_id': cid,
                        'actual': actual,
                        'predicted': pred,
                        'error': abs(pred - actual),
                        'error_pct': error_pct * 100,
                    })
            
            return sorted(low_conf, key=lambda x: x['error'], reverse=True)
        except:
            return []
    
    def save_model(self, path: Path):
        """Salva modelo treinado."""
        import pickle
        with open(path, 'wb') as f:
            pickle.dump({
                'model': self.model,
                'feature_cols': self.FEATURE_COLS,
                'metrics': self.metrics,
                'feature_importance': self.feature_importance,
            }, f)
    
    def load_model(self, path: Path):
        """Carrega modelo salvo."""
        import pickle
        with open(path, 'rb') as f:
            data = pickle.load(f)
            self.model = data['model']
            self.metrics = data.get('metrics', {})
            self.feature_importance = data.get('feature_importance', {})
