# Validator - Validação de casos normalizados
from typing import List, Tuple
from ..schemas.v1 import NormalizedCase


class CaseValidator:
    """Valida casos normalizados."""
    
    def __init__(self, case: NormalizedCase):
        self.case = case
        self.errors: List[str] = []
        self.warnings: List[str] = []
    
    def validate(self) -> Tuple[bool, List[str], List[str]]:
        """Valida o caso. Retorna (is_valid, errors, warnings)."""
        self.errors = []
        self.warnings = []
        
        # Validações obrigatórias
        self._validate_case_id()
        self._validate_pessoa()
        self._validate_total_restituir()
        
        # Validações de qualidade
        self._validate_contribuicoes()
        self._validate_periodo()
        
        is_valid = len(self.errors) == 0
        return is_valid, self.errors, self.warnings
    
    def _validate_case_id(self):
        """Valida case_id."""
        if not self.case.case_id:
            self.errors.append("case_id é obrigatório")
    
    def _validate_pessoa(self):
        """Valida dados da pessoa."""
        if not self.case.pessoa:
            self.errors.append("pessoa é obrigatório")
            return
        
        if not self.case.pessoa.cpf:
            self.warnings.append("CPF não encontrado")
        
        if not self.case.pessoa.nome:
            self.warnings.append("Nome não encontrado")
    
    def _validate_total_restituir(self):
        """Valida total a restituir."""
        if self.case.total_restituir_receita is None:
            self.warnings.append("total_restituir_receita não encontrado")
        elif self.case.total_restituir_receita < 0:
            self.errors.append("total_restituir_receita negativo")
    
    def _validate_contribuicoes(self):
        """Valida contribuições."""
        if not self.case.contribuicoes_cnis and not self.case.contribuicoes_receita:
            self.warnings.append("Nenhuma contribuição encontrada")
        
        # Verifica valores suspeitos
        for c in self.case.contribuicoes_cnis:
            if c.remuneracao < 0:
                self.warnings.append(f"Remuneração negativa em {c.competencia}")
            if c.remuneracao > 100000:
                self.warnings.append(f"Remuneração muito alta em {c.competencia}: {c.remuneracao}")
    
    def _validate_periodo(self):
        """Valida período de análise."""
        if not self.case.periodo_analise:
            self.warnings.append("Período de análise não definido")
    
    def get_status(self) -> str:
        """Retorna status do caso."""
        if self.errors:
            return "failed"
        elif len(self.warnings) > 3:
            return "retry_pro"
        else:
            return "ok"
