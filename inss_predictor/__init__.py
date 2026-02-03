# INSS Predictor - Main package
from .schemas import NormalizedCase, SCHEMA_VERSION
from .extractors import CNISExtractor, ReceitaExtractor, ExplicacoesExtractor
from .pipeline import ETLPipeline, CaseValidator, ManifestManager
from .datasets import DatasetBuilder
from .modeling import BaselinePredictor, ModelTrainer, ModelEvaluator
from .reporting import ReportGenerator

__version__ = "1.0.0"

__all__ = [
    "NormalizedCase",
    "SCHEMA_VERSION",
    "CNISExtractor",
    "ReceitaExtractor",
    "ExplicacoesExtractor",
    "ETLPipeline",
    "CaseValidator",
    "ManifestManager",
    "DatasetBuilder",
    "BaselinePredictor",
    "ModelTrainer",
    "ModelEvaluator",
    "ReportGenerator",
]
