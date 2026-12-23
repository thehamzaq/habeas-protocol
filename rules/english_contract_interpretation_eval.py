"""
Pure-Python reference evaluator for english_contract_interpretation.

`wood_v_capita` mirrors the Catala scope WoodVCapita. Inputs:
{clauses_unambiguously_aligned, common_sense_supports_one_reading,
 factual_matrix_signal: 'Supports'|'Silent'|'Contradicts'}. The output
matches the InterpretationDisposition struct.

The doctrine encoded: read the contract as a whole,
weigh each candidate construction against the other clauses, the
factual matrix, and commercial common sense, and choose the
construction that fits best (Wood v Capita Insurance Services Ltd
[2017] UKSC 24, applying Rainy Sky [2011] UKSC 50, with Arnold v
Britton [2015] UKSC 36 supplying the textual-emphasis limb). Stage 2
of the encoding uses Lord Hodge's balancing rule: BCS carries when
(common_sense supports OR matrix supports) AND matrix does not
contradict.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _inputs import as_bool, as_choice  # noqa: E402

MATRIX_SIGNALS = frozenset({"Supports", "Silent", "Contradicts"})


def wood_v_capita(evidence: dict) -> dict:
    """Mirrors Catala scope WoodVCapita.

    evidence: {
      clauses_unambiguously_aligned: bool,
      common_sense_supports_one_reading: bool,
      factual_matrix_signal: 'Supports' | 'Silent' | 'Contradicts',
    }
    """
    plain = as_bool(evidence, "clauses_unambiguously_aligned")
    cs = as_bool(evidence, "common_sense_supports_one_reading")
    mtx = as_choice(evidence, "factual_matrix_signal", MATRIX_SIGNALS)
    mtx_supports = (mtx == "Supports")
    mtx_contradicts = (mtx == "Contradicts")
    bcs = (
        (not plain)
        and (cs or mtx_supports)
        and (not mtx_contradicts)
    )
    if plain:
        limb = "PlainMeaningCarries"
    elif bcs:
        limb = "BusinessCommonSenseCarries"
    else:
        limb = "GenuinelyAmbiguous"
    return {
        "limb": limb,
        "unambiguous_carries": plain,
        "business_sense_carries": bcs,
    }


__all__ = ["wood_v_capita"]
