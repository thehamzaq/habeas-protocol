"""
Pure-Python reference evaluator for difc_practice_direction_4_2017.

`outstanding_arbitration_costs` mirrors the Catala scope
OutstandingArbitrationCosts: inputs match the ArbitrationCostsClaim
struct field for field, the output matches ArbitrationCostsAward.
spike/trace-02/evaluate.py has its own version that starts from
calendar dates.

Encodes the deferred-conditional shape of DIFC Practice Direction
4/2017 (Interest on Judgments) + RDC 38.40 (14-day deadline) + 80%
practice convention:

    principal = reasonable_costs * discount_rate
    in_breach iff days_paid_after_order > deadline_days
    days_accrued = (in_breach ? days_paid_after_order : 0)
        # PD 4/2017: interest runs from the date the judgment is entered
    interest = principal * simple_interest_rate * days_accrued / 365

Pinned source: see difc_practice_direction_4_2017_source.yaml.
Reliance: research artifact; not legal advice; not court-endorsed.
"""

from decimal import Decimal, ROUND_HALF_UP

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _inputs import as_decimal  # noqa: E402


def _D(x) -> Decimal:
    return Decimal(str(x))


def outstanding_arbitration_costs(claim: dict) -> dict:
    """Mirrors Catala scope OutstandingArbitrationCosts.

    claim: {
      reasonable_costs_aed: decimal,
      discount_rate: decimal,            # typically 0.80
      deadline_days: decimal,            # typically 14.0
      days_paid_after_order: decimal,
      simple_interest_rate: decimal,     # 0.09 post-2017-11-20; EIBOR_3mo+0.01 pre
    }

    Returns the ArbitrationCostsAward struct — full-precision (no
    rounding); the Catala interpreter likewise emits unrounded
    rationals. A separate `quantize_award` helper is provided for
    callers that want 2-decimal-place output.
    """
    reasonable = as_decimal(claim, "reasonable_costs_aed")
    discount = as_decimal(claim, "discount_rate", maximum=Decimal(1))
    deadline = as_decimal(claim, "deadline_days")
    days_paid = as_decimal(claim, "days_paid_after_order")
    rate = as_decimal(claim, "simple_interest_rate", maximum=Decimal(1))

    principal = reasonable * discount
    in_breach = days_paid > deadline
    # Interest runs from the order date once the window is missed (PD 4/2017).
    accrued = days_paid if in_breach else _D(0)
    interest = principal * rate * accrued / _D("365.00")

    return {
        "principal_aed": principal,
        "deadline_days": deadline,
        "in_breach": in_breach,
        "days_accrued": accrued,
        "interest_aed": interest,
        "total_owed_aed": principal + interest,
    }


def quantize_award(award: dict) -> dict:
    """Return a copy of an ArbitrationCostsAward with currency fields
    quantized to 2 decimal places (HALF_UP). Use when handing the
    award to a downstream system that expects pennies."""
    q = Decimal("0.01")
    return {
        **award,
        "principal_aed": _D(award["principal_aed"]).quantize(q, rounding=ROUND_HALF_UP),
        "interest_aed": _D(award["interest_aed"]).quantize(q, rounding=ROUND_HALF_UP),
        "total_owed_aed": _D(award["total_owed_aed"]).quantize(q, rounding=ROUND_HALF_UP),
    }


__all__ = ["outstanding_arbitration_costs", "quantize_award"]
