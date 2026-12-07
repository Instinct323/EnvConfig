---
name: config-design
description: Use when designing, reviewing, or refactoring application, deployment, or data-processing configuration. Start from variability and valid states, then design configuration representation, contracts, and verification.
---

# Configuration Design

Identify variable behavior and its constraints before choosing a representation, then verify the actual results. Check each item against usage scenarios, configuration examples, consumer code, and existing contracts. Mark items N/A when inapplicable; state assumptions or open questions when evidence is missing.

## Design Checklist

### Model Variability

- [ ] **Needs and boundaries**: Who needs to control which variations? Does every option have a purpose, without exposing unnecessary implementation details?
- [ ] **States and constraints**: Which options are required, mutually exclusive, or dependent? Define valid combinations and their behavior while preserving independent needs.
- [ ] **Data responsibility**: Who maintains each fact, and which values can be derived? Does necessary redundancy have synchronization rules, and do automated processes preserve user-maintained values?

### Design Representation and Contracts

- [ ] **Representation**: Does the configuration clearly express user intent and valid states? Compare fields, structures, and layering, weighing duplication, hidden dependencies, and modification costs.
- [ ] **Interpretation**: Are field meanings, types, defaults, ranges, and units clear, along with parsing, precedence, path, and error-handling rules?
- [ ] **Observability**: When troubleshooting or reproduction requires it, can users identify the effective values and their sources?
- [ ] **Evolution and compatibility**: Which readers and writers depend on existing behavior? What are the compatibility impacts, and are migration, transition, or rollback needed?

## Verification

- [ ] **Correctness**: Verify valid and invalid combinations, parsing, and effective behavior according to risk. Where applicable, check references, collection semantics, numerical conversions, and rounding.
- [ ] **Usability and evolution**: Check whether typical tasks are easy to complete, errors can be diagnosed, and changes satisfy existing contracts.
- [ ] **Reproducibility and security**: Where applicable, check configuration provenance, value preservation after formatting, rebuild idempotence, side effects, and sensitive-data leakage.

## Review and Implementation

- Apply the checklist according to the task and its risks; do not expand scope for consistency alone. Explain key design trade-offs.
- When only reviewing, do not make changes. Report specific issues, impacts, evidence, and recommendations.
- After implementation, report changes, key trade-offs, compatibility impacts, verification results, and unverified areas. Distinguish intentional behavior changes from refactoring that should preserve semantics.
