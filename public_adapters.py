"""Public-sector integration contracts. No live credentials or fabricated integration."""
from dataclasses import dataclass
from typing import Protocol
@dataclass(frozen=True)
class SourceRecord:
    source:str
    source_id:str
    revision:str
    fields:dict
class DirectoryAdapter(Protocol):
    def school(self,identifier:str)->SourceRecord: ...
    def organization(self,identifier:str)->list[SourceRecord]: ...
class IntegrationUnavailable(RuntimeError):pass
class DisconnectedDirectory:
    def school(self,identifier):raise IntegrationUnavailable('Wymagany formalny dostęp do źródła')
    def organization(self,identifier):raise IntegrationUnavailable('Wymagany formalny dostęp do źródła')
def reconcile(local:dict,external:SourceRecord,allowed_fields:set[str]):
    """Return a review proposal, never silently overwrite existing records."""
    return [{'field':k,'local':local.get(k),'source':v,'source_id':external.source_id,'revision':external.revision} for k,v in external.fields.items() if k in allowed_fields and local.get(k)!=v]
