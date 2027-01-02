"""Fail-closed attribution of EG bank rows to configured bank names.

The map, eg_bank_accounts.json ({last four digits: bank name}), holds account
numbers, so Git ignores it. Without it every row is shown as Unassigned.
"""
from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Mapping


# The two ways a statement file names its account: "...-1234.pdf", and the archive's
# "<bank>_1234_january_05__february_04.pdf" (rol_finances' statement_archive.py).
_ACCOUNT_IN_NAME = (
    re.compile(r"(\d{4})\.pdf$", re.IGNORECASE),
    re.compile(r"_(\d{4})_[a-z]+_\d{1,2}__.*\.pdf$", re.IGNORECASE),
)


class IBankAttribution(ABC):
    @abstractmethod
    def bank_for(self, source_file: str) -> str:
        """Return the configured bank for a source filename, or empty string."""


class MappedBankAttribution(IBankAttribution):
    def __init__(self, accounts: Mapping[str, str]):
        self._accounts = {str(key): str(value) for key, value in accounts.items()
                          if str(key) and str(value)}

    def bank_for(self, source_file: str) -> str:
        name = Path(str(source_file or "")).name
        for pattern in _ACCOUNT_IN_NAME:
            match = pattern.search(name)
            if match and match.group(1) in self._accounts:
                return self._accounts[match.group(1)]
        return ""


def load_bank_attribution(path: str | Path) -> IBankAttribution:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or not all(isinstance(k, str) and isinstance(v, str)
                                               for k, v in raw.items()):
            raise ValueError("bank account map must be an object of strings")
        return MappedBankAttribution(raw)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError):
        return MappedBankAttribution({})
