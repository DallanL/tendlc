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

### 2a. Know Your Customer & Online Presence
* **The Brand Is the Sender:** The brand name, EIN, and company details must be those of the business sending the messages: not the texting software, a reseller, or another brand under a corporate umbrella.
* **List Every Online Presence:** Provide every website and social media page the brand uses. Reviewers search for the brand; an unlisted website, or prohibited (SHAFT-C) content on any of the brand's sites, gets the campaign rejected.
* **No Website:** Provide another online presence (e.g., a social media page or business listing), and supply the Privacy Policy and Terms as documents if they are not online.

### 3. Privacy Policy & Terms of Service (CRITICAL)
* **Presence:** The website must have a publicly accessible Privacy Policy and Terms of Service (ToS).
* **Data Sharing Clause:** The Privacy Policy MUST explicitly state that mobile information will not be shared with (or sold to) third parties for marketing/promotional purposes. Mentioning affiliates as well ("third parties/affiliates") is recommended; if affiliates are not mentioned, suggest adding them, but this alone is NOT grounds for rejection.
* **Opt-In Data Exclusion:** The Privacy Policy MUST state that text messaging originator opt-in data and consent will not be shared with any third parties (for any purpose). An exception for aggregators and providers of the text messaging service is acceptable. Standard wording: "All the above categories exclude text messaging originator opt-in data and consent; this information will not be shared with any third parties."
* **Opt-Out Rights:** The Privacy Policy must acknowledge the consumer's right to opt out of text messages and explain how (e.g., "you can opt out at any time by texting STOP, QUIT, END, CANCEL, or UNSUBSCRIBE").
* **Wording:** Any clause that conveys the same meaning as the standard wording (minor wording differences, "shared with or sold to", "except aggregators and providers of text message services") satisfies the requirement. Do not recommend rewording a compliant, correctly placed clause.
* **Placement — Must Be Easy to Find and Policy-Wide (CRITICAL):** Carrier reviewers skim for the SMS clauses and reject policies where they are hard to find or scoped to part of the policy (TCR rejection code 7103, "Invalid Privacy Policy… does not mention that mobile opt-in will not be shared, and appears to allow for the sharing of data with other companies"). A dedicated, clearly headed "SMS / Text Messaging" section is the standard that reliably passes.
  * Clauses that appear ONLY inside a jurisdiction-specific section (e.g., "California Privacy Rights", CCPA disclosures, a state-law table) are read by reviewers as applying only to that jurisdiction → Rejected.
  * A sentence buried at the end of a long sharing section or after disclosure tables, with no SMS / text messaging heading anywhere in the policy, is easily missed by reviewers. This is acceptable only when the policy has no broad sharing language (next bullet).
* **Broad Sharing Requires a Dedicated SMS Section (CRITICAL):** If the policy permits sharing personal information with marketing/advertising companies, affiliates, agents/brokers, data aggregators, "partners", or other companies, the SMS exclusion MUST appear under its own clearly labeled SMS / Text Messaging heading so a reviewer can see it overrides that sharing → Rejected otherwise, even if an equivalent sentence exists elsewhere.
* **Prohibited Language:** If the policy contains phrases like "we sell your data," "we share your phone number with our partners for marketing," or has a general data-sharing clause without a policy-wide SMS opt-in data exclusion, it is non-compliant.
* **Brand's Own Policy:** The Privacy Policy should belong to the brand being registered: it should name the brand (legal name or DBA) and ideally be hosted on the brand's website. A parent company's, franchisor's, or insurance carrier's corporate policy that does not name the brand is a common reason for reviewer rejection — flag it and recommend the brand publish its own policy with a dedicated SMS section.

### 4. SMS Terms & Conditions
The Terms & Conditions (a standalone SMS terms page/PDF, or an SMS section within the general Terms of Service) must describe the messaging program.
**Required:**
* **Brand's Own Terms:** The terms must cover the registering brand's program and name the brand. A parent company's, franchisor's or insurance carrier's texting terms that never mention the brand are rejected.
* **Program / Brand:** Names the brand (or program) sending the messages.
* **Message Types:** Describes what kind of messages subscribers will receive.
* **Frequency:** "Message frequency varies" or a specific frequency.
* **Rates:** "Message and data rates may apply."
* **Opt-Out:** An explicit keyword instruction for this program (e.g., "Reply STOP to cancel"). "Follow the opt-out instructions provided by that program" is not enough.
* **Help / Support:** An explicit keyword instruction for this program (e.g., "Reply HELP for help"), plus a support contact if available. A support link alone, or HELP instructions listed only for other programs or short codes, is not enough. Reviewers reject with "Terms & Conditions do not contain HELP instructions".

**Recommended (suggest if missing, but NOT grounds for rejection):**
* **Carrier Liability:** "Carriers are not liable for delayed or undelivered messages."
* **Privacy Policy Reference:** A link or reference to the brand's Privacy Policy.
* **Full Opt-Out Keywords:** Honoring STOP, QUIT, END, REVOKE, OPT OUT, CANCEL, and UNSUBSCRIBE.

## Rejection Protocol
If any standard is not met, mark the evaluation as `FAILED` and return specific remediation steps:
* *PO Box found:* "Replace the PO Box with a valid physical business address."
* *Website dead:* "Provide a live, functioning website URL that represents the brand."
* *SMS Terms missing elements:* "Add an SMS terms section that names your brand, describes the messages, states message frequency and that message and data rates may apply, and explains how to reply STOP to opt out and HELP for help."
* *SMS clauses buried or state-specific:* "Move the SMS clauses into a dedicated, clearly headed 'SMS / Text Messaging' section of the Privacy Policy so reviewers can find them and they clearly apply to the entire policy, including the sharing described elsewhere."
* *Privacy Policy non-compliant:* "Update the website's Privacy Policy to state: 'Mobile information will not be shared with third parties or affiliates for marketing or promotional purposes. All the above categories exclude text messaging originator opt-in data and consent; this information will not be shared with any third parties.'"
