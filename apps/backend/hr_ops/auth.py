import json
import re
import secrets
from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping
from fastapi import Header, HTTPException, Request

DEFAULT_TENANT = "tenant-demo"

class Role(StrEnum):
    HR = "HR"
    LEADER = "LEADER"
    BUDDY = "BUDDY"

@dataclass(frozen=True)
class Principal:
    subject_id: str
    role: Role
    tenant_id: str

def load_principals(env: Mapping[str, str]) -> dict[str, Principal]:
    if "DEMO_PRINCIPALS" not in env:
        token = env.get("DEMO_HR_TOKEN", "")
        return {token: Principal("demo-hr", Role.HR, DEFAULT_TENANT)} if token else {}
    try:
        entries = json.loads(env["DEMO_PRINCIPALS"])
        if not isinstance(entries, list) or not entries:
            raise ValueError
        result = {}
        for entry in entries:
            token, subject, role, tenant = (entry[k] for k in ("token", "subject_id", "role", "tenant_id"))
            if not isinstance(token, str) or not token or token in result:
                raise ValueError
            if not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9-]{1,80}", v) for v in (subject, tenant)):
                raise ValueError
            result[token] = Principal(subject, Role(role), tenant)
        return result
    except (ValueError, TypeError, KeyError, AttributeError):
        raise ValueError("invalid DEMO_PRINCIPALS") from None

def authenticate(authorization: str | None, principals: Mapping[str, Principal]) -> Principal:
    candidate = authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
    matched = None
    for token, principal in principals.items():
        if secrets.compare_digest(candidate.encode(), token.encode()):
            matched = principal
    if matched is None:
        raise HTTPException(403, "authorization required")
    return matched

def require_role(*roles: Role):
    def dependency(request: Request, authorization: str | None = Header(default=None)) -> Principal:
        principal = authenticate(authorization, request.app.state.principals)
        if principal.role not in roles:
            raise HTTPException(403, "role not permitted")
        return principal
    return dependency
