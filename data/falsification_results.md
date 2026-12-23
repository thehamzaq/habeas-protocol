# Falsification analysis — v0.2 rubric

> Scores for the 30 non-court instruments are author-assigned class defaults
> (`grader_type: author_class_default`), not measured per instrument.
> The courts baseline is the unweighted mean of the three tribunal means;
> the pooled mean over all 186 judgments is 1.51.

## Per-ruling primitive means

| Group / class                       |    n |  PR1 |  PR2 |  PR3 |  PR4 |  PR5 |  PR6 | Mean |
|--------------------------------------|-----:|-----:|-----:|-----:|-----:|-----:|-----:|-----:|
| DIFC Courts                         |   32 | 1.00 | 1.44 | 1.41 | 1.34 | 1.72 | 1.06 | 1.33 |
| ADGM Courts                         |   74 | 1.42 | 1.27 | 1.88 | 1.85 | 1.59 | 1.01 | 1.50 |
| Singapore International Commercial Court |   80 | 1.54 | 1.26 | 1.93 | 1.96 | 1.69 | 1.10 | 1.58 |
| (separator)                         |    0 |    — |    — |    — |    — |    — |    — |    — |
| A. Sealed arbitral awards           |    6 | 0.00 | 0.00 | 1.00 | 1.00 | 0.00 | 2.00 | 0.67 |
| B. On-chain / DAO tribunals         |    6 | 0.33 | 1.00 | 0.00 | 1.00 | 1.00 | 0.00 | 0.56 |
| C. Regulator enforcement            |    6 | 1.83 | 1.83 | 2.00 | 1.83 | 2.00 | 2.00 | 1.92 |
| D. Platform adjudicators            |    6 | 1.17 | 0.50 | 1.17 | 0.67 | 1.17 | 0.17 | 0.81 |
| E. Specialised panels (positive ctl) |    6 | 1.83 | 1.83 | 2.00 | 2.00 | 1.83 | 1.17 | 1.78 |

## System properties (per-class mean)

| Class                                | SP1  | SP2  |
|--------------------------------------|------|------|
| A. Sealed arbitral awards            | 2.00 | 1.00 |
| B. On-chain / DAO tribunals          | 0.33 | 0.00 |
| C. Regulator enforcement             | 1.00 | 1.17 |
| D. Platform adjudicators             | 0.33 | 0.17 |
| E. Specialised panels (positive ctl) | 2.00 | 1.17 |

## Diagnostic checks

- Operating courts (DIFC+ADGM+SICC) per-ruling mean: 1.47
  - vs A. Sealed arbitral awards            gap = +0.80  → RUBRIC SEPARATES
  - vs B. On-chain / DAO tribunals          gap = +0.92  → RUBRIC SEPARATES
  - vs C. Regulator enforcement             gap = -0.45  → rubric does not separate
  - vs D. Platform adjudicators             gap = +0.67  → RUBRIC SEPARATES
  - vs E. Specialised panels (positive ctl) gap = -0.31  → rubric does not separate

Expected pattern:
  A: gap ≥ 0.6   (sealed → low PR1/PR2/PR5)
  B: gap ≥ 1.0   (on-chain → low across the board)
  C: gap ≤ 0.2   (regulator → high per-ruling; SP1 fails)
  D: gap mixed   (Meta OB high; consumer programmes low)
  E: gap ≤ 0.2   (positive control — rubric should NOT mark down)
