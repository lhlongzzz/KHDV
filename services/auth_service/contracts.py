"""
Data Transfer Objects (DTO) cho Auth Service (Đăng ký, Đăng nhập, JWT).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional


class UserRole(str, Enum):
    CUSTOMER = "customer"
    DRIVER = "driver"


@dataclass
class TokenPayloadDTO:
    sub: str
    role: str
    exp: int


@dataclass
class AuthResultDTO:
    access_token: str
    token_type: str
    user_id: str
    role: str
    name: str
    phone: str
    profile: Dict[str, Any] = field(default_factory=dict)
