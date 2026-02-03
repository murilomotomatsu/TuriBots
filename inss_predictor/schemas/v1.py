# INSS Predictor - Schema v1
# Modelos Pydantic para normalização dos dados

from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime
import re

SCHEMA_VERSION = "v1"


class TipoFiliado(str, Enum):
    EMPREGADO = "empregado"
    CONTRIBUINTE_INDIVIDUAL = "contribuinte_individual"
    AGENTE_PUBLICO = "agente_publico"
    RPPS = "rpps"  # Regime Próprio de Previdência Social
    DESCONHECIDO = "desconhecido"


class FontePagadora(BaseModel):
    """Fonte pagadora (empresa/contratante)."""
    nome: Optional[str] = None
    cnpj_cpf: str
    fpas: Optional[int] = None
    categoria: Optional[int] = None
    tipo_filiado: TipoFiliado = TipoFiliado.DESCONHECIDO
    nit: Optional[str] = None
    
    @field_validator('cnpj_cpf', mode='before')
    @classmethod
    def normalize_cnpj(cls, v):
        if v:
            return re.sub(r'[^\d]', '', str(v))
        return v


class Contribuicao(BaseModel):
    """Contribuição por competência."""
    competencia: str  # "YYYY-MM"
    competencia_raw: Optional[str] = None  # Original: "MM/YYYY"
    fonte_pagadora_cnpj: Optional[str] = None
    remuneracao: float
    valor_retido: Optional[float] = None
    fpas: Optional[int] = None
    categoria: Optional[int] = None
    nit: Optional[str] = None
    teto_vigente: Optional[float] = None
    acima_teto: bool = False
    indicadores: List[str] = Field(default_factory=list)
    
    @field_validator('competencia', mode='before')
    @classmethod
    def normalize_competencia(cls, v):
        """Normaliza competência para formato YYYY-MM."""
        if not v:
            return v
        v = str(v).strip()
        # MM/YYYY -> YYYY-MM
        if "/" in v:
            parts = v.split("/")
            if len(parts) == 2:
                if len(parts[0]) == 2:  # MM/YYYY
                    return f"{parts[1]}-{parts[0]}"
                else:  # YYYY/MM
                    return f"{parts[0]}-{parts[1]}"
        return v


class ContribuicaoReceita(BaseModel):
    """Contribuição conforme tabela da Receita (mais detalhada)."""
    competencia: str
    # Por NIT/Categoria
    nit_categorias: List[Dict[str, Any]] = Field(default_factory=list)
    # Totais
    total_remuneracao_empregado: float = 0.0
    total_remuneracao_ci_11: float = 0.0  # CI 11%
    total_remuneracao_ci_20: float = 0.0  # CI 20%
    total_contribuicoes: float = 0.0
    # Limites
    salario_contribuicao_maximo: float = 0.0
    contribuicao_maxima: float = 0.0
    # Diferença
    diferenca_restituir: float = 0.0


class Pessoa(BaseModel):
    """Dados do segurado."""
    nome: str
    cpf: str
    nit: Optional[str] = None
    data_nascimento: Optional[str] = None
    nome_mae: Optional[str] = None
    nits_adicionais: List[str] = Field(default_factory=list)
    
    @field_validator('cpf', mode='before')
    @classmethod
    def normalize_cpf(cls, v):
        if v:
            return re.sub(r'[^\d]', '', str(v))
        return v


class NormalizedCase(BaseModel):
    """Caso normalizado - schema v1."""
    schema_version: str = SCHEMA_VERSION
    case_id: str
    
    # Dados da pessoa
    pessoa: Pessoa
    
    # Período de análise
    periodo_analise: Dict[str, str] = Field(default_factory=dict)  # inicio, fim
    
    # Fontes pagadoras identificadas
    fontes_pagadoras: List[FontePagadora] = Field(default_factory=list)
    
    # Contribuições do CNIS
    contribuicoes_cnis: List[Contribuicao] = Field(default_factory=list)
    
    # Contribuições da tabela Receita
    contribuicoes_receita: List[ContribuicaoReceita] = Field(default_factory=list)
    
    # Valores alvo
    total_restituir_receita: Optional[float] = None
    total_restituir_estimado_baseline: Optional[float] = None
    
    # Reason codes (auditoria)
    reason_codes: List[str] = Field(default_factory=list)
    
    # Qualidade do parse
    parse_quality: float = 1.0  # 0.0 a 1.0
    warnings: List[str] = Field(default_factory=list)
    
    # Referências aos arquivos originais
    raw_refs: Dict[str, str] = Field(default_factory=dict)
    
    # Metadados
    extracted_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    
    # Features agregadas (calculadas pelo dataset builder)
    features: Dict[str, Any] = Field(default_factory=dict)

    def to_json(self) -> str:
        return self.model_dump_json(indent=2)


class ManifestEntry(BaseModel):
    """Entrada no manifest por caso."""
    case_id: str
    status: str  # "ok", "retry_pro", "failed"
    normalized_path: Optional[str] = None
    error_message: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    processed_at: str = Field(default_factory=lambda: datetime.now().isoformat())


class Manifest(BaseModel):
    """Manifest geral da pipeline."""
    schema_version: str = SCHEMA_VERSION
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    total_cases: int = 0
    success_count: int = 0
    retry_pro_count: int = 0
    failed_count: int = 0
    entries: Dict[str, ManifestEntry] = Field(default_factory=dict)
    
    @property
    def success_rate(self) -> float:
        if self.total_cases == 0:
            return 0.0
        return self.success_count / self.total_cases
