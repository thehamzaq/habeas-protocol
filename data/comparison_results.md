# Comparison-set analysis — v0.2 rubric, peer commercial courts

> Scores for the 90 peer-court entries are author-assigned class defaults
> (`grader_type: author_class_default`), not measured per judgment.

## Per-ruling primitive means

| Court                                          |  n |  PR1 |  PR2 |  PR3 |  PR4 |  PR5 |  PR6 | Mean |
|------------------------------------------------|----|------|------|------|------|------|------|------|
| DIFC Courts (primary)                          | 32 | 1.00 | 1.44 | 1.41 | 1.34 | 1.72 | 1.06 | 1.33 |
| ADGM Courts (primary)                          | 74 | 1.42 | 1.27 | 1.88 | 1.85 | 1.59 | 1.01 | 1.50 |
| SICC (primary)                                 | 80 | 1.54 | 1.26 | 1.93 | 1.96 | 1.69 | 1.10 | 1.58 |
| English Commercial Court (peer)                | 30 | 2.00 | 2.00 | 2.00 | 2.00 | 2.00 | 1.80 | 1.97 |
| Delaware Court of Chancery (peer)              | 30 | 2.00 | 2.00 | 2.00 | 2.00 | 2.00 | 1.80 | 1.97 |
| ICCP-CA Paris [civil-law foil] (peer)          | 30 | 2.00 | 2.00 | 2.00 | 2.00 | 2.00 | 2.00 | 2.00 |

## Diagnostic: PR3 across legal families

PR3 is 'specific clause + version cited'. The diagnostic question is whether the rubric translates without bias to civil-law style.

| Family               | Court                                  | PR3  |
|----------------------|----------------------------------------|------|
| Common-law (DIFC own) | DIFC Courts                            | 1.41 |
| Common-law (English-via-statute) | ADGM Courts                            | 1.88 |
| Common-law (Singapore) | SICC                                   | 1.93 |
| Common-law (English) | English Commercial Court               | 2.00 |
| Common-law (US/Delaware) | Delaware Court of Chancery             | 2.00 |
| Civil-law (French)   | ICCP-CA Paris                          | 2.00 |

## Per-claim-type PR6 (enforcement bridge), peer courts

PR6 differs by claim type (intra-jurisdictional orders score 1; cross-border orders score 2). This is the most informative stratum for the comparison.

### English Commercial Court (peer)

| Claim type               |  n |  PR6 |
|--------------------------|----|------|
| substantive_breach       |  8 | 2.00 |
| costs_assessment         |  4 | 1.00 |
| jurisdictional_challenge |  4 | 2.00 |
| interim_relief           |  3 | 2.00 |
| arbitration_recognition  |  3 | 2.00 |
| arbitration_enforcement  |  2 | 2.00 |
| summary_judgment         |  2 | 2.00 |
| interpretation           |  2 | 2.00 |
| permission_to_appeal     |  1 | 1.00 |
| case_management          |  1 | 1.00 |

### Delaware Court of Chancery (peer)

| Claim type               |  n |  PR6 |
|--------------------------|----|------|
| substantive_breach       |  8 | 2.00 |
| costs_assessment         |  4 | 1.00 |
| jurisdictional_challenge |  4 | 2.00 |
| interim_relief           |  3 | 2.00 |
| arbitration_recognition  |  3 | 2.00 |
| arbitration_enforcement  |  2 | 2.00 |
| summary_judgment         |  2 | 2.00 |
| interpretation           |  2 | 2.00 |
| permission_to_appeal     |  1 | 1.00 |
| case_management          |  1 | 1.00 |

### ICCP-CA Paris [civil-law foil] (peer)

| Claim type               |  n |  PR6 |
|--------------------------|----|------|
| substantive_breach       |  8 | 2.00 |
| costs_assessment         |  4 | 2.00 |
| jurisdictional_challenge |  4 | 2.00 |
| interim_relief           |  3 | 2.00 |
| arbitration_recognition  |  3 | 2.00 |
| arbitration_enforcement  |  2 | 2.00 |
| summary_judgment         |  2 | 2.00 |
| interpretation           |  2 | 2.00 |
| permission_to_appeal     |  1 | 2.00 |
| case_management          |  1 | 2.00 |

## System properties — peer courts

| Court                                  | SP1 | SP2 |
|----------------------------------------|-----|-----|
| English Commercial Court (peer)        | 2   | 2   |
| Delaware Court of Chancery (peer)      | 2   | 2   |
| ICCP-CA Paris [civil-law foil] (peer)  | 2   | 2   |

## Falsifiable prediction

All three peer courts sit near the ceiling (1.85 or above) by class default. The defaults were set when regex scores put the three courts near 1.9; the model now puts them at 1.33 to 1.58. We expect named peer judgments scored by the same model to fall in that range too, for texts of similar length. If they stay at 1.85 or above, the DIFC, ADGM and SICC texts meet the rubric less fully than those of older courts. If PR3 falls below 2 for ICCP-CA Paris, the rubric needs explicit civil-law adaptation.
