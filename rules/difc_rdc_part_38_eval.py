"""
Pure-Python reference evaluator for the `difc_rdc_part_38` Catala module.

Mirrors the StandardBasisAssessment scope in difc_rdc_part_38.catala_en.
This is the *runtime* — Catala source remains the *spec*. The conformance
test (difc_rdc_part_38_conformance.py) checks canonical inputs, and
tests/differential_tests.py sends the same random inputs through both
versions, so the Python evaluator can be used without an opam toolchain.

This was lifted from spike/trace-01/evaluate.py — that trace bundles the
event-log handling and the rule arithmetic; here only the rule arithmetic.

Pinned source: see difc_rdc_part_38_source.yaml.
Reliance disclaimer: research artifact; not legal advice; not court-endorsed.
"""

from decimal import Decimal
from typing import TypedDict, Union


_Number = Union[Decimal, float, int, str]


class CostsClaim(TypedDict):
    hours_worked: _Number
    hourly_rate_aed: _Number
    reasonable_disbursements_aed: _Number


class StandardBasisAward(TypedDict):
    professional_time_aed: Decimal
    disbursements_aed: Decimal
    total_aed: Decimal

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _inputs import as_decimal  # noqa: E402


def _D(x) -> Decimal:
    return Decimal(str(x))


def assess_standard_basis(claim: CostsClaim) -> StandardBasisAward:
    """RDC Part 38 standard-basis assessment.

    Catala scope: StandardBasisAssessment.
        professional_time_aed = hours_worked * hourly_rate_aed
        disbursements_aed     = reasonable_disbursements_aed
        total_aed             = professional_time + disbursements
    """
    hours = as_decimal(claim, "hours_worked")
    rate = as_decimal(claim, "hourly_rate_aed")
    disb = as_decimal(claim, "reasonable_disbursements_aed")
    pt = hours * rate
    return {
        "professional_time_aed": pt,
        "disbursements_aed": disb,
        "total_aed": pt + disb,
    }


__all__ = ["assess_standard_basis", "CostsClaim", "StandardBasisAward"]
