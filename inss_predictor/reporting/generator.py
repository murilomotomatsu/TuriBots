# Report Generator - Gera report.md e error_cases.csv
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List
import csv

from ..config import REPORTS_DIR, SCHEMA_VERSION


class ReportGenerator:
    """Gera relatórios da pipeline."""
    
    def __init__(self):
        self.output_dir = REPORTS_DIR / SCHEMA_VERSION
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_report(
        self,
        manifest_summary: Dict[str, Any],
        baseline_metrics: Dict[str, float],
        ml_metrics: Dict[str, float],
        feature_importance: Dict[str, float],
        worst_cases: List[Dict[str, Any]],
        error_segments: Dict[str, List[str]],
    ) -> Path:
        """Gera report.md completo."""
        report_path = self.output_dir / 'report.md'
        
        lines = []
        lines.append("# INSS Predictor - Relatório de Análise")
        lines.append("")
        lines.append(f"**Gerado em:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"**Schema Version:** {SCHEMA_VERSION}")
        lines.append("")
        
        # Resumo da Pipeline
        lines.append("## 1. Resumo da Pipeline")
        lines.append("")
        lines.append("| Métrica | Valor |")
        lines.append("|---------|-------|")
        lines.append(f"| Total de casos | {manifest_summary.get('total_cases', 0)} |")
        lines.append(f"| Casos OK | {manifest_summary.get('success_count', 0)} |")
        lines.append(f"| Casos retry_pro | {manifest_summary.get('retry_pro_count', 0)} |")
        lines.append(f"| Casos failed | {manifest_summary.get('failed_count', 0)} |")
        lines.append(f"| Taxa de sucesso | {manifest_summary.get('success_rate', 0):.1%} |")
        lines.append("")
        
        # Métricas do Baseline
        lines.append("## 2. Baseline Determinístico")
        lines.append("")
        if baseline_metrics:
            lines.append("| Métrica | Valor |")
            lines.append("|---------|-------|")
            for k, v in baseline_metrics.items():
                if isinstance(v, float):
                    lines.append(f"| {k} | R$ {v:,.2f} |" if 'mae' in k.lower() else f"| {k} | {v:.2f} |")
                else:
                    lines.append(f"| {k} | {v} |")
            lines.append("")
        else:
            lines.append("*Baseline não avaliado (dados insuficientes)*")
            lines.append("")
        
        # Métricas do Modelo ML
        lines.append("## 3. Modelo ML (GradientBoosting)")
        lines.append("")
        if ml_metrics:
            lines.append("| Métrica | Valor |")
            lines.append("|---------|-------|")
            if 'mae' in ml_metrics:
                lines.append(f"| MAE (R$) | R$ {ml_metrics['mae']:,.2f} |")
            if 'mape' in ml_metrics:
                lines.append(f"| MAPE (%) | {ml_metrics['mape']:.1f}% |")
            if 'within_5_percent' in ml_metrics:
                lines.append(f"| % dentro de ±5% | {ml_metrics['within_5_percent']:.1f}% |")
            if 'within_10_percent' in ml_metrics:
                lines.append(f"| % dentro de ±10% | {ml_metrics['within_10_percent']:.1f}% |")
            if 'n_samples' in ml_metrics:
                lines.append(f"| Amostras de treino | {ml_metrics['n_samples']} |")
            lines.append("")
        else:
            lines.append("*Modelo ML não treinado (dados ou sklearn insuficientes)*")
            lines.append("")
        
        # Feature Importance
        lines.append("## 4. Importância das Features")
        lines.append("")
        if feature_importance:
            sorted_features = sorted(
                feature_importance.items(), 
                key=lambda x: x[1], 
                reverse=True
            )[:10]
            lines.append("| Feature | Importância |")
            lines.append("|---------|-------------|")
            for feat, imp in sorted_features:
                lines.append(f"| {feat} | {imp:.4f} |")
            lines.append("")
        else:
            lines.append("*Feature importance não disponível*")
            lines.append("")
        
        # Segmentação de Erros
        lines.append("## 5. Segmentação por Erro")
        lines.append("")
        if error_segments:
            lines.append("| Segmento | Quantidade | % |")
            lines.append("|----------|------------|---|")
            total = sum(len(v) for v in error_segments.values())
            for seg, cases in error_segments.items():
                pct = len(cases) / total * 100 if total > 0 else 0
                lines.append(f"| {seg} | {len(cases)} | {pct:.1f}% |")
            lines.append("")
        
        # 10 Maiores Erros
        lines.append("## 6. Top 10 Maiores Erros")
        lines.append("")
        if worst_cases:
            lines.append("| Case ID | Real | Predito | Erro (R$) | Erro (%) |")
            lines.append("|---------|------|---------|-----------|----------|")
            for case in worst_cases[:10]:
                lines.append(
                    f"| {case['case_id'][:30]} | "
                    f"R$ {case['actual']:,.2f} | "
                    f"R$ {case['predicted']:,.2f} | "
                    f"R$ {case['error']:,.2f} | "
                    f"{case['error_pct']:.1f}% |"
                )
            lines.append("")
        else:
            lines.append("*Nenhum erro registrado*")
            lines.append("")
        
        # Recomendações
        lines.append("## 7. Recomendações")
        lines.append("")
        lines.append("### Regras/Heurísticas")
        lines.append("- Casos com FPAS 639 têm comportamento específico (contribuição dupla)")
        lines.append("- Contribuinte Individual 11% vs 20% afeta cálculo significativamente")
        lines.append("- Competências acima do teto são principais drivers de restituição")
        lines.append("")
        lines.append("### Próximos Passos")
        lines.append("1. Revisar casos com erro > 20% manualmente")
        lines.append("2. Adicionar mais features se houver novos padrões")
        lines.append("3. Considerar ensemble com baseline + ML")
        lines.append("4. Expandir dataset com mais casos")
        lines.append("")
        
        # Salva report
        report_path.write_text('\n'.join(lines), encoding='utf-8')
        return report_path
    
    def generate_error_cases_csv(
        self,
        worst_cases: List[Dict[str, Any]],
        low_confidence: List[Dict[str, Any]],
    ) -> Path:
        """Gera error_cases.csv."""
        csv_path = self.output_dir / 'error_cases.csv'
        
        # Combina listas
        all_cases = []
        for case in worst_cases:
            case['type'] = 'worst_error'
            all_cases.append(case)
        for case in low_confidence:
            case['type'] = 'low_confidence'
            if case['case_id'] not in [c['case_id'] for c in all_cases]:
                all_cases.append(case)
        
        if not all_cases:
            return csv_path
        
        fieldnames = ['case_id', 'type', 'actual', 'predicted', 'error', 'error_pct']
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(all_cases)
        
        return csv_path
