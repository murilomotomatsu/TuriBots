#!/usr/bin/env python3
"""
INSS Predictor - Pipeline Principal
====================================

Uso:
    python run_pipeline.py --input-dir <PASTA_CASOS>
    python run_pipeline.py --input-dir input/
    python run_pipeline.py --dry-run

Este script executa toda a pipeline:
1. Lê casos das subpastas
2. Normaliza para schema v1
3. Gera datasets (cases.csv, competences.csv)
4. Treina baseline + modelo ML
5. Gera relatório final

"""
import argparse
import sys
from pathlib import Path
from datetime import datetime

# Adiciona o diretório pai ao path para imports
script_dir = Path(__file__).parent.resolve()
sys.path.insert(0, str(script_dir))
sys.path.insert(0, str(script_dir.parent))

from inss_predictor.schemas import NormalizedCase, SCHEMA_VERSION
from inss_predictor.pipeline import ETLPipeline, CaseValidator, ManifestManager
from inss_predictor.datasets import DatasetBuilder
from inss_predictor.modeling import BaselinePredictor, ModelTrainer, ModelEvaluator
from inss_predictor.reporting import ReportGenerator
from inss_predictor.config import INPUT_DIR, OUTPUT_DIR, REPORTS_DIR


def discover_cases(input_dir: Path) -> list:
    """Descobre subpastas de casos."""
    cases = []
    for subdir in input_dir.iterdir():
        if subdir.is_dir():
            # Verifica se tem pelo menos um arquivo de dados
            has_cnis = list(subdir.glob('*_cnis.json'))
            has_receita = list(subdir.glob('*_receita.json'))
            has_completo = list(subdir.glob('*_completo.json'))
            
            if has_cnis or has_receita or has_completo:
                cases.append(subdir)
    
    return cases


def run_pipeline(input_dir: Path, dry_run: bool = False):
    """Executa a pipeline completa."""
    print("=" * 60)
    print("INSS Predictor Pipeline")
    print(f"Schema Version: {SCHEMA_VERSION}")
    print(f"Input: {input_dir}")
    print(f"Dry Run: {dry_run}")
    print("=" * 60)
    print()
    
    # 1. Descoberta de casos
    print("[1/6] Descobrindo casos...")
    case_dirs = discover_cases(input_dir)
    print(f"     Encontrados: {len(case_dirs)} casos")
    
    if not case_dirs:
        print("ERRO: Nenhum caso encontrado!")
        return
    
    if dry_run:
        print("\n[DRY RUN] Listando casos:")
        for cd in case_dirs:
            print(f"  - {cd.name}")
        return
    
    # 2. ETL - Extração e Normalização
    print("\n[2/6] Extraindo e normalizando...")
    manifest = ManifestManager()
    normalized_cases = []
    
    for i, case_dir in enumerate(case_dirs, 1):
        print(f"     [{i}/{len(case_dirs)}] {case_dir.name}...", end=" ")
        try:
            # ETL
            etl = ETLPipeline(case_dir)
            normalized = etl.process()
            
            # Validação
            validator = CaseValidator(normalized)
            is_valid, errors, warnings = validator.validate()
            status = validator.get_status()
            
            # Salva normalizado
            output_path = etl.save(normalized)
            
            # Atualiza manifest
            manifest.update_case(
                case_id=normalized.case_id,
                status=status,
                normalized_path=str(output_path),
                warnings=warnings,
            )
            
            normalized_cases.append(normalized)
            print(f"✓ ({status})")
            
        except Exception as e:
            print(f"✗ ({e})")
            manifest.update_case(
                case_id=case_dir.name,
                status='failed',
                error_message=str(e),
            )
    
    manifest.save()
    manifest_summary = manifest.get_summary()
    print(f"\n     Taxa de sucesso: {manifest_summary['success_rate']:.1%}")
    
    # 3. Geração de Datasets
    print("\n[3/6] Gerando datasets...")
    builder = DatasetBuilder()
    builder.cases = normalized_cases
    datasets = builder.build_all()
    print(f"     cases.csv: {datasets['cases']}")
    print(f"     competences.csv: {datasets['competences']}")
    
    # 4. Baseline
    print("\n[4/6] Avaliando baseline...")
    baseline = BaselinePredictor()
    
    # Aplica baseline em cada caso
    for case in normalized_cases:
        case.total_restituir_estimado_baseline = baseline.predict(case)
    
    baseline_metrics = baseline.evaluate(normalized_cases)
    print(f"     MAE Baseline: R$ {baseline_metrics.get('mae', 0):,.2f}")
    
    # 5. Treino ML
    print("\n[5/6] Treinando modelo ML...")
    trainer = ModelTrainer()
    X, y, case_ids = trainer.load_data()
    
    ml_metrics = {}
    feature_importance = {}
    worst_cases = []
    low_confidence = []
    error_segments = {}
    
    if len(X) >= 2:
        ml_metrics = trainer.train(X, y)
        feature_importance = trainer.feature_importance
        
        print(f"     MAE ML: R$ {ml_metrics.get('mae', 0):,.2f}")
        print(f"     MAPE: {ml_metrics.get('mape', 0):.1f}%")
        print(f"     % dentro ±10%: {ml_metrics.get('within_10_percent', 0):.1f}%")
        
        # Low confidence
        low_confidence = trainer.get_low_confidence_cases(X, y, case_ids)
        print(f"     Low confidence: {len(low_confidence)} casos")
        
        # Evaluator
        if trainer.model:
            import numpy as np
            y_pred = trainer.model.predict(np.array(X))
            evaluator = ModelEvaluator()
            worst_cases = evaluator.get_worst_cases(case_ids, y, list(y_pred))
            error_segments = evaluator.segment_by_error(case_ids, y, list(y_pred))
    else:
        print("     Dados insuficientes para treino ML")
    
    # 6. Relatório
    print("\n[6/6] Gerando relatório...")
    reporter = ReportGenerator()
    report_path = reporter.generate_report(
        manifest_summary=manifest_summary,
        baseline_metrics=baseline_metrics,
        ml_metrics=ml_metrics,
        feature_importance=feature_importance,
        worst_cases=worst_cases,
        error_segments=error_segments,
    )
    print(f"     report.md: {report_path}")
    
    error_csv = reporter.generate_error_cases_csv(worst_cases, low_confidence)
    print(f"     error_cases.csv: {error_csv}")
    
    # Resumo final
    print("\n" + "=" * 60)
    print("PIPELINE CONCLUÍDA!")
    print("=" * 60)
    print(f"Casos processados: {manifest_summary['total_cases']}")
    print(f"Taxa de sucesso: {manifest_summary['success_rate']:.1%}")
    print(f"\nOutputs:")
    print(f"  - Normalizados: {OUTPUT_DIR / 'normalized' / SCHEMA_VERSION}")
    print(f"  - Datasets: {OUTPUT_DIR / 'datasets' / SCHEMA_VERSION}")
    print(f"  - Relatórios: {REPORTS_DIR / SCHEMA_VERSION}")
    print(f"  - Manifest: manifest.json")


def main():
    parser = argparse.ArgumentParser(
        description="INSS Predictor Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument(
        '--input-dir', '-i',
        type=Path,
        default=INPUT_DIR,
        help=f'Diretório com as pastas de casos (default: {INPUT_DIR})'
    )
    parser.add_argument(
        '--dry-run', '-n',
        action='store_true',
        help='Apenas lista os casos sem processar'
    )
    
    args = parser.parse_args()
    
    if not args.input_dir.exists():
        print(f"ERRO: Diretório não encontrado: {args.input_dir}")
        sys.exit(1)
    
    run_pipeline(args.input_dir, args.dry_run)


if __name__ == '__main__':
    main()
