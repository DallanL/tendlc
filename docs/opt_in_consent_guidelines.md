# 10DLC Opt-In & Consent Workflow Standards

## Objective
Evaluate the visual proof of opt-in (screenshots, web forms, paper forms) to ensure the consumer is providing clear, explicit, and informed consent to receive SMS messages, compliant with the TCPA, CTIA Messaging Principles, and carrier (TCR/CSP vetting) requirements.

## Verification Criteria

### 1. Clear Call-to-Action (CTA)
* The consumer must know exactly what they are signing up for. The form must clearly state that providing a phone number means opting into SMS messages.
* **Brand Name:** The consent language must name the brand that will send the messages.
* **Message Types:** The consent language must describe the kind of messages the consumer will receive (e.g., "appointment reminders and account notifications", "promotional offers").

### 2. Brand-Specific Consent / No Shared Consent (CRITICAL)
*Note: The FCC's 2023 "one-to-one consent" rule was vacated by the Eleventh Circuit in January 2025 and never took effect. This requirement is enforced by CTIA guidelines and carrier campaign vetting, not by that FCC rule.*
* Consent must be explicitly granted to the **specific brand** registering the campaign.
* **Prohibited:** "Partner" or "Network" consent (e.g., "I agree to receive messages from [Brand] and its marketing partners"). Consent cannot be transferred, sold, or shared with third parties, and lead-generation/affiliate consent collection is not accepted by carriers.

### 3. Mandatory Disclosures
The visual proof MUST contain the following disclaimers clearly visible near the phone number input or submit button:
* **Rate Disclaimer:** "Message and data rates may apply."
* **Frequency Disclaimer:** "Message frequency varies" OR a specific frequency (e.g., "Max 4 msgs/mo").
* **Support/Opt-Out Instructions:** "Reply HELP for help, STOP to cancel."
* **Links:** Must include visible links to the brand's Privacy Policy and Terms of Service.

### 3a. Method-Specific Requirements
The CTA / Message Flow must give reviewers what they need to verify the opt-in method used:
* **Website form:** A direct link to the page with the form (a homepage link alone is rejected), with the disclosure next to the consent checkbox. If the site has a phone field that is NOT used for SMS opt-in, the field needs its own disclosure (e.g., "If you provide your phone number, you are consenting to receive voice calls only, not SMS") and the CTA must say the website does not collect SMS opt-in.
* **Keyword (text START to a number):** Explain how consumers learn the keyword: a link to the page advertising it, or a screenshot of the ad. The disclosure must appear where the keyword is advertised.
* **Point of sale / in person:** For verbal opt-in, include the exact script staff read (brand, message types, frequency, rates, HELP/STOP, and that the number will not be shared for marketing) and how the Privacy Policy and Terms links are given to the consumer. For electronic forms, a screenshot and/or link.
* **IVR / phone:** The phone number and the menu option(s) that opt the caller in.
* **Consumer-initiated (customer texts first):** Describe where the number is published and the disclosure shown there (e.g., "By texting us, you agree to receive conversational messages from [Brand Name]…").

### 3b. Marketing Requires Double Opt-In (Sangoma)
For the MARKETING use case, a single opt-in (especially verbal) is not sufficient. Before any marketing message, the consumer must confirm by replying to a confirmation text, e.g.: "[Brand Name]: You recently agreed to receive marketing texts from us. Reply YES to confirm, or STOP to opt out. Msg & data rates may apply." The CTA must state that double opt-in is used and include the confirmation text.

### 4. Opt-In Mechanics
* **No Pre-Checked Boxes:** If a checkbox is used to gather SMS consent, it MUST be un-checked by default. The consumer must actively click it.
* **No Forced Opt-In:** The SMS consent checkbox must be optional: the form must be submittable without it. A form that requires the phone number together with a required consent checkbox is rejected as forced opt-in.
* **Donations:** If messages will ask for donations, the disclosure must say so.
* **Non-Condition of Purchase:** Consent to receive promotional SMS cannot be a mandatory condition for purchasing a good or service.
* **Verbal Opt-In:** If consent is collected verbally (e.g., over the phone or in person), it must be supplemented by a non-verbal, documentable opt-in method (e.g., a web form or a confirming keyword text).
* **Age-Gated Content:** If the campaign sends age-restricted content (e.g., alcohol), the opt-in flow must include a real age-verification step (e.g., date-of-birth entry) before consent is accepted. A self-declared "I am 21+" checkbox alone is generally not sufficient.

### 5. CTA Text vs. Visual Proof Consistency
* **Cross-Reference:** The visual proof (screenshot) MUST logically match the steps described in the user's "Call-to-Action / Message Flow" text.
* **Live Page Match:** Reviewers open the opt-in URL in the CTA and judge the disclosure shown there, not the text quoted in the CTA. If the live form shows different consent language (e.g., a parent company's or carrier's standard consent text without HELP/STOP/frequency), the campaign is rejected. Disclosures that appear only in a confirmation message sent after opt-in do not count.
* *Example:* If the user's CTA text says "User fills out the Contact Us form on our website," but the uploaded screenshot is a picture of a paper sign-in sheet on a clipboard, this is a mismatch.
* *Rejection Protocol:* If the visual proof does not match the described CTA flow, mark as `FAILED` and state: "The uploaded opt-in proof does not match the process described in your Call-to-Action/Message Flow. Please ensure the screenshot reflects the exact form described."

## Rejection Protocol
If any standard is not met, mark the evaluation as `FAILED` and return specific remediation steps:
* *Missing Disclosures:* "Update the opt-in form to include the mandatory disclosure: 'By checking this box, you agree to receive [message types] text messages from [Brand Name]. Message and data rates may apply. Message frequency varies. Reply HELP for help, STOP to cancel.'"
* *Pre-checked box:* "Ensure the SMS consent checkbox is blank/un-checked by default. Consumers must actively opt-in."
* *Missing Links:* "Add clear links to your Terms of Service and Privacy Policy near the opt-in submission button."
* *Third-Party Consent:* "Remove language opting users in to 'partners' or 'affiliates'. Consent must be granted to your brand only and cannot be shared with third parties."
* *Missing Message Types:* "Update the consent language to describe what kind of messages subscribers will receive (e.g., appointment reminders, order updates, promotions)."
* *Forced Opt-In:* "Make the SMS consent checkbox optional so the form can be submitted without agreeing to texts."
* *No Direct Form Link:* "Link directly to the page with the opt-in form, not just the homepage."
