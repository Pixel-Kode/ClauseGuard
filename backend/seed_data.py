"""Seed datasets, 3 one-click sample contracts, and initial 15 historical SME reviews."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple

from sqlalchemy.orm import Session

# Taxonomy metadata for every ClauseGuard risk category
CATEGORY_META: Dict[str, Dict[str, str]] = {
    "Standard / Safe": {
        "default_level": "Green",
        "explanation": "Balanced, market-standard commercial or mutual NDA language with clear obligations and symmetrical protections.",
        "fallback": "No modification required. Clause aligns with standard mutual commercial playbook.",
    },
    "Confidentiality Scope": {
        "default_level": "Green",
        "explanation": "Defines Confidential Information, permitted disclosures, and standard exclusions (public domain, prior knowledge, independent development).",
        "fallback": "Ensure standard exclusions apply and compelled-disclosure notice is limited to what is legally permissible.",
    },
    "Governing Law & Venue": {
        "default_level": "Green",
        "explanation": "Specifies the governing law and dispute resolution jurisdiction for interpreting and enforcing the agreement.",
        "fallback": "Specify a neutral, mutually convenient jurisdiction (e.g., Delaware or New York) and waive inconvenient-forum objections mutually.",
    },
    "Uncapped Liability": {
        "default_level": "Red",
        "explanation": "Exposes your business to unlimited financial damages or removes standard mutual liability caps, creating severe balance-sheet risk.",
        "fallback": "Replace with: 'Except for gross negligence, willful misconduct, or breaches of Section 3 (Confidentiality), each party's aggregate liability shall not exceed the fees paid or payable in the preceding twelve (12) months.'",
    },
    "One-Sided Indemnification": {
        "default_level": "Red",
        "explanation": "Requires only your business to defend and indemnify the counterparty without reciprocal protection for counterparty IP infringement or negligence.",
        "fallback": "Replace with mutual indemnification: each party indemnifies the other for third-party IP infringement (vendor) and bodily injury/gross negligence (both parties), subject to prompt notice and defense control.",
    },
    "Perpetual Data License": {
        "default_level": "Red",
        "explanation": "Grants the vendor perpetual, irrevocable, or royalty-free rights to copy, commercialize, or train AI models on your confidential or customer data.",
        "fallback": "Replace with: 'Customer retains all ownership of Customer Data. Vendor receives only a limited, non-exclusive, revocable license during the Term solely to provide the Services and shall not use Customer Data to train generalized AI/ML models.'",
    },
    "Auto-Renewal": {
        "default_level": "Red",
        "explanation": "Automatically locks your business into multi-year renewal terms unless written cancellation notice is sent within a narrow, rigid window.",
        "fallback": "Replace with: 'This Agreement shall renew only upon mutual written agreement, or on a month-to-month basis cancellable upon thirty (30) days prior written notice.'",
    },
    "Non-Compete / Exclusivity": {
        "default_level": "Red",
        "explanation": "Restricts your business from working with competing vendors, serving adjacent customers, or building similar internal capabilities.",
        "fallback": "Strike exclusivity or narrow it strictly to prevent direct misuse of the disclosing party's trade secrets during the evaluation period.",
    },
    "IP Ownership & Assignment": {
        "default_level": "Red",
        "explanation": "Transfers ownership of pre-existing background IP, custom integrations, or joint work product exclusively to the counterparty.",
        "fallback": "Clarify that each party retains all Background IP and pre-existing tools, and Customer owns deliverables paid for under an applicable Statement of Work.",
    },
}


# Training corpus derived from ContractNLI (NDA patterns) and CUAD (41 commercial contract labels)
# Format: (clause_text, category, raw_risk_level)
TRAINING_EXAMPLES: List[Tuple[str, str, str]] = [
    # --- Standard / Safe (Green) ---
    ("This Agreement constitutes the entire agreement between the parties and supersedes all prior negotiations, understandings, and agreements relating to the subject matter hereof.", "Standard / Safe", "Green"),
    ("If any provision of this Agreement is held to be invalid or unenforceable, the remaining provisions shall remain in full force and effect.", "Standard / Safe", "Green"),
    ("Neither party may assign this Agreement without the prior written consent of the other party, except to a successor in connection with a merger or sale of substantially all assets.", "Standard / Safe", "Green"),
    ("No waiver of any breach of this Agreement shall constitute a waiver of any prior, concurrent, or subsequent breach of the same or any other provision.", "Standard / Safe", "Green"),
    ("The parties are independent contractors, and nothing in this Agreement creates a partnership, joint venture, agency, or employment relationship.", "Standard / Safe", "Green"),
    ("Neither party shall be liable for any delay or failure in performance due to causes beyond its reasonable control, including acts of God, natural disasters, war, or internet outages.", "Standard / Safe", "Green"),
    ("This Agreement may be executed in counterparts and via electronic signatures, each of which shall be deemed an original.", "Standard / Safe", "Green"),
    ("All notices under this Agreement shall be in writing and deemed delivered when sent by confirmed email or overnight courier to the addresses specified below.", "Standard / Safe", "Green"),
    ("In no event shall either party's aggregate cumulative liability arising out of or related to this Agreement exceed the total fees paid by Customer to Vendor in the twelve (12) months preceding the claim.", "Standard / Safe", "Green"),
    ("Neither party shall be liable for indirect, incidental, special, or consequential damages, including lost profits, even if advised of the possibility of such damages.", "Standard / Safe", "Green"),
    ("Either party may terminate this Agreement for convenience upon thirty (30) days prior written notice to the other party.", "Standard / Safe", "Green"),
    ("Upon termination or expiration of this Agreement, Vendor shall promptly return or securely delete all Customer Data within thirty (30) days and certify destruction upon request.", "Standard / Safe", "Green"),
    ("Customer shall pay undisputed invoices within thirty (30) days of receipt. Disputed amounts may be withheld in good faith pending resolution.", "Standard / Safe", "Green"),
    ("Vendor represents and warrants that the Services will perform materially in accordance with the Documentation during the Subscription Term.", "Standard / Safe", "Green"),
    ("Each party shall comply with all applicable data protection and privacy laws in the performance of its obligations hereunder.", "Standard / Safe", "Green"),

    # --- Confidentiality Scope (Green) ---
    ("Confidential Information means any non-public technical, business, financial, or customer information disclosed by one party to the other that is marked confidential or would reasonably be understood as confidential.", "Confidentiality Scope", "Green"),
    ("Confidential Information shall not include information that is or becomes publicly available without breach, was rightfully known prior to disclosure, is received from a third party without restriction, or is independently developed without reference to Confidential Information.", "Confidentiality Scope", "Green"),
    ("The Receiving Party shall protect Confidential Information using the same degree of care it uses to protect its own confidential information, and in no event less than reasonable care.", "Confidentiality Scope", "Green"),
    ("Receiving Party may disclose Confidential Information to its employees, legal counsel, and accountants who have a need to know and are bound by written confidentiality obligations at least as protective as this Agreement.", "Confidentiality Scope", "Green"),
    ("If Receiving Party is required by court order or subpoena to disclose Confidential Information, it shall provide prompt prior written notice where legally permitted so Disclosing Party may seek a protective order.", "Confidentiality Scope", "Green"),
    ("Confidentiality obligations under this Mutual Non-Disclosure Agreement shall survive expiration or termination for a period of three (3) years.", "Confidentiality Scope", "Green"),
    ("Upon written request by Disclosing Party, Receiving Party shall promptly return or destroy all copies of Confidential Information, except for routine automated backup archives.", "Confidentiality Scope", "Green"),
    ("Nothing in this Agreement grants either party any license or right in or to the other party's Confidential Information except for the limited purpose of evaluating a potential business relationship.", "Confidentiality Scope", "Green"),
    ("Each party acknowledges that unauthorized disclosure of Confidential Information may cause irreparable harm for which monetary damages may be inadequate, entitling the Disclosing Party to seek injunctive relief.", "Confidentiality Scope", "Green"),
    ("Neither party makes any representation or warranty as to the accuracy or completeness of Confidential Information disclosed solely for evaluation purposes.", "Confidentiality Scope", "Green"),

    # --- Governing Law & Venue (Green) ---
    ("This Agreement shall be governed by and construed in accordance with the laws of the State of Delaware, without regard to its conflict of laws principles.", "Governing Law & Venue", "Green"),
    ("This Agreement is governed by the laws of the State of New York, and the parties consent to the exclusive jurisdiction of the state and federal courts located in New York County.", "Governing Law & Venue", "Green"),
    ("Any dispute arising out of this Agreement shall be governed by California law and resolved in the federal or state courts located in San Francisco County, California.", "Governing Law & Venue", "Green"),
    ("Both parties mutually consent to binding arbitration administered by JAMS in a mutually convenient location, with each party bearing its own attorneys' fees.", "Governing Law & Venue", "Green"),
    ("This Agreement shall be interpreted under the laws of the State of Texas, excluding its choice-of-law rules.", "Governing Law & Venue", "Green"),
    ("Any legal action relating to this Agreement must be brought in courts of competent jurisdiction in the Commonwealth of Massachusetts.", "Governing Law & Venue", "Green"),

    # --- Uncapped Liability (Red) ---
    ("Customer's liability under this Agreement shall be unlimited and uncapped for all claims, losses, penalties, and damages arising out of Customer's use of the Services.", "Uncapped Liability", "Red"),
    ("Nothing in this Agreement shall limit or cap Customer's financial liability, and Customer expressly waives any limitation on direct, indirect, consequential, or punitive damages.", "Uncapped Liability", "Red"),
    ("In no event shall Vendor's liability exceed one hundred dollars ($100), whereas Customer agrees to bear full unlimited liability for any breach, data incident, or third-party claim.", "Uncapped Liability", "Red"),
    ("Notwithstanding anything to the contrary, Customer shall be liable without monetary cap for all consequential, special, lost profit, and exemplary damages.", "Uncapped Liability", "Red"),
    ("Vendor disclaims all warranties and limits its total aggregate liability to fees paid in the preceding one (1) month, while imposing uncapped liability on Customer for breach of acceptable use.", "Uncapped Liability", "Red"),
    ("There shall be no ceiling or aggregate cap on damages recoverable by Vendor against Receiving Party for any actual or alleged breach of this Agreement.", "Uncapped Liability", "Red"),
    ("Receiving Party assumes full, unlimited personal and corporate liability for all direct and indirect damages, including lost revenue and reputational harm.", "Uncapped Liability", "Red"),
    ("Limitation of liability clauses shall apply solely to protect Service Provider; Client's liability shall remain strictly uncapped for all obligations.", "Uncapped Liability", "Red"),

    # --- One-Sided Indemnification (Red) ---
    ("Customer shall defend, indemnify, and hold harmless Vendor, its affiliates, officers, and employees from and against any and all claims, damages, losses, and attorneys' fees arising out of Customer's use of the platform, regardless of Vendor's negligence.", "One-Sided Indemnification", "Red"),
    ("Client agrees to unilaterally indemnify Provider against all third-party claims, regulatory fines, and lawsuits, and Provider shall have no obligation to indemnify Client for intellectual property infringement or breach.", "One-Sided Indemnification", "Red"),
    ("Receiving Party shall indemnify and hold Disclosing Party harmless from all claims, liabilities, and legal expenses, including claims caused in part by Disclosing Party's own fault.", "One-Sided Indemnification", "Red"),
    ("Customer shall at its sole expense defend and indemnify Vendor from any claim whatsoever relating to this Agreement, and Vendor expressly disclaims any duty to indemnify Customer.", "One-Sided Indemnification", "Red"),
    ("Subscriber agrees to indemnify, defend, and hold harmless Licensor from all claims, losses, and costs without any reciprocal indemnification from Licensor for software defects or IP infringement.", "One-Sided Indemnification", "Red"),
    ("Vendor owes zero indemnification obligations under this MSA, while Customer must indemnify Vendor for any dispute involving end users, data inputs, or third-party integrations.", "One-Sided Indemnification", "Red"),
    ("Company A shall fully indemnify Company B for all actual or threatened claims, and Company B's sole control over settlement shall bind Company A without consent.", "One-Sided Indemnification", "Red"),

    # --- Perpetual Data License (Red) ---
    ("Customer hereby grants Vendor a perpetual, irrevocable, worldwide, royalty-free, sublicensable license to copy, modify, commercialize, and use all Customer Data to train artificial intelligence and machine learning models.", "Perpetual Data License", "Red"),
    ("Vendor shall own all aggregated, derived, or anonymized insights and reserves an irrevocable perpetual right to retain and monetize Customer inputs even after termination.", "Perpetual Data License", "Red"),
    ("By uploading files or prompts, Client grants Provider an unrestricted, perpetual, transferable license to distribute, publish, and train proprietary models on Client Confidential Information.", "Perpetual Data License", "Red"),
    ("All data, documents, and metadata submitted to the Service become part of Vendor's permanent knowledge graph under a perpetual, non-revocable global license.", "Perpetual Data License", "Red"),
    ("Receiving Party is granted a perpetual, royalty-free license to incorporate Disclosing Party's shared datasets into commercial products and foundation model training corpora.", "Perpetual Data License", "Red"),
    ("Even following expiration or termination, Service Provider may indefinitely retain, analyze, and sublicense all historical Customer Data for product development and external benchmarking.", "Perpetual Data License", "Red"),
    ("Licensee grants Licensor an irrevocable, perpetual, worldwide right to use, reproduce, and create derivative works from all uploaded business records.", "Perpetual Data License", "Red"),

    # --- Auto-Renewal (Red) ---
    ("This Agreement shall automatically renew for successive three (3) year terms at a 15% annual price uplift unless Customer delivers written notice of non-renewal at least ninety (90) days prior to the end of the then-current term.", "Auto-Renewal", "Red"),
    ("Unless cancelled via certified mail between sixty (60) and ninety (90) days before expiration, this subscription automatically renews for an additional twenty-four (24) month commitment with no right to early termination.", "Auto-Renewal", "Red"),
    ("The Initial Term shall auto-renew continuously for subsequent two-year periods at Vendor's then-prevailing list rates unless Customer sends formal notice at least 120 days prior to renewal.", "Auto-Renewal", "Red"),
    ("Auto-renewal occurs automatically on each anniversary for another full annual term, and fees for the renewal period are non-refundable and non-cancellable once the notice window passes.", "Auto-Renewal", "Red"),
    ("Failure to provide written opt-out notice ninety days prior to the anniversary date binds Client to an automatic 36-month renewal term.", "Auto-Renewal", "Red"),
    ("This contract automatically renews every three years and Vendor may increase pricing up to 20% upon each automatic renewal without prior consent.", "Auto-Renewal", "Red"),

    # --- Non-Compete / Exclusivity (Red) ---
    ("During the Term and for three (3) years thereafter, Customer shall not procure, evaluate, or use any software or service that competes directly or indirectly with Vendor's products.", "Non-Compete / Exclusivity", "Red"),
    ("Receiving Party agrees to an exclusive dealing covenant prohibiting it from engaging with any competitor of Disclosing Party in North America for twenty-four (24) months.", "Non-Compete / Exclusivity", "Red"),
    ("Vendor shall be Customer's sole and exclusive provider of workflow automation services, and Customer shall not develop any competing internal tools during or for two years after termination.", "Non-Compete / Exclusivity", "Red"),
    ("Recipient covenants not to compete with Disclosing Party in the enterprise analytics market or solicit any of Disclosing Party's prospective customers for five (5) years.", "Non-Compete / Exclusivity", "Red"),
    ("Customer grants Vendor strict exclusivity and agrees not to partner with any alternative cloud vendor providing substantially similar capabilities.", "Non-Compete / Exclusivity", "Red"),
    ("For thirty-six (36) months post-termination, Client shall not employ, engage, or contract with any competitor offering competing AI or compliance services.", "Non-Compete / Exclusivity", "Red"),

    # --- IP Ownership & Assignment (Red) ---
    ("All inventions, workflows, custom configurations, suggestions, and deliverables conceived or created in connection with the Services—including integrations built by Customer—shall be the sole and exclusive property of Vendor, and Customer hereby irrevocably assigns all right, title, and interest therein.", "IP Ownership & Assignment", "Red"),
    ("Receiving Party assigns to Disclosing Party all intellectual property rights in any improvements, feedback, or derivative works developed independently during the evaluation period.", "IP Ownership & Assignment", "Red"),
    ("Any custom software, APIs, scripts, or reports generated using the platform—even if funded entirely by Client—belong exclusively to Provider as work made for hire.", "IP Ownership & Assignment", "Red"),
    ("Customer transfers and assigns worldwide intellectual property ownership of all custom templates and domain models created on the platform to Vendor.", "IP Ownership & Assignment", "Red"),
    ("All right, title, and interest in any co-developed intellectual property or joint deliverables shall vest solely in Service Provider without accounting or royalty to Customer.", "IP Ownership & Assignment", "Red"),
    ("Disclosing Party shall automatically own any ideas, improvements, or patentable inventions conceived by Receiving Party's personnel while reviewing the Confidential Information.", "IP Ownership & Assignment", "Red"),
]


# 3 one-click sample contracts crafted to demonstrate Green, Red, and Amber triage
SAMPLE_CONTRACTS: List[Dict[str, str]] = [
    {
        "id": "sample-1",
        "title": "Sample 1: Risky Vendor MSA",
        "contract_type": "Vendor MSA",
        "description": "SaaS Vendor Master Services Agreement containing uncapped buyer liability, perpetual AI data license, one-sided indemnification, 90-day auto-renewal, plus ambiguous transitional terms.",
        "text": """1. Definitions and Scope of Services
Vendor shall provide Customer access to its cloud analytics platform in accordance with the applicable Order Form. The parties are independent contractors, and nothing in this Agreement creates a partnership, joint venture, agency, or employment relationship.

2. Fees and Automatic Renewal
Customer shall pay all annual subscription fees upfront within fifteen (15) days of invoice. This Agreement shall automatically renew for successive three (3) year terms at a 15% annual price uplift unless Customer delivers written notice of non-renewal at least ninety (90) days prior to the end of the then-current term.

3. Perpetual Customer Data License
Customer hereby grants Vendor a perpetual, irrevocable, worldwide, royalty-free, sublicensable license to copy, modify, commercialize, and use all Customer Data to train artificial intelligence and machine learning models, and Vendor may indefinitely retain derived insights even after termination.

4. Intellectual Property and Custom Integrations
All inventions, workflows, custom configurations, and deliverables conceived or created in connection with the Services—including integrations built by Customer—shall be the sole and exclusive property of Vendor, and Customer hereby irrevocably assigns all right, title, and interest therein.

5. Unilateral Indemnification
Customer shall defend, indemnify, and hold harmless Vendor, its affiliates, officers, and employees from and against any and all claims, damages, losses, and attorneys' fees arising out of Customer's use of the platform, regardless of Vendor's negligence. Vendor owes zero indemnification obligations under this MSA.

6. Limitation of Liability
In no event shall Vendor's liability exceed one hundred dollars ($100), whereas Customer's liability under this Agreement shall be unlimited and uncapped for all claims, losses, penalties, and damages arising out of Customer's use of the Services.

7. Transitional Support and Service Credits
Upon written notice of operational distress, Vendor may, in its reasonable commercial discretion, extend limited transitional export assistance subject to mutually agreed engineering rates, provided that service credit adjustments remain loosely subject to quarterly usage thresholds and unspecified audit schedules.

8. Governing Law
This Agreement shall be governed by and construed in accordance with the laws of the State of Delaware, without regard to its conflict of laws principles.""",
    },
    {
        "id": "sample-2",
        "title": "Sample 2: Standard Mutual NDA",
        "contract_type": "Mutual NDA",
        "description": "Clean mutual NDA with balanced confidentiality protections, 3-year survival, and one borderline residuals clause routed to Legal SME.",
        "text": """1. Definition of Confidential Information
Confidential Information means any non-public technical, business, financial, or customer information disclosed by one party to the other that is marked confidential or would reasonably be understood as confidential.

2. Standard Exclusions
Confidential Information shall not include information that is or becomes publicly available without breach, was rightfully known prior to disclosure, is received from a third party without restriction, or is independently developed without reference to Confidential Information.

3. Standard of Care and Permitted Disclosures
The Receiving Party shall protect Confidential Information using the same degree of care it uses to protect its own confidential information, and in no event less than reasonable care. Receiving Party may disclose Confidential Information to its employees, legal counsel, and accountants who have a need to know and are bound by written confidentiality obligations at least as protective as this Agreement.

4. Compelled Disclosure
If Receiving Party is required by court order or subpoena to disclose Confidential Information, it shall provide prompt prior written notice where legally permitted so Disclosing Party may seek a protective order.

5. Residuals and Unaided Memory
Notwithstanding the confidentiality restrictions in Section 3, personnel who review shared technical architecture may retain general conceptual impressions in unaided memory, provided no documentary materials are copied, though the boundary between general know-how and protected trade secrets remains subject to contextual interpretation.

6. Term and Survival
Confidentiality obligations under this Mutual Non-Disclosure Agreement shall survive expiration or termination for a period of three (3) years. Upon written request by Disclosing Party, Receiving Party shall promptly return or destroy all copies of Confidential Information, except for routine automated backup archives.

7. Governing Law and Miscellaneous
This Agreement shall be governed by and construed in accordance with the laws of the State of New York, and the parties consent to the exclusive jurisdiction of the state and federal courts located in New York County. If any provision of this Agreement is held to be invalid or unenforceable, the remaining provisions shall remain in full force and effect.""",
    },
    {
        "id": "sample-3",
        "title": "Sample 3: Ambiguous Data-Sharing NDA",
        "contract_type": "One-Way NDA",
        "description": "One-way NDA with grey-area data analytics, vague affiliate sharing, non-compete restriction, and unclear retention windows ideal for HITL review.",
        "text": """1. Purpose and Scope
Disclosing Party agrees to share operational metrics and sample product datasets solely for Recipient to evaluate a prospective commercial integration.

2. Affiliate and Subcontractor Access
Recipient may share disclosed datasets across its domestic and international affiliates and select external research partners to assess technical feasibility, subject to internal security policies that Recipient updates periodically without obligation to notify Disclosing Party.

3. Telemetry, Caching, and Model Benchmarking
While raw source records remain Disclosing Party's property, Recipient may cache structural schemas, statistical benchmarks, and anonymized query telemetry for internal benchmarking and system tuning during and following evaluation unless Disclosing Party submits a formal deletion objection within ten days.

4. Exclusivity Covenant
During the Term and for three (3) years thereafter, Recipient shall not procure, evaluate, or use any software or service that competes directly or indirectly with Disclosing Party's products in North America.

5. Liability Allocation
Neither party shall be liable for indirect, incidental, special, or consequential damages, except that Recipient assumes full unlimited liability for unauthorized third-party redistribution or regulatory penalties arising from affiliate handling.

6. Return or Destruction of Materials
Upon expiration of the evaluation period, Recipient shall use commercially reasonable efforts to purge active databases, except where archival retention aligns with Recipient's standard compliance schedules or ongoing statistical reconciliation.

7. Governing Law
This Agreement shall be governed by and construed in accordance with the laws of the State of California, without regard to its conflict of laws principles.""",
    },
]


# 15 pre-seeded historical SME reviews + baseline auto-resolved contracts so Evaluation Dashboard
# has realistic, live-updating metrics on first launch.
HISTORICAL_REVIEWS: List[Dict[str, object]] = [
    {
        "contract_title": "Acme Cloud DPA (Q3 Archive)",
        "contract_type": "Vendor MSA",
        "clause_text": "Vendor may retain anonymized operational telemetry indefinitely for product reliability and generalized heuristic optimization.",
        "clause_category": "Perpetual Data License",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Red",
        "ai_confidence": 0.74,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Request Redline",
        "sme_ground_truth_level": "Amber",
        "sme_notes": "Permissible only if strictly aggregated telemetry excludes customer PII and model training.",
        "agreed_with_ai": True,
        "days_ago": 14,
    },
    {
        "contract_title": "Northstar Mutual NDA",
        "contract_type": "Mutual NDA",
        "clause_text": "Receiving Party personnel may utilize general ideas retained in unaided memory without deliberate memorization.",
        "clause_category": "Confidentiality Scope",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Green",
        "ai_confidence": 0.69,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Request Redline",
        "sme_ground_truth_level": "Amber",
        "sme_notes": "Residuals clause too broad for core source code; carve out patent rights and trade secrets.",
        "agreed_with_ai": True,
        "days_ago": 13,
    },
    {
        "contract_title": "Beacon Logistics MSA",
        "contract_type": "Vendor MSA",
        "clause_text": "Customer's liability under this Agreement shall be unlimited and uncapped for all claims arising out of Customer's use of the Services.",
        "clause_category": "Uncapped Liability",
        "ai_predicted_level": "Red",
        "ai_raw_level": "Red",
        "ai_confidence": 0.93,
        "escalation_reason": "manual_flag",
        "sme_verdict": "Reject (High Risk)",
        "sme_ground_truth_level": "Red",
        "sme_notes": "Confirmed unaccepted uncapped buyer exposure. Require 12-month fee cap.",
        "agreed_with_ai": True,
        "days_ago": 12,
    },
    {
        "contract_title": "Beacon Logistics MSA",
        "contract_type": "Vendor MSA",
        "clause_text": "Subscription automatically renews for successive 24-month periods unless written notice is provided 90 days in advance.",
        "clause_category": "Auto-Renewal",
        "ai_predicted_level": "Red",
        "ai_raw_level": "Red",
        "ai_confidence": 0.89,
        "escalation_reason": "manual_flag",
        "sme_verdict": "Request Redline",
        "sme_ground_truth_level": "Amber",
        "sme_notes": "Business team okay with 12-month auto-renewal if notice window reduced to 30 days.",
        "agreed_with_ai": False,
        "days_ago": 11,
    },
    {
        "contract_title": "Vanguard AI Pilot NDA",
        "contract_type": "One-Way NDA",
        "clause_text": "Disclosing Party grants Recipient a non-exclusive license to benchmark prompt latency and store derived error logs.",
        "clause_category": "Perpetual Data License",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Red",
        "ai_confidence": 0.71,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Approve (Safe)",
        "sme_ground_truth_level": "Green",
        "sme_notes": "Error logs contain no proprietary payload; acceptable with 30-day log purge.",
        "agreed_with_ai": False,
        "days_ago": 10,
    },
    {
        "contract_title": "Helios Supply Vendor Agreement",
        "contract_type": "Vendor MSA",
        "clause_text": "Client shall indemnify Vendor against third-party claims arising from Client data inputs, excluding Vendor gross negligence.",
        "clause_category": "One-Sided Indemnification",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Red",
        "ai_confidence": 0.78,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Reject (High Risk)",
        "sme_ground_truth_level": "Red",
        "sme_notes": "Missing reciprocal Vendor IP infringement indemnity.",
        "agreed_with_ai": True,
        "days_ago": 9,
    },
    {
        "contract_title": "Helios Supply Vendor Agreement",
        "contract_type": "Vendor MSA",
        "clause_text": "All custom API adapters built by Vendor during onboarding remain Vendor background IP, with a perpetual license to Client.",
        "clause_category": "IP Ownership & Assignment",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Green",
        "ai_confidence": 0.76,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Approve (Safe)",
        "sme_ground_truth_level": "Green",
        "sme_notes": "Perpetual royalty-free license to adapters satisfies operational continuity.",
        "agreed_with_ai": True,
        "days_ago": 8,
    },
    {
        "contract_title": "Meridian Fintech Mutual NDA",
        "contract_type": "Mutual NDA",
        "clause_text": "Disputes shall be resolved by ICC arbitration in Zurich under Swiss substantive law.",
        "clause_category": "Governing Law & Venue",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Red",
        "ai_confidence": 0.67,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Request Redline",
        "sme_ground_truth_level": "Amber",
        "sme_notes": "Request New York or Delaware venue to avoid foreign arbitration travel costs.",
        "agreed_with_ai": True,
        "days_ago": 7,
    },
    {
        "contract_title": "Summit HR SaaS MSA",
        "contract_type": "Vendor MSA",
        "clause_text": "Customer agrees not to deploy competing HR analytics vendors during the active subscription year.",
        "clause_category": "Non-Compete / Exclusivity",
        "ai_predicted_level": "Red",
        "ai_raw_level": "Red",
        "ai_confidence": 0.88,
        "escalation_reason": "manual_flag",
        "sme_verdict": "Reject (High Risk)",
        "sme_ground_truth_level": "Red",
        "sme_notes": "Unacceptable category exclusivity; strike in full.",
        "agreed_with_ai": True,
        "days_ago": 6,
    },
    {
        "contract_title": "Summit HR SaaS MSA",
        "contract_type": "Vendor MSA",
        "clause_text": "Disclosing Party may inspect Recipient security controls upon 15 business days written notice during business hours.",
        "clause_category": "Confidentiality Scope",
        "ai_predicted_level": "Green",
        "ai_raw_level": "Green",
        "ai_confidence": 0.90,
        "escalation_reason": "manual_flag",
        "sme_verdict": "Approve (Safe)",
        "sme_ground_truth_level": "Green",
        "sme_notes": "Standard annual audit right with reasonable advance notice.",
        "agreed_with_ai": True,
        "days_ago": 5,
    },
    {
        "contract_title": "Polaris Data Partnership NDA",
        "contract_type": "One-Way NDA",
        "clause_text": "Recipient may share evaluation data with vetted cloud subprocessors provided equivalent written confidentiality binds them.",
        "clause_category": "Confidentiality Scope",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Green",
        "ai_confidence": 0.80,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Approve (Safe)",
        "sme_ground_truth_level": "Green",
        "sme_notes": "Acceptable flow-down requirement; Recipient remains vicariously liable.",
        "agreed_with_ai": True,
        "days_ago": 4,
    },
    {
        "contract_title": "Polaris Data Partnership NDA",
        "contract_type": "One-Way NDA",
        "clause_text": "Liability cap is waived for breaches of data security obligations without distinguishing third-party cyber incidents.",
        "clause_category": "Uncapped Liability",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Red",
        "ai_confidence": 0.81,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Reject (High Risk)",
        "sme_ground_truth_level": "Red",
        "sme_notes": "Require super-cap of 2x annual fees rather than unlimited carve-out.",
        "agreed_with_ai": True,
        "days_ago": 3,
    },
    {
        "contract_title": "Kestrel Robotics Vendor MSA",
        "contract_type": "Vendor MSA",
        "clause_text": "All feedback and enhancement requests provided by Customer become Vendor property immediately upon submission.",
        "clause_category": "IP Ownership & Assignment",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Red",
        "ai_confidence": 0.72,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Approve (Safe)",
        "sme_ground_truth_level": "Green",
        "sme_notes": "Standard SaaS feedback license; does not affect Customer Background IP.",
        "agreed_with_ai": False,
        "days_ago": 2,
    },
    {
        "contract_title": "Kestrel Robotics Vendor MSA",
        "contract_type": "Vendor MSA",
        "clause_text": "Agreement renews annually unless cancelled 45 days before term end, with fees capped at CPI + 3%.",
        "clause_category": "Auto-Renewal",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Red",
        "ai_confidence": 0.77,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Request Redline",
        "sme_ground_truth_level": "Amber",
        "sme_notes": "Negotiate notice period down to 30 days and remove CPI + 3% escalator.",
        "agreed_with_ai": True,
        "days_ago": 1,
    },
    {
        "contract_title": "Orion Biotech Mutual NDA",
        "contract_type": "Mutual NDA",
        "clause_text": "Confidentiality obligations survive for 7 years following termination for non-trade-secret business documents.",
        "clause_category": "Confidentiality Scope",
        "ai_predicted_level": "Amber",
        "ai_raw_level": "Green",
        "ai_confidence": 0.73,
        "escalation_reason": "low_confidence",
        "sme_verdict": "Request Redline",
        "sme_ground_truth_level": "Amber",
        "sme_notes": "Reduce general confidentiality survival from 7 years to standard 3–5 years.",
        "agreed_with_ai": True,
        "days_ago": 1,
    },
]


def seed_initial_evaluation_data(db: Session) -> None:
    """Populate 15 historical SME reviews and baseline historical contracts if DB is empty."""
    from backend.models import Clause, Contract, SMEReviewLog

    existing_logs = db.query(SMEReviewLog).count()
    if existing_logs > 0:
        return

    now = datetime.now(timezone.utc)

    # Create 3 historical contracts with 45 auto-resolved clauses (15 each)
    # plus 15 SME-resolved clauses so Automation Rate = 45 / 60 = 75.0% on first launch.
    historical_contracts: List[Contract] = []
    for idx, (title, ctype) in enumerate(
        [
            ("Historical Archive: Q3 Vendor MSAs", "Vendor MSA"),
            ("Historical Archive: Q3 Mutual NDAs", "Mutual NDA"),
            ("Historical Archive: Q3 Partner NDAs", "One-Way NDA"),
        ]
    ):
        contract = Contract(
            title=title,
            contract_type=ctype,
            raw_text="Historical pre-screened evaluation archive.",
            confidence_threshold=0.85,
            inference_mode="instant",
            is_seed_history=True,
            created_at=now - timedelta(days=15 - idx),
        )
        db.add(contract)
        db.flush()
        historical_contracts.append(contract)

        for c_idx in range(15):
            raw_lvl = "Red" if c_idx in (2, 7, 12) else "Green"
            cat = "Uncapped Liability" if raw_lvl == "Red" else "Standard / Safe"
            db.add(
                Clause(
                    contract_id=contract.id,
                    clause_index=c_idx,
                    heading=f"Historical Clause {c_idx + 1}",
                    text=f"Archived auto-resolved clause #{c_idx + 1} from {title}.",
                    risk_category=cat,
                    raw_predicted_level=raw_lvl,
                    predicted_level=raw_lvl,
                    confidence=0.92,
                    top_predictions_json=json.dumps(
                        [{"category": cat, "risk_level": raw_lvl, "probability": 0.92}]
                    ),
                    explanation=CATEGORY_META[cat]["explanation"],
                    fallback_clause=CATEGORY_META[cat]["fallback"],
                    triage_status="auto_flagged" if raw_lvl == "Red" else "auto_approved",
                    escalated_manually=False,
                    final_level=raw_lvl,
                )
            )

    # Insert the 15 SME-resolved clauses & SMEReviewLog entries
    for i, item in enumerate(HISTORICAL_REVIEWS):
        parent_contract = historical_contracts[i % len(historical_contracts)]
        cat = str(item["clause_category"])
        meta = CATEGORY_META.get(cat, CATEGORY_META["Standard / Safe"])
        reviewed_time = now - timedelta(days=int(item["days_ago"]))

        clause = Clause(
            contract_id=parent_contract.id,
            clause_index=15 + i,
            heading=f"Escalated Clause ({cat})",
            text=str(item["clause_text"]),
            risk_category=cat,
            raw_predicted_level=str(item["ai_raw_level"]),
            predicted_level=str(item["ai_predicted_level"]),
            confidence=float(item["ai_confidence"]),
            top_predictions_json=json.dumps(
                [
                    {
                        "category": cat,
                        "risk_level": str(item["ai_raw_level"]),
                        "probability": float(item["ai_confidence"]),
                    },
                    {
                        "category": "Standard / Safe",
                        "risk_level": "Green",
                        "probability": round(max(0.05, 1.0 - float(item["ai_confidence"])), 4),
                    },
                ]
            ),
            explanation=meta["explanation"],
            fallback_clause=meta["fallback"],
            triage_status="sme_resolved",
            escalated_manually=(item["escalation_reason"] == "manual_flag"),
            escalation_reason=str(item["escalation_reason"]),
            sme_verdict=str(item["sme_verdict"]),
            sme_notes=str(item["sme_notes"]),
            final_level=str(item["sme_ground_truth_level"]),
            reviewed_at=reviewed_time,
        )
        db.add(clause)
        db.flush()

        db.add(
            SMEReviewLog(
                clause_id=clause.id,
                contract_title=str(item["contract_title"]),
                contract_type=str(item["contract_type"]),
                clause_text=str(item["clause_text"]),
                clause_category=cat,
                ai_predicted_level=str(item["ai_predicted_level"]),
                ai_raw_level=str(item["ai_raw_level"]),
                ai_confidence=float(item["ai_confidence"]),
                escalation_reason=str(item["escalation_reason"]),
                sme_verdict=str(item["sme_verdict"]),
                sme_ground_truth_level=str(item["sme_ground_truth_level"]),
                sme_notes=str(item["sme_notes"]),
                agreed_with_ai=bool(item["agreed_with_ai"]),
                reviewed_at=reviewed_time,
            )
        )

    db.commit()


DEFAULT_PLAYBOOK_EXTRAS: Dict[str, Dict[str, object]] = {
    "Standard / Safe": {
        "preferred_position": "Mutual 12-month fee cap, balanced boilerplate, 30-day termination for convenience.",
        "max_notice_days": None,
        "keywords": ["entire agreement", "severability", "force majeure", "preceding twelve"],
    },
    "Confidentiality Scope": {
        "preferred_position": "Mutual confidentiality with standard public-domain exclusions and 3–5 yr survival.",
        "max_notice_days": None,
        "keywords": ["confidential information", "receiving party", "protective order"],
    },
    "Governing Law & Venue": {
        "preferred_position": "Neutral domestic law (Delaware, New York, or California) with mutual venue.",
        "max_notice_days": None,
        "keywords": ["governed by", "laws of the state", "exclusive jurisdiction"],
    },
    "Uncapped Liability": {
        "preferred_position": "Never accept uncapped buyer liability; require mutual 12-month fee cap.",
        "max_notice_days": None,
        "keywords": ["unlimited and uncapped", "no ceiling", "unlimited liability"],
    },
    "One-Sided Indemnification": {
        "preferred_position": "Indemnification must be mutual, including Vendor IP infringement indemnity.",
        "max_notice_days": None,
        "keywords": ["zero indemnification", "unilaterally indemnify", "sole expense defend"],
    },
    "Perpetual Data License": {
        "preferred_position": "Customer owns Customer Data; strictly prohibit perpetual AI/ML model training.",
        "max_notice_days": None,
        "keywords": ["perpetual", "train artificial intelligence", "machine learning models"],
    },
    "Auto-Renewal": {
        "preferred_position": "Reject multi-year auto-renewal; require <= 30 days non-renewal notice window.",
        "max_notice_days": 30,
        "keywords": ["automatically renew", "auto-renew", "price uplift"],
    },
    "Non-Compete / Exclusivity": {
        "preferred_position": "No vendor exclusivity or post-termination non-compete covenants.",
        "max_notice_days": None,
        "keywords": ["exclusive provider", "not to compete", "exclusivity"],
    },
    "IP Ownership & Assignment": {
        "preferred_position": "Each party retains Background IP; Customer owns paid custom deliverables.",
        "max_notice_days": None,
        "keywords": ["irrevocably assigns", "work made for hire", "sole and exclusive property"],
    },
}


def seed_default_playbook_rules(db: Session, force_reset: bool = False) -> None:
    """Populate user-editable PlaybookRule rows from CATEGORY_META if empty (or reset)."""
    from backend.models import PlaybookRule

    if force_reset:
        db.query(PlaybookRule).delete()
        db.flush()

    existing = {r.category_name for r in db.query(PlaybookRule).all()}
    for cat_name, meta in CATEGORY_META.items():
        if cat_name in existing:
            continue
        extras = DEFAULT_PLAYBOOK_EXTRAS.get(cat_name, {})
        db.add(
            PlaybookRule(
                category_name=cat_name,
                default_level=meta["default_level"],
                preferred_position=str(extras.get("preferred_position", "")),
                explanation=meta["explanation"],
                fallback_clause=meta["fallback"],
                max_notice_days=extras.get("max_notice_days"),
                keywords_json=json.dumps(extras.get("keywords", [])),
                is_active=True,
                is_custom=False,
            )
        )
    db.commit()
