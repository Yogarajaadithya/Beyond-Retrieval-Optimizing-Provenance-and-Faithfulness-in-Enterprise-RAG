# Bijl de Vroe et al. 2021 — MONTEE

**Tags**: #citation

## BibTeX

```bibtex
@inproceedings{bijldevroe2021montee,
  title={MONTEE: Modality-Negation Tagging for Event Extraction},
  author={Bijl de Vroe, Sander and Guillou, Liane and Stanovsky, Gabriel and Cohen, Shay B. and Steedman, Mark},
  booktitle={Proceedings of the 4th Workshop on Challenges and Applications of Automated Extraction of Socio-political Events from Text (CASE) at ACL-IJCNLP 2021},
  year={2021},
  url={https://aclanthology.org/2021.case-1.6}
}
```

(With follow-up Edinburgh thesis work, 2022.)

## Summary

A 2021 workshop paper introducing **MONTEE** — a system that tags events extracted from text with **modality** flags (asserted vs hypothetical vs negated). Directly addresses the limitation identified in [[Niklaus-2018-OpenIE-Survey]] that OpenIE drops modality information.

The paper explicitly identifies **KG construction as the downstream task most damaged** by modality loss.

## Why we cite it

### As confirmation that the body-text-rule limitation extends to modality

Beyond conditionals ("if X then Y"), the [[Body-Text-Rule-Limitation]] also encompasses modality:
- "The university **may not** enter into a contract …" (negation)
- "Approval **must** be obtained …" (obligation)
- "Faculty **shall** disclose …" (deontic)

These modality markers carry critical legal/policy meaning, and standard entity extraction drops them just as it drops conditionals.

The 2/3-vote rule's actual sentence in Doc 3 page 3 uses negation + conjunctive consequent: *"the university **may not** enter into a contract with any supplier affiliated with a university employee **without** first disclosing … **and** receiving approval via a 2/3 vote."*

Standard extraction:
- Drops the negation ("may not")
- Drops the modality ("without first" — a precondition)
- Loses the conjunctive consequent ("disclosure AND approval")

All three forms of information loss are documented in MONTEE.

### As intermediate evidence in the OpenIE-to-modern lineage

The citation lineage for [[Body-Text-Rule-Limitation]]:

1. [[Niklaus-2018-OpenIE-Survey]] (2018) — foundational, drops conditionals + modality + context
2. **[[BijldeVroe-2021-MONTEE]]** (2021) — modality loss specifically harms KG construction
3. [[Chung-2026-GraphCompliance]] (2026) — SOTA with Compliance Unit schema, gains only +4.1-7.2 pp
4. [[Horner-2025-Legal-Formalization]] (2025/26) — best published extraction accuracy ~74 F1

MONTEE is the bridging citation that takes us from the foundational survey to modern work.

## What the thesis cites it for specifically

1. **Limitations chapter**: secondary citation for [[Body-Text-Rule-Limitation]], showing that modality loss is independently studied and known to harm KG construction
2. **Related Work chapter**: in the OpenIE → modern-extraction lineage of citations
3. **Future Work**: if we ever extend the optional Rule-entity validation experiment, MONTEE-style modality tagging would be a natural extension

## Quotable framing

From the deep research summary:

> "Bijl de Vroe et al.'s MONTEE work … explicitly identifies KG construction as the downstream task most damaged by modality loss."

This is a peer-reviewed academic acknowledgement of exactly the failure mode we observe.

## Related concepts

- [[Body-Text-Rule-Limitation]]
- [[Graph-RAG-Paradigm]]
- [[Entity-Extractor]]

## See also

- [[Niklaus-2018-OpenIE-Survey]] — the foundational predecessor
- [[Chung-2026-GraphCompliance]] — modern SOTA on the same problem
- Research: [[Body-Text-Rule-Extraction-Research-2026-05-13]]
