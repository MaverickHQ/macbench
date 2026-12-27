"""Shared v1 identifiers, errors and deterministic encoding."""
import hashlib
import json
import re
from datetime import datetime, timezone


class Problem(Exception):
    def __init__(self, code, message=None):
        self.code, self.message = code, message
        super().__init__(message)


def check(condition, code=2, message=None):
    if not condition:
        raise Problem(code, message)


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9_.-]{1,80}', value)


def now():
    return datetime.now(timezone.utc).isoformat()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def digest(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()
