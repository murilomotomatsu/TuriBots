# INSS Predictor - Configuração e constantes
from pathlib import Path

# Paths
PROJECT_ROOT = Path(__file__).parent
INPUT_DIR = PROJECT_ROOT.parent / "input"
OUTPUT_DIR = PROJECT_ROOT.parent / "data"
REPORTS_DIR = PROJECT_ROOT.parent / "reports"

# Schema version
SCHEMA_VERSION = "v1"

# Tetos do INSS por ano (histórico)
# Fonte: tabelas oficiais do INSS
TETO_INSS = {
    2019: 5839.45,
    2020: 6101.06,
    2021: 6433.57,
    2022: 7087.22,
    2023: 7507.49,
    2024: 7786.02,
}

# Teto mensal para meses específicos (quando mudou no meio do ano)
# Ex: 2020-03 teve aumento
TETO_INSS_MENSAL = {
    # 2019
    "2019-01": 5839.45, "2019-02": 5839.45, "2019-03": 5839.45,
    "2019-04": 5839.45, "2019-05": 5839.45, "2019-06": 5839.45,
    "2019-07": 5839.45, "2019-08": 5839.45, "2019-09": 5839.45,
    "2019-10": 5839.45, "2019-11": 5839.45, "2019-12": 5839.45,
    # 2020
    "2020-01": 6101.06, "2020-02": 6101.06, "2020-03": 6101.06,
    "2020-04": 6101.06, "2020-05": 6101.06, "2020-06": 6101.06,
    "2020-07": 6101.06, "2020-08": 6101.06, "2020-09": 6101.06,
    "2020-10": 6101.06, "2020-11": 6101.06, "2020-12": 6101.06,
    # 2021
    "2021-01": 6433.57, "2021-02": 6433.57, "2021-03": 6433.57,
    "2021-04": 6433.57, "2021-05": 6433.57, "2021-06": 6433.57,
    "2021-07": 6433.57, "2021-08": 6433.57, "2021-09": 6433.57,
    "2021-10": 6433.57, "2021-11": 6433.57, "2021-12": 6433.57,
    # 2022
    "2022-01": 7087.22, "2022-02": 7087.22, "2022-03": 7087.22,
    "2022-04": 7087.22, "2022-05": 7087.22, "2022-06": 7087.22,
    "2022-07": 7087.22, "2022-08": 7087.22, "2022-09": 7087.22,
    "2022-10": 7087.22, "2022-11": 7087.22, "2022-12": 7087.22,
    # 2023
    "2023-01": 7507.49, "2023-02": 7507.49, "2023-03": 7507.49,
    "2023-04": 7507.49, "2023-05": 7507.49, "2023-06": 7507.49,
    "2023-07": 7507.49, "2023-08": 7507.49, "2023-09": 7507.49,
    "2023-10": 7507.49, "2023-11": 7507.49, "2023-12": 7507.49,
}

# Categorias de trabalhador
CATEGORIA_EMPREGADO = [1, 101, 102, 103, 104, 105, 106, 107]
CATEGORIA_CI = [711, 712, 721, 722, 723, 731, 734, 738, 741, 751, 761, 771, 781]
CATEGORIA_CI_11_PERCENT = [711, 712, 721, 722, 731, 734, 738]  # 11% quando presta para empresa
CATEGORIA_CI_20_PERCENT = [723, 741, 751, 761, 771, 781]  # 20% quando presta para PF

# FPAS especiais
FPAS_639 = 639  # Entidades beneficentes - contribuição dupla pode ocorrer

def get_teto_for_competencia(competencia: str) -> float:
    """Retorna o teto do INSS para uma competência (formato MM/YYYY ou YYYY-MM)."""
    # Normaliza formato
    if "/" in competencia:
        parts = competencia.split("/")
        if len(parts[0]) == 2:  # MM/YYYY
            mes, ano = parts
            competencia_norm = f"{ano}-{mes}"
        else:  # YYYY/MM
            ano, mes = parts
            competencia_norm = f"{ano}-{mes}"
    else:
        competencia_norm = competencia
    
    # Busca teto mensal específico
    if competencia_norm in TETO_INSS_MENSAL:
        return TETO_INSS_MENSAL[competencia_norm]
    
    # Fallback para teto anual
    try:
        ano = int(competencia_norm[:4])
        return TETO_INSS.get(ano, TETO_INSS[2024])  # Default para atual
    except:
        return TETO_INSS[2024]
