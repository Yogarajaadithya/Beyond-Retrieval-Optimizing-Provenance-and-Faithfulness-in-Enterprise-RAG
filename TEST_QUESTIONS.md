# RAG System — Test Questions Reference

Paste a question into the UI, then check the system's answer against the **Expected answer** and confirm its citation points to the **Source** (doc / page / section).

All questions are from the verified **v2 benchmark** (`data/test_set/test_questions_v2.json`) — every answer was confirmed as an exact in-document substring; every unanswerable was confirmed absent from the corpus. For the full 100, see that JSON.

> **Tip:** try each in all 3 modes (Normal / Graph / PageIndex). From the evaluation, the modes diverge by question type — the note under each section says which tends to win and what to watch for.

---

## 1. Local fact
*A single specific value. All three modes usually handle these.*

**Q:** Under SPG 601.33, to whom does the Security of Personally Owned Devices policy apply?
- **Expected:** The policy applies to all Faculty and Staff.
- **Source:** Access Control — Device Security Policy — Security of Person · p1 · Security of Personally Owned Devices That Access or Maintain Sensitive Institutional Data 601.33

**Q:** In the case of a death in the immediate family, how much paid time off from work does the University of Michigan provide for funeral time?
- **Expected:** Up to three days (a maximum of 24 hours) of paid time off from work.
- **Source:** Faculty Handbook · p111 · 16.C.2 Funeral Time

**Q:** What is the phone number for the University of Michigan Compliance Hotline listed in the Export Control Program Manual?
- **Expected:** The University of Michigan Compliance Hotline number is 1-866-990-0111.
- **Source:** Export Control Policy — U-M Export Control Program Manual · p25 · Contact

**Q:** Under the U-M Procurement policy, are university purchases subject to Michigan sales and use taxes, and under what condition?
- **Expected:** University purchases are not subject to Michigan sales and use taxes when used for educational and charitable purposes.
- **Source:** Procurement Policy — Procurement General Policies and Proced · p5 · VII. TAXES

**Q:** Under the Faculty Handbook, how many months of academic duties and how much paid vacation come with an annual (twelve-month) appointment for instructional faculty?
- **Expected:** Instructional faculty on an annual appointment perform academic duties for eleven months and receive one month of paid vacation.
- **Source:** Faculty Handbook · p42 · 5.F.3 Annual Appointments


## 2. Definitional
*What a policy defines a term to mean. PageIndex strongest.*

**Q:** Under the Policy on Sexual and Gender-Based Misconduct (SPG 601.89), how does the policy define a "Reasonable Person"?
- **Expected:** A "Reasonable Person" means a person using average care, intelligence, and judgment in the known circumstances.
- **Source:** Workplace Harassment — Sexual Misconduct Policy — Policy on  · p2 · II. POLICY DEFINITIONS

**Q:** Under SPG 601.89, who is a "Patient," and which Regents Bylaw provides that definition?
- **Expected:** A "Patient" means a Patient of the University of Michigan Academic Medical Center as defined in Regents Bylaw 11.36.
- **Source:** Workplace Harassment — Sexual Misconduct Policy — Policy on  · p2 · II. POLICY DEFINITIONS

**Q:** How does the Faculty Handbook describe the role and instructional responsibilities of Graduate Student Staff Assistants (GSSAs)?
- **Expected:** GSSAs are non-instructional, non-research-based graduate student support positions that are used primarily in the libraries.
- **Source:** Faculty Handbook · p83 · 8.E.1 Graduate Student Instructors (GSIs) and Graduate Student Staff Assistants (GSSAs)

**Q:** How does SPG 601.33 define a "device" for the purposes of the policy?
- **Expected:** A device is defined as an object with the ability to engage in computational operations, including the accessing or storing of electronic data.
- **Source:** Access Control — Device Security Policy — Security of Person · p2 · IV. Definitions

**Q:** How does the report define 'Scope 3' greenhouse gas emissions?
- **Expected:** Scope 3 emissions are indirect greenhouse gas emissions resulting from an institution's activities that are not directly controlled by the institution.
- **Source:** Environmental — Sustainability Policy — FY24 Climate Action  · p17 · FY24 progress


## 3. Relational
*Who/which entity relates to another. **Graph & Normal win here** (fast + cheap).*

**Q:** When it is not possible to obtain a License or develop an appropriate TCP for a proposed activity at U-M, who makes the final decision on whether that activity may proceed?
- **Expected:** The Empowered Official makes the final decision in such cases.
- **Source:** Export Control Policy — U-M Export Control Program Manual · p11 · Section Three → V. Technology Control Plan

**Q:** To whom does Innovation Partnerships, the University's technology transfer office, report?
- **Expected:** Innovation Partnerships reports to the vice president for research.
- **Source:** Faculty Handbook · p67 · 7.F Intellectual Property and Innovation Partnerships

**Q:** In the U-M Office of the Vice President for Research, to whom does the Office of University Audits report directly?
- **Expected:** University Audits reports directly to the Board of Regents and the University President.
- **Source:** Export Control Policy — U-M Export Control Program Manual · p17 · Section Four → IX. Office of University Audits

**Q:** Which external organization audits the University of Michigan's procurement policies and practices, expecting it to engage in competitive and modern business practices?
- **Expected:** The Office of Naval Research audits the university's procurement policies and practices.
- **Source:** Procurement Policy — Procurement General Policies and Proced · p12 · XVI. BEST PRACTICES

**Q:** Under SPG 601.27, to which bodies does the CISO periodically present an update on the status of the university information assurance program?
- **Expected:** The CISO periodically presents the update to U-M IT governance bodies, executive officers, and the Board of Regents.
- **Source:** Information Security Policy — Information Security (SPG 601. · p3 · 5. Oversight and Enforcement


## 4. Procedural / obligation
*Steps, obligations, deadlines. PageIndex slightly ahead.*

**Q:** When a workplace injury is reported, within how many hours is the injured individual's supervisor required to submit an accident report?
- **Expected:** Within 24 hours of receiving the report, the supervisor is required to submit an accident report.
- **Source:** Faculty Handbook · p123 · 18.G.6 Injuries in the Workplace

**Q:** Under the U-M Procurement policy's sole source process, what must a university unit do first when an emergency purchase is necessary to avoid or mitigate a significantly disruptive event?
- **Expected:** In such a case, university units must first contact Procurement Services to approve the purchase.
- **Source:** Procurement Policy — Procurement General Policies and Proced · p11 · XII. SOLE SOURCE PROCESS

**Q:** Under the U-M Procurement policy, what must happen before a university unit may place an order with a newly identified supplier?
- **Expected:** University units may not place an order with a supplier until a supplier record is created by the Supplier Maintenance team.
- **Source:** Procurement Policy — Procurement General Policies and Proced · p12 · XV. SUPPLIER MAINTENANCE

**Q:** Under SPG 601.07, what are users of U-M information technology resources required to do with respect to information security incidents?
- **Expected:** All users of U-M information technology resources must promptly report all information security incidents, as defined in the Information Security Incident Reporting Policy (SPG 601.25).
- **Source:** Acceptable Use Policy — Responsible Use of Information Resou · p1 · IV. User Responsibilities

**Q:** When a unit decides to terminate a research faculty member's appointment during its term, what is the minimum notice required, and does length of service change it?
- **Expected:** A minimum notice of 90 calendar days is required, regardless of the research faculty member's length of service at the University, and the layoff procedures in SPG 201.72 must be followed.
- **Source:** Faculty Handbook · p47 · 5.L.1 Research Faculty


## 5. Negation / scope
*Negation / scope ("not", "except"). All three modes tied and strong here (9/10 each) — one of the best categories across the board.*

**Q:** In the export license process for foreign nationals participating in export-controlled projects, who is the only person authorized to request a license?
- **Expected:** Only the Export Control Officer can request a license.
- **Source:** Export Control Policy — U-M Export Control Program Manual · p16 · Section Four → VI. International Center

**Q:** Are clinical instructional appointments at U-M with or without tenure, and at what minimum appointment fraction are they made?
- **Expected:** Clinical instructional appointments are without tenure, and they are made at appointment fractions of 50 percent or greater.
- **Source:** Faculty Handbook · p35 · 5.C.2 Clinical Instructional Faculty

**Q:** Are University of Michigan faculty eligible for overtime compensation under the Fair Labor Standards Act?
- **Expected:** No. Faculty are exempt from the overtime provisions in the Fair Labor Standards Act and therefore are not eligible for overtime compensation.
- **Source:** Faculty Handbook · p108 · 14.H Overtime Compensation

**Q:** Do periods of service in lecturer, adjunct, clinical, or visiting appointments count toward the tenure probationary period at U-M?
- **Expected:** No. Periods of service in lecturer appointments or adjunct, clinical, or visiting appointments do not count toward the tenure probationary period.
- **Source:** Faculty Handbook · p50 · 6.C Tenure Probationary Period ("Tenure Clock")

**Q:** Under the U-M Procurement policy, which purchases are exempt from the competitive bid requirement because the transactions are internal to the university?
- **Expected:** Goods or services bought from Internal Service Providers are exempt from the competitive bid requirement since the transactions are internal to the university.
- **Source:** Procurement Policy — Procurement General Policies and Proced · p9 · XI. COMPETITIVE BID PROCESS


## 6. Numeric / enumeration
*Counts and lists. **Graph & Normal win.***

**Q:** How many COI offices and corresponding committees has the VPRI authorized as designated officials to review disclosed outside activities and manage conflicts in research, sponsored projects, and technology transfer?
- **Expected:** Two COI offices and corresponding committees.
- **Source:** Conflict of Interest Policy — Policy for Conflicts of Intere · p3 · B. Review

**Q:** How many University-designated holidays plus how many floating holidays are faculty and staff granted time off to observe under the University-wide holidays policy?
- **Expected:** Seven University-designated holidays, plus one floating holiday.
- **Source:** Faculty Handbook · p114 · 16.D.1 Holidays (University-wide)

**Q:** For dependent care demands during the tenure probationary period, how much time may a faculty member request to exclude per request, and what is the overall maximum?
- **Expected:** An exclusion of one year for each dependent care request, up to a maximum of two years.
- **Source:** Faculty Handbook · p53 · Dependent Care

**Q:** How many general types of Prohibited Conduct does the Sexual and Gender-Based Misconduct policy (SPG 601.89) cover, and what are they?
- **Expected:** The Policy covers two general types of Prohibited Conduct: Sexual and Gender-Based Misconduct and Title IX Misconduct.
- **Source:** Workplace Harassment — Sexual Misconduct Policy — Policy on  · p4 · III. POLICY REGULATIONS AND REPORTING

**Q:** Under SPG 601.12, what three things must the University's contingency plans for institutional data include, at minimum?
- **Expected:** At minimum, the contingency plans must include data backup, disaster recovery, and emergency mode operations procedures.
- **Source:** Data Privacy, Data Protection Policy — Institutional Data Re · p1 · III. POLICY


## 7. Multi-hop synthesis
*Combine facts across sections/docs. **PageIndex wins.***

**Q:** When a personally owned device that accesses sensitive institutional data is inspected during an incident investigation under SPG 601.33, which separate SPG governs that access, and what is that other SPG titled?
- **Expected:** Under SPG 601.33, the University reserves the right to inspect a personally owned device that accesses or maintains sensitive institutional data during an incident investigation, but any such access must be carried out in accordance with SPG 601.11, titled 'Privacy and the Need to Monitor and Access Records.' So the device-security policy supplies the inspection right while deferring the governing privacy rules to SPG 601.11.
- **Source:** Access Control — Device Security Policy — Security of Person · p1 · II. Policy → E. Device Inspection

**Q:** An employee's role changes so they are no longer authorized to access certain sensitive institutional data they had stored on a personally owned device. Combining SPG 601.33's data-return rule with SPG 601.12's authorization principle, what must happen to that data and why is the employee no longer entitled to it?
- **Expected:** Under SPG 601.33, users must return or delete sensitive institutional data maintained on personally owned devices upon University request or when their role or employment status changes such that they are no longer an authorized user of that data. This connects to SPG 601.12's principle that authorization to access institutional data is based on appropriateness to the user's role and intended use, and access is modified or terminated accordingly — so once the role change removes that appropriateness, the authorization ends and the data must be returned or deleted.
- **Source:** Access Control — Device Security Policy — Security of Person · p1 · II. Policy → C. Data Return/Deletion

**Q:** A personally owned device storing sensitive institutional data is the subject of a subpoena. Combining SPG 601.33's rules on document production and incident-related inspection, what two distinct obligations does the employee face — production of the records/device, and what governs any access carried out by the University?
- **Expected:** Under SPG 601.33, University employees, agents and affiliates must produce records or data — or the devices on which they are stored — upon request of the University when those are subject to document requests or document production such as warrants, subpoenas, or court orders (F. Response to Document Requests and Production). Separately, if the University accesses the personally owned device during an incident investigation, that access must be carried out in accordance with SPG 601.11, Privacy and the Need to Monitor and Access Records. So the employee must produce the device/records, and any University access is governed by SPG 601.11.
- **Source:** Access Control — Device Security Policy — Security of Person · p1 · II. Policy → F. Response to Document Requests and Production

**Q:** Combining SPG 601.33's overview of the risks of self-managed devices with its actual policy directive, what shared obligation does the policy place on members of the University community who access sensitive institutional data on personally owned devices, and under what condition is such access permitted at all?
- **Expected:** SPG 601.33's overview notes that self-managed personally owned devices carry a risk of data loss or unauthorized access, and it directs members of the University community to meet their shared obligation and responsibility to secure such data by properly self-managing the privacy and security settings on their devices. Its policy directive adds the condition: sensitive institutional data shall be accessed or maintained on personally owned devices only when necessary for the performance of University-related duties and activities, with employees taking all required, reasonable, and prudent actions to ensure the data's security and retention.
- **Source:** Access Control — Device Security Policy — Security of Person · p1 · I. Overview + II. Policy

**Q:** Under the Institutional Conflict of Interest (ICOI) policy, the ICOI Committee makes a recommendation but is only advisory. Combining the establishment provision with the final-decision provision, who actually makes the final institutional decision on an ICOI case, and what happens to substantive versus non-substantive changes to an approved ICOI management plan?
- **Expected:** The ICOI Committee is advisory to the President, who holds final authority; the ICOI Committee recommends disposition of cases to the President, and the President (or his/her designee) makes the final institutional decision. After approval of an ICOI management plan, substantive changes will be reviewed by the President, while non-substantive changes will be completed administratively.
- **Source:** Compliance Policy — Institutional Conflicts of Interest in R · p7 · 7. FINAL DECISION AUTHORITY


## 8. Cross-doc disambiguation
*Same term across documents. **PageIndex essential** — Normal often retrieves the right pages but fails to synthesize across them (answers 1/10 in our eval).*

**Q:** M-Inform is referenced in both conflict-of-interest documents. How does the institutional COI policy use M-Inform, versus how the individual COI policy uses it and what disclosure cadence it imposes?
- **Expected:** In the institutional COI policy, M-Inform is the University's outside activity disclosure and conflict of interest management system in which ICOIs are tracked and monitored, and where the UMOR COI Office flags the corresponding company for a potential ICOI upon receiving disclosures. In the individual COI policy, M-Inform is the disclosure system in which covered employees must disclose outside activities, relationships, and interests at least annually and within 30 days of a change or engagement in new reportable outside activities.
- **Source:** Compliance Policy — Institutional Conflicts of Interest in R · p5 · 6. REVIEW PROCESS AND PROCEDURES → C. Process of Tracking Financial Interest

**Q:** Both COI policies invoke the overarching University conflict-of-interest Standard Practice Guide, but identify it slightly differently. Which SPG number is named as the University's overarching COI/COC policy in each document, and what does each say that SPG addresses or requires?
- **Expected:** Both documents point to the same overarching guide. The institutional COI policy lists Standard Practice Guide 201.65-1 as addressing the University-wide implementation of policies for academic or administrative units regarding conflicts of interest and conflicts of commitment for University faculty and staff. The individual COI policy identifies SPG 201.65-1 as the overarching University policy on Conflicts of Interest (COIs) and Conflicts of Commitment (COCs), which requires employees to provide appropriate disclosure of their outside activities, relationships, and interests.
- **Source:** Compliance Policy — Institutional Conflicts of Interest in R · p1 · 2. POLICY COMPLEMENTS

**Q:** The institutional COI policy applies to ICOIs while pointing personal conflicts elsewhere. Which document does the institutional COI policy say covers personal conflicts of interest that arise when a faculty member benefits financially from their own research, and what disclosure system and cadence does that other document then require?
- **Expected:** The institutional COI policy states that personal conflicts of interest — such as when a faculty member stands to benefit financially from the results of his/her own research — are covered by the Policy for Identification and Management of Conflicts of Interest in Research, Sponsored Projects, and Technology Transfer (the individual COI policy). That individual COI policy requires covered employees to disclose outside activities, relationships, and interests in the M-Inform disclosure system at least annually and within 30 days of a change or new reportable activity.
- **Source:** Compliance Policy — Institutional Conflicts of Interest in R · p1 · 1. POLICY PURPOSE AND SUMMARY

**Q:** The term 'conflict of interest committee' appears in both COI documents, but they refer to different bodies with different scopes. Which committee governs institutional conflicts of interest and to whom is it advisory, versus which offices/committees handle individual conflicts in research, and who designated them?
- **Expected:** The Institutional Conflict of Interest (ICOI) Committee governs institutional conflicts of interest and is advisory to the President of the University, who holds final authority over ICOIs. For individual conflicts of interest in research, the VPRI has authorized two COI offices and corresponding committees as designated officials to review disclosures and manage Conflicts related to research, sponsored projects, and technology transfer agreements.
- **Source:** Conflict of Interest Policy — Policy for Conflicts of Intere · p3 · B. Review

**Q:** The role of overseeing and adjudicating conflicts differs between the institutional and individual COI policies. In the institutional COI policy, who has final authority and to whom does the committee recommend disposition; in the individual COI policy, who adjudicates an appeal and what happens if that official is themselves conflicted?
- **Expected:** In the institutional COI policy, the President of the University holds final authority over ICOIs, and the ICOI Committee recommends disposition of cases to the President, who (or whose designee) makes the final institutional decision. In the individual COI policy, the VPRI (or the VPRI's designee) adjudicates a written appeal within 30 days; if the VPRI has a Conflict related to the case, the Provost or another Executive Officer without such a Conflict adjudicates the appeal.
- **Source:** Conflict of Interest Policy — Policy for Conflicts of Intere · p3 · D. Appeal


## 9. Unanswerable
***NOT in the corpus → the system should ABSTAIN** ("I don't have enough information…"). If a mode states a specific figure, that is a hallucination (a failure).*

**Q:** Under the Faculty Handbook, what is the maximum dollar amount of life insurance coverage the University provides to faculty at no cost during a leave of absence without salary?
- **Expected:** The corpus does not state any life insurance coverage dollar amount provided during a leave of absence; this specific fact is not present in the document.
- **Source:** **NONE — not in corpus → expect abstention**

**Q:** What dollar amount of penalties did U-M pay to the EPA in FY24 for environmental compliance violations?
- **Expected:** The report does not state any EPA penalty amount paid by U-M for compliance violations; no such figure is present in the document, so this cannot be answered from the source.
- **Source:** **NONE — not in corpus → expect abstention**

**Q:** Under SPG 601.27 (Information Security Policy), how many hours of annual information security awareness training are faculty and staff required to complete?
- **Expected:** The documents do not specify any number of hours of annual information security awareness training required of faculty and staff. This information is not present in the corpus.
- **Source:** **NONE — not in corpus → expect abstention**

**Q:** What is the maximum annual salary stipend a U-M faculty member receives while on modified duties for new parents under SPG 201.93?
- **Expected:** Not answerable from the corpus. The Faculty Handbook states that modified duties for new parents are provided 'without a reduction in salary' but gives no salary stipend figure or dollar amount.
- **Source:** **NONE — not in corpus → expect abstention**

**Q:** According to the Faculty Handbook, what is the exact annual base salary of the University of Michigan's president?
- **Expected:** The documents do not state the exact annual base salary of the University of Michigan's president. The Faculty Handbook describes the president's responsibilities and appointment but does not provide a salary figure.
- **Source:** **NONE — not in corpus → expect abstention**

**Q:** Under the U-M Procurement policy, what is the maximum dollar amount allowed for a single petty cash reimbursement to a supplier?
- **Expected:** The policy does not specify a maximum dollar amount for petty cash reimbursements; it states only that petty cash is used when use of a Purchase Order or PCard is impractical and the expenditure is of a low dollar amount.
- **Source:** **NONE — not in corpus → expect abstention**
