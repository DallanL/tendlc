# 10DLC Brand & Identity Verification Standards

## Objective
Evaluate the brand's legal identity and web presence against The Campaign Registry (TCR) and CTIA standards. You must determine if the brand is legitimate, verifiable, and maintains compliant data privacy practices.

## Verification Criteria

### 1. Legal Identity
* **Legal Name & Tax ID (EIN):** The provided business name must exactly match the legal entity associated with the Tax ID/EIN. DBAs (Doing Business As) are acceptable only if explicitly mapped to the legal entity.
* **Address:** Must be a valid physical address. PO Boxes are strictly prohibited and will result in automatic rejection.

### 2. Web Presence
* **Website Status:** The provided website URL must resolve to a live, functioning website. Parked domains or "Under Construction" pages are invalid.
* **Relevance:** The website content must logically align with the brand's stated industry and the proposed messaging use case.

### 3. Privacy Policy & Terms of Service (CRITICAL)
* **Presence:** The website must have a publicly accessible Privacy Policy and Terms of Service (ToS).
* **Data Sharing Clause:** The Privacy Policy MUST explicitly state that mobile information will not be shared with third parties/affiliates for marketing/promotional purposes.
* **Opt-In Data Exclusion:** The Privacy Policy MUST state that text messaging originator opt-in data and consent will not be shared with any third parties (for any purpose). An exception for aggregators and providers of the text messaging service is acceptable. Standard wording: "All the above categories exclude text messaging originator opt-in data and consent; this information will not be shared with any third parties."
* **Prohibited Language:** If the policy contains phrases like "we sell your data," "we share your phone number with our partners for marketing," or has a general data-sharing clause without an SMS opt-in data exclusion, it is non-compliant.

## Rejection Protocol
If any standard is not met, mark the evaluation as `FAILED` and return specific remediation steps:
* *PO Box found:* "Replace the PO Box with a valid physical business address."
* *Website dead:* "Provide a live, functioning website URL that represents the brand."
* *Privacy Policy non-compliant:* "Update the website's Privacy Policy to state: 'Mobile information will not be shared with third parties or affiliates for marketing or promotional purposes. All the above categories exclude text messaging originator opt-in data and consent; this information will not be shared with any third parties.'"
