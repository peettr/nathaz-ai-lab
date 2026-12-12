#!/usr/bin/env python3
"""Emit a fresh-root stage payload; only the C++ log precision API changes."""
from pathlib import Path
import hashlib

here = Path(__file__).resolve().parent
original = (here / 'stage_lb0_operator_audit_62a12c42.py').read_text()
card = (here / 'EXPERIMENT_CARD_lb0_active_audit_62a12c42.md').read_text()
changes = {'lb0_active_audit_20261201_01': 'lb0_active_audit_20261201_02',
           'Info.precision(17);': 'Info().precision(17);'}
for old, new in changes.items():
    if original.count(old) != 1:
        raise ValueError(f'expected unique staging anchor: {old}')
    original = original.replace(old, new)
card = card.replace('lb0_active_audit_20261201_01', 'lb0_active_audit_20261201_02')
card = card.replace('CO-d8ccbcb0', '待新资源回执')
card += '\n续验唯一代码改动：调用 OF10 messageStream 返回的 OSstream 设置精度；审计量与原判据不变。\n'
payload = 'CARD_TEXT = '+repr(card)+'\n'+original
compile(payload, '<retry staging>', 'exec')
print(payload, end='')
