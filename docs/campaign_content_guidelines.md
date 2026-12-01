# 10DLC Campaign Content & Use Case Standards

## Objective
Evaluate the proposed campaign use case and sample messages to ensure alignment, proper formatting, and compliance with CTIA guidelines and prohibited content (SHAFT) rules.

## Verification Criteria

### 1. Use Case Alignment
* The sample messages must directly reflect the declared Use Case (e.g., 2FA, Customer Care, Marketing).
* *Example Mismatch:* A "Customer Care" use case cannot contain sample messages offering "20% off your next purchase."
* **One Sample Per Use Case:** Every selected use case MUST be showcased by at least one sample message. A campaign with 3 selected use cases (registered as Mixed / Low Volume Mixed) needs at least 3 samples, one demonstrating each use case. Opt-in, opt-out, and HELP responses do not count as samples.
* **Sample Count:** At least 2 sample messages are always required, and TCR accepts at most 5. If more than 5 use cases are selected, some samples must showcase more than one use case — and the campaign should be reviewed to confirm every use case is genuinely needed.
* **No Uncovered Content:** Samples must not contain content from a use case that was not selected (e.g., promotional offers require the Marketing use case).

### 2. Message Formatting (The "Linter" Rules)
Every set of sample messages must demonstrate the following compliance markers:
* **Brand Identification:** At least one sample message (usually the initial one) MUST clearly identify the brand sending the message (e.g., "Hi from [Brand Name]").
* **Opt-Out Language:** At least one sample message MUST include clear opt-out instructions (e.g., "Reply STOP to cancel", "Txt STOP to opt-out").
* **Opt-Out Handling:** The program must honor the standard opt-out keywords STOP, QUIT, END, REVOKE, OPT OUT, CANCEL, and UNSUBSCRIBE (and other clear opt-out requests), and process them within 10 business days. Under FCC order 26-67 (effective November 25, 2026), a sender may designate one exclusive opt-out method (such as replying STOP), but only if that method is clearly disclosed in every message.
* **Help Language (Optional but Recommended):** "Reply HELP for info".

### 3. Prohibited & Restricted Content (SHAFT-C & High-Risk)
**Prohibited** — messages MUST NOT contain or imply any of the following:
* **Sex & Hate:** Sexual/adult content and hate speech.
* **Tobacco & Vaping:** Tobacco, e-cigarette, and vape products.
* **Firearms:** Firearms, ammunition, and weapons sales (carriers treat this as prohibited on 10DLC; narrow exceptions are at the carrier's discretion).
* **C.B.D. & Cannabis:** Federally illegal substances, including CBD, marijuana, delta-8, and kratom, regardless of state laws.
* **High-Risk Financial:** Payday loans, short-term high-interest loans, third-party loan offers (including third-party auto, mortgage, and student loans), debt consolidation/reduction/forgiveness, credit repair, third-party debt collection, "get rich quick" schemes, and cryptocurrency.
* **Deceptive Marketing:** Lead generation sharing, affiliate marketing, phishing, or multi-level marketing (MLM).

**Restricted (allowed with the correct attribute and additional vetting)**:
* **Alcohol:** Allowed only when "Age-Gated Content" is marked `Yes` and the opt-in flow includes a real age-verification step.
* **First-Party Lending:** A lender messaging about its own loan products (e.g., a bank or credit union offering its own auto or mortgage loans) is allowed when "Direct Lending" is marked `Yes`.
* **First-Party Debt Collection:** The business that is directly owed the debt may send payment reminders and account notices.

### 4. Campaign Description Validation
* The "Campaign Description" must clearly explain the overall purpose of the campaign and who the target audience is.
* *Example of Good:* "This campaign is used to send appointment reminders and follow-up customer care messages to existing clients."
* *Rejection Protocol:* If the description is vague (e.g., "sending messages to customers"), mark as `FAILED` and prompt the user to add specific details about *what* the messages are and *who* receives them.

### 5. Call-to-Action (CTA) / Message Flow (CRITICAL)
The TCR and Sangoma strictly require the CTA field to be a **step-by-step instructional path** that a manual reviewer can follow to find the opt-in mechanism. It cannot be vague.
* **Format Check:** The AI must ensure the text explicitly lists the steps taken to opt-in.
* *Example of Good:* "1. User browses to our website at [URL]. 2. User clicks 'Contact Us'. 3. User fills out the form and checks the SMS consent box. 4. User submits the form."
* *Example of Bad:* "Users go to our website and sign up." (This will trigger an Error 806 rejection).
* *Rejection Protocol:* If the steps are ambiguous or missing the specific website location, mark as `FAILED` and instruct the user to write a step-by-step path detailing exactly how a consumer opts in.

### 6. Content Attribute Cross-Checking
The AI must cross-reference the selected "Campaign and Content Attributes" (Yes/No toggles) with the provided Sample Messages.
* **Embedded Links:** If "Embedded Link" is marked `Yes`, at least one sample message MUST contain a link. If a sample message contains a link, this MUST be marked `Yes`. Public URL shorteners (like bit.ly) are strictly forbidden.
* **Embedded Phone Number:** If marked `Yes`, a phone number must be in the samples. If in the samples, it must be marked `Yes`.
* **Affiliate Marketing:** If marked `Yes`, reject. Carriers do not accept affiliate marketing or lead-generation campaigns.
* **Direct Lending & Age-Gated Content:** These are allowed and MUST NOT by themselves cause a rejection. Instead, verify consistency:
  * If "Direct Lending" is `Yes`, the content must be the brand's own (first-party) lending products. Reject if the samples show third-party loan offers or prohibited high-risk financial content.
  * If "Age-Gated Content" is `Yes`, the CTA/opt-in flow should describe an age-verification step. Reject if the content is in a prohibited category (tobacco/vape, cannabis/CBD, firearms) — age gating does not make those allowed.
  * If the samples contain lending or age-restricted content but the matching toggle is `No`, reject and instruct the user to mark the attribute `Yes`.

## Rejection Protocol
If any standard is not met, mark the evaluation as `FAILED` and return specific remediation steps:
* *Missing Brand Name:* "Update sample messages to clearly identify your brand (e.g., include 'from [Your Brand]')."
* *Use Case Without Sample:* "Add a sample message that showcases the [Use Case] use case, or deselect it if the campaign will not send that type of message."
* *Missing Opt-Out:* "Add mandatory opt-out language (e.g., 'Reply STOP to cancel') to the sample messages."
* *SHAFT Violation:* "Remove all references to [Violating Content]. This category is strictly prohibited on 10DLC networks."
