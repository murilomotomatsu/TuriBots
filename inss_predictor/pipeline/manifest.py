# Manifest Manager - Gerencia status por caso
import json
from pathlib import Path
from datetime import datetime
from typing import Optional

from ..schemas.v1 import Manifest, ManifestEntry
from ..config import PROJECT_ROOT


class ManifestManager:
    """Gerencia o manifest.json."""
    
    def __init__(self, manifest_path: Optional[Path] = None):
        self.manifest_path = manifest_path or PROJECT_ROOT.parent / 'manifest.json'
        self.manifest = self._load_or_create()
    
    def _load_or_create(self) -> Manifest:
        """Carrega manifest existente ou cria novo."""
        if self.manifest_path.exists():
            try:
                with open(self.manifest_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                return Manifest(**data)
            except Exception:
                pass
        return Manifest()
    
    def update_case(
        self,
        case_id: str,
        status: str,
        normalized_path: Optional[str] = None,
        error_message: Optional[str] = None,
        warnings: Optional[list] = None
    ):
        """Atualiza status de um caso."""
        entry = ManifestEntry(
            case_id=case_id,
            status=status,
            normalized_path=normalized_path,
            error_message=error_message,
            warnings=warnings or [],
        )
        
        self.manifest.entries[case_id] = entry
        self._recalculate_counts()
    
    def _recalculate_counts(self):
        """Recalcula contadores."""
        self.manifest.total_cases = len(self.manifest.entries)
        self.manifest.success_count = sum(
            1 for e in self.manifest.entries.values() if e.status == 'ok'
        )
        self.manifest.retry_pro_count = sum(
            1 for e in self.manifest.entries.values() if e.status == 'retry_pro'
        )
        self.manifest.failed_count = sum(
            1 for e in self.manifest.entries.values() if e.status == 'failed'
        )
        self.manifest.updated_at = datetime.now().isoformat()
    
    def save(self):
        """Salva manifest no disco."""
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.manifest_path, 'w', encoding='utf-8') as f:
            f.write(self.manifest.model_dump_json(indent=2))
    
    def get_summary(self) -> dict:
        """Retorna resumo do manifest."""
        return {
            'total_cases': self.manifest.total_cases,
            'success_count': self.manifest.success_count,
            'retry_pro_count': self.manifest.retry_pro_count,
            'failed_count': self.manifest.failed_count,
            'success_rate': self.manifest.success_rate,
        }
