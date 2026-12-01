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

### 4. Opt-In Mechanics
* **No Pre-Checked Boxes:** If a checkbox is used to gather SMS consent, it MUST be un-checked by default. The consumer must actively click it.
* **Non-Condition of Purchase:** Consent to receive promotional SMS cannot be a mandatory condition for purchasing a good or service.
* **Verbal Opt-In:** If consent is collected verbally (e.g., over the phone or in person), it must be supplemented by a non-verbal, documentable opt-in method (e.g., a web form or a confirming keyword text).
* **Age-Gated Content:** If the campaign sends age-restricted content (e.g., alcohol), the opt-in flow must include a real age-verification step (e.g., date-of-birth entry) before consent is accepted. A self-declared "I am 21+" checkbox alone is generally not sufficient.

### 5. CTA Text vs. Visual Proof Consistency
* **Cross-Reference:** The visual proof (screenshot) MUST logically match the steps described in the user's "Call-to-Action / Message Flow" text.
* *Example:* If the user's CTA text says "User fills out the Contact Us form on our website," but the uploaded screenshot is a picture of a paper sign-in sheet on a clipboard, this is a mismatch.
* *Rejection Protocol:* If the visual proof does not match the described CTA flow, mark as `FAILED` and state: "The uploaded opt-in proof does not match the process described in your Call-to-Action/Message Flow. Please ensure the screenshot reflects the exact form described."

## Rejection Protocol
If any standard is not met, mark the evaluation as `FAILED` and return specific remediation steps:
* *Missing Disclosures:* "Update the opt-in form to include the mandatory disclosure: 'By checking this box, you agree to receive [message types] text messages from [Brand Name]. Message and data rates may apply. Message frequency varies. Reply HELP for help, STOP to cancel.'"
* *Pre-checked box:* "Ensure the SMS consent checkbox is blank/un-checked by default. Consumers must actively opt-in."
* *Missing Links:* "Add clear links to your Terms of Service and Privacy Policy near the opt-in submission button."
* *Third-Party Consent:* "Remove language opting users in to 'partners' or 'affiliates'. Consent must be granted to your brand only and cannot be shared with third parties."
* *Missing Message Types:* "Update the consent language to describe what kind of messages subscribers will receive (e.g., appointment reminders, order updates, promotions)."
