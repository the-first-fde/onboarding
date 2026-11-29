import json
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

POLICY_PATH = Path(__file__).resolve().parents[3] / "policies" / "data-classification.json"


class PolicyError(ValueError):
    pass


@dataclass(frozen=True)
class FieldRule:
    tier: str
    retention: str
    deletion: str


@dataclass(frozen=True)
class DataPolicy:
    fields: Mapping[str, FieldRule]
    forbidden: frozenset[str]
    purposes: Mapping[str, frozenset[str]]


def load_policy(path: Path = POLICY_PATH) -> DataPolicy:
    try:
        raw = json.loads(path.read_text())
        if (not isinstance(raw, dict) or not isinstance(raw["tiers"], list)
                or not isinstance(raw["retention_classes"], dict)
                or not isinstance(raw["deletion_methods"], list)
                or not isinstance(raw["fields"], dict)
                or not isinstance(raw["forbidden"], list)
                or not isinstance(raw["purposes"], dict)
                or any(not isinstance(v, list) for v in raw["purposes"].values())
                or any(not isinstance(v, str) for v in raw["tiers"] + raw["deletion_methods"])):
            raise ValueError
        tiers = set(raw["tiers"])
        retention = set(raw["retention_classes"])
        deletion = set(raw["deletion_methods"])
        fields = {key: FieldRule(**value) for key, value in raw["fields"].items()}
        forbidden = frozenset(raw["forbidden"])
        purposes = {key: frozenset(value) for key, value in raw["purposes"].items()}
        if (not fields or not {"handoff_storage", "api_case_view", "log", "search_index", "model_context"} <= purposes.keys()
                or any(not isinstance(k, str) for k in fields)
                or any(not isinstance(k, str) for k in forbidden)
                or any(not isinstance(k, str) for k in purposes)
                or forbidden.intersection(fields)
                or any(r.tier not in tiers or r.retention not in retention or r.deletion not in deletion for r in fields.values())
                or any(not names <= fields.keys() or names & forbidden for names in purposes.values())
                or any(fields[name].tier == "FORBIDDEN" for names in purposes.values() for name in names)
                or any(fields[name].tier == "RESTRICTED" for purpose in ("log", "search_index", "model_context") for name in purposes[purpose])):
            raise ValueError
        return DataPolicy(MappingProxyType(fields), forbidden, MappingProxyType(purposes))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise PolicyError("invalid data policy") from None


def project(policy: DataPolicy, record: Mapping[str, Any], purpose: str) -> dict[str, Any]:
    if purpose not in policy.purposes or any(key in policy.forbidden or key not in policy.fields for key in record):
        raise PolicyError("record not permitted for purpose")
    return {key: value for key, value in record.items() if key in policy.purposes[purpose]}
