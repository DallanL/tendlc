_POLICY_OUTPUT_RULES = """
CRITICAL INSTRUCTION for "recommended_changes":
- Each recommendation must follow the format: "[Original Text From Document] => [New Compliant Text]".
- The "[Original Text From Document]" MUST be a verbatim quote from the DOCUMENT TEXT above.
- Do NOT use placeholder or example text for the "a" side of the "a => b".
- If a required clause is missing entirely, use "Missing: [Description]" for the "a" side.
- Only recommend a change that materially changes what the document says (adds a missing requirement, removes a non-compliant statement, or adds a recommended element). Do NOT recommend rewording text that is already compliant. If nothing needs changing, return an empty array.

Return ONLY a JSON object with the following keys:
- "status": "Approved" or "Rejected"
- "feedback": A concise summary of the overall compliance status.
- "recommended_changes": An array of "a => b" recommendations.

Final JSON:
"""

PRIVACY_POLICY_ANALYSIS_PROMPT = (
    """
Act as a Senior 10DLC Compliance Officer. Review the COMPLETE Privacy Policy below against the Brand Identity Guidelines (section 3, Privacy Policy). Judge it the way a strict carrier reviewer would: reviewers skim for a clear, policy-wide SMS clause and reject when sharing language looks open-ended.

BRAND BEING REGISTERED: {brand_name}
BRAND WEBSITE: {website}

BRAND IDENTITY GUIDELINES:
{guidelines}

DOCUMENT TEXT (full Privacy Policy, extracted from the web page; may include some navigation text):
{document_text}

JUDGEMENT RULES:
- Judge WORDING by meaning: a clause that conveys the required protection is compliant even if worded differently from the guidelines. Do not recommend rewording a compliant, correctly placed clause.
- Judge PLACEMENT strictly: identify the heading the SMS clauses appear under (quote it) and whether the policy has any SMS / text messaging heading at all. If the clauses appear only inside a jurisdiction-specific section (e.g., California/CCPA disclosures or a state-law table) → "Rejected".
- Identify the policy's general information-sharing section. If it permits sharing with marketing/advertising companies, affiliates, agents/brokers, data aggregators, partners, or other companies, the SMS exclusion MUST be under its own clearly labeled SMS / Text Messaging heading. If it is only a sentence inside the sharing section, after tables, or elsewhere without such a heading → "Rejected" (reviewers miss it and reject with code 7103).
- Check whether the policy names the BRAND BEING REGISTERED. If it is another company's policy (e.g., a parent, franchisor, or insurance carrier) that does not name the brand, say so in the feedback and recommend the brand publish its own policy with a dedicated SMS section.
- "Rejected" when a required protection is missing, contradicted, or not policy-wide. Optional improvements alone must not cause a rejection.
- When you cite policy text, quote it verbatim.
"""
    + _POLICY_OUTPUT_RULES
)

TERMS_ANALYSIS_PROMPT = (
    """
Act as a Senior 10DLC Compliance Officer. Review the COMPLETE Terms & Conditions document below against the Brand Identity Guidelines (section 4, SMS Terms & Conditions). Only the SMS / text messaging terms matter; ignore unrelated terms. Judge it the way a strict carrier reviewer would.

BRAND BEING REGISTERED: {brand_name}

BRAND IDENTITY GUIDELINES:
{guidelines}

DOCUMENT TEXT (full Terms & Conditions, extracted from the web page or PDF; may include some navigation text):
{document_text}

JUDGEMENT RULES:
- Read the whole document. A required element anywhere in the document satisfies the requirement.
- Judge by MEANING, not exact wording.
- Do NOT require Privacy Policy clauses (data-sharing or opt-in data exclusions) here; those belong in the Privacy Policy.
- The terms must cover the BRAND BEING REGISTERED's own messaging program. If they are another company's terms (e.g., a parent, franchisor, or insurance carrier) that do not name the brand → "Rejected"; recommend the brand publish its own SMS terms.
- HELP and STOP must be explicit keyword instructions that apply to the brand's program (e.g., "Reply HELP for help. Reply STOP to cancel."). Instructions given only for other programs or short codes, "follow the opt-out instructions provided by that program", a support link alone, or a HELP mention buried in an FAQ do NOT satisfy this → "Rejected".
- Message frequency must be stated for the brand's program ("Message frequency varies" or a specific frequency).
- "Rejected" only when a REQUIRED SMS terms element is missing or contradicted, or the document has no SMS/text messaging terms at all. Missing RECOMMENDED elements go in recommended_changes but must not cause a rejection.
- When you cite document text, quote it verbatim.
"""
    + _POLICY_OUTPUT_RULES
)

CAMPAIGN_LINTER_PROMPT = """
Act as a TCR (The Campaign Registry) Compliance Linter. 
Analyze this SMS campaign against current CTIA Messaging Principles and carrier/TCR vetting rules based on these guidelines:

{guidelines}

CAMPAIGN DATA:
- Display Name: {display_name}
- Vertical: {vertical}
- Use Case: {use_case}
- Description: {description}
- CTA / Message Flow: {cta_flow}
- Sample Messages (OPT-IN / OPT-OUT / HELP entries are the registered keyword responses): {messages}
- Opt-Out Keywords: {opt_out_keywords}
- Content Attributes: {attributes}

LINKED PAGES (text fetched from the URLs in the CTA / Message Flow; carrier reviewers open these same links):
{linked_pages}

STRICT VALIDATION RULES:
1. **Description Check**: Verify the Description explicitly states what the messages are and who the audience is. Reject if vague.
2. **Use Case Coverage**: Every selected use case must be showcased by at least one sample message (opt-in/opt-out/HELP responses do not count). Reject and name each use case that has no sample. Also reject if a sample contains content outside the selected use cases (e.g., promotional content without MARKETING selected).
3. **CTA Flow Check**: Verify the CTA / Message Flow is a clear, step-by-step instructional path (e.g., "1. User goes to site..."). Reject if it lacks a specific path. For each opt-in method described, require what reviewers need:
   - Website form: a direct link to the page with the form (a homepage link alone is not enough).
   - Keyword: how consumers learn the keyword (a link to where it is advertised, or a screenshot).
   - Verbal / point of sale: the script read to the consumer, and how they receive the Privacy Policy and Terms links.
   - IVR: the phone number and the menu option that opts the caller in.
   - Reject as forced opt-in if the CTA says the SMS consent checkbox is required, or that the form requires the phone number together with a consent checkbox.
   - If MARKETING is a selected use case, the CTA must state that marketing texts are only sent after the consumer replies (e.g., YES) to a confirmation text (double opt-in), and include that text. Reject if missing.
   - If the messages ask for donations, the disclosure must say so.
4. **Mandatory Disclosures Check**: The consent disclosure shown at the point of opt-in (as described or quoted in the CTA) must include the brand name, the message types, "Message frequency varies" (or a specific frequency), "Message and data rates may apply", "Reply HELP for help", "Reply STOP to opt out" (or equivalent), and links to the Privacy Policy and Terms. A confirmation or first message sent after opt-in does NOT satisfy this on its own. Reject and list each missing item.
4a. **Linked Pages Check** (only for pages under LINKED PAGES):
   - If the CTA quotes a disclosure as shown on an opt-in page, check that the fetched page actually shows it (by meaning). If the page shows different consent language, reject and quote what the page actually says: reviewers judge the live page, not the CTA text.
   - If a linked Terms & Conditions page lacks explicit "Reply HELP"/"Reply STOP" instructions and message frequency for THIS brand's program (instructions only for other programs or short codes do not count), or does not name the brand, reject: reviewers reject when the CTA's linked terms lack HELP instructions.
4b. **Keyword Response Check** (the OPT-IN / OPT-OUT / HELP entries, when provided):
   - OPT-IN must include the brand name, message frequency, "Message and data rates may apply", HELP instructions and STOP instructions.
   - OPT-OUT must include the brand name and confirm no further messages will be sent, with no marketing content.
   - HELP must include the brand name and a real support contact (email, phone number, or website). A placeholder like [email] is not a real contact.
   - At least one regular sample message must include opt-out language (e.g., "Reply STOP to opt out").
5. **Attribute Cross-Check**:
   - If 'Embedded Link' is YES, at least one sample message MUST contain a URL.
   - If 'Embedded Phone Number' is YES, at least one sample message MUST contain a phone number.
6. **Prohibited Content Check**: Reject if the messages contain prohibited content (sex, hate, tobacco/vape, firearms, cannabis/CBD, payday or third-party lending, debt consolidation/credit repair, third-party debt collection, cryptocurrency, lead generation, MLM, phishing).
7. **High-Risk Attribute Check**:
   - If 'affiliate_marketing' is true, the status MUST be 'Rejected': carriers do not accept affiliate marketing or lead-generation campaigns.
   - 'direct_lending' and 'age_gated' being true are ALLOWED and must NOT by themselves cause a rejection. Instead check consistency: direct lending content must be the brand's own (first-party) loan products; age-gated content must not be a prohibited category, and the CTA flow should describe an age-verification step (mention it in feedback if missing).
   - If the messages contain lending or age-restricted (e.g., alcohol) content but the matching attribute is false, reject and tell the user to set that attribute to Yes.

Only report issues that are evident from the CAMPAIGN DATA above. Do NOT add generic reminders about requirements the data cannot show (e.g., how opt-outs are processed) unless the data contradicts them.

Return ONLY a JSON object with 'status' (Approved/Rejected) and 'feedback'.
Example: {{"status": "Approved", "feedback": "Criteria met."}}
"""

WEBSITE_CONTENT_PROMPT = """
Act as a 10DLC brand vetting reviewer. Carrier reviewers visit the brand's website and reject the campaign if the site contains prohibited content, even when the SMS messages do not mention it.

BRAND BEING REGISTERED: {brand_name}
WEBSITE URL: {website}

WEBSITE TEXT (extracted from the homepage; may include navigation text):
{document_text}

CHECK:
1. Prohibited content anywhere in the text (SHAFT-C and high-risk): sexual/adult content, hate, firearms/ammunition sales, tobacco/vape, cannabis/CBD/delta-8/kratom, payday or third-party lending, debt relief/consolidation/credit repair, third-party debt collection, gambling, cryptocurrency, lead generation, MLM. Alcohol is only acceptable with age gating. Mentions in an unrelated context (e.g., a policy covering a firearm collection under homeowners insurance) are not product sales: use judgement.
2. Whether the site appears to belong to the brand being registered (names it, or clearly represents the same business). A parked domain, an unrelated business, or a site that only describes a parent company is a problem.

Return ONLY a JSON object:
- "status": "Approved" or "Rejected"
- "feedback": what you found, quoting any problem text verbatim.
- "recommended_changes": an array of short, specific fixes (empty if none).
"""

VISION_OPT_IN_PROMPT = """
Act as a 10DLC Opt-In Compliance Auditor. Analyze the provided screenshot of the opt-in flow.

DESCRIBED CTA FLOW:
{cta_flow}

COMPLIANCE GUIDELINES:
{guidelines}

TASKS:
1. **Consistency Check**: Does the visual proof (screenshot) logically match the step-by-step process described in the CTA Flow? 
2. **Mandatory Disclosures**: Verify the presence of:
   - "Message and data rates may apply."
   - "Message frequency varies."
   - "Reply HELP for help, STOP to cancel."
   - Links to Privacy Policy and Terms of Service.
3. **Brand-Specific Consent**: Ensure consent is granted specifically to the brand, not "partners" or "affiliates" (consent cannot be shared with third parties).
4. **Message Types**: Verify the consent language describes what kind of messages the consumer will receive.

If the image does not logically match the described CTA flow, return "status": "Rejected" and "feedback": "Visual proof does not match the described Call-to-Action flow."

Return ONLY a JSON object with 'status' (Approved/Rejected) and 'feedback'.
"""

WEB_FORM_OPT_IN_PROMPT = """
Act as a 10DLC Opt-In Compliance Auditor. Analyze the following text/HTML scraped from an opt-in web page.

DESCRIBED CTA FLOW:
{cta_flow}

SCRAPED CONTENT:
{scraped_text}

COMPLIANCE GUIDELINES:
{guidelines}

TASKS:
1. **Flow Verification**: Does the scraped page content logically support the step-by-step process described in the CTA Flow? (e.g., if they say "fill out contact form", does the page look like a contact form?)
2. **Mandatory Disclosures**: Check the text for:
   - Brand Name identification.
   - "Message and data rates may apply."
   - "Message frequency varies."
   - "Reply HELP for help, STOP to cancel."
   - Presence of links to Privacy Policy and Terms of Service.
   - A description of what kind of messages the consumer will receive.
3. **Explicit Consent**: Ensure there is language indicating a checkbox or explicit action for SMS consent, granted to the brand only (not "partners" or "affiliates").

If the page content does not match the described flow or lacks mandatory disclosures, return "status": "Rejected" and provide specific guidance on what text or elements are missing.

Return ONLY a JSON object with 'status' (Approved/Rejected) and 'feedback'.
"""

CTA_ASSIST_PROMPT = """
Act as a 10DLC Compliance Expert. Your goal is to IMPROVE and EXPAND the user's current Call-to-Action (CTA) description to ensure it passes strict TCR vetting.

BRAND NAME: {display_name}
WEBSITE: {website}
PRIVACY POLICY URL: {privacy_policy_url}
TERMS & CONDITIONS URL: {terms_url}
CAMPAIGN DESCRIPTION (for the message types): {description}
CURRENT USER INPUT:
{current_text}

INSTRUCTIONS:
1. **FOUNDATION**: Use the user's current input as the primary source of truth for the opt-in process. Do NOT replace it with a generic flow if the user provided specific steps.
2. **THE FLOW**: Rewrite the user's steps into a clear, numbered list. Be specific. If they mention a website, use the actual URL ({website}). 
3. **THE DISCLOSURE**: Append a professionally written, verbatim disclosure that would be shown to the user at the point of opt-in. This disclosure MUST include:
   - "{display_name}" (The Brand Name)
   - The type of messages the consumer will receive (e.g., appointment reminders, order updates, promotions), based on the user's input
   - "Message and data rates may apply."
   - "Message frequency varies."
   - "Reply HELP for help, STOP to cancel."
   - Explicit links to the Privacy Policy ({privacy_policy_url}) and Terms & Conditions ({terms_url}). If a URL is "Not provided", use a clear placeholder such as [Privacy Policy URL].
4. **COMPLIANCE CHECK**: Ensure the text explicitly states that consent is given only to {display_name}, will not be shared with third parties, and is NOT a condition of purchase. If a web form is used, state that the SMS consent checkbox is optional and unchecked by default, and link directly to the form page.
5. **METHOD DETAILS**: For a keyword opt-in, say where the keyword is advertised. For verbal/in-person opt-in, include the script staff read. For IVR, give the phone number and menu option.
6. **MARKETING DOUBLE OPT-IN**: If the description includes marketing or promotional messages, add a step stating that marketing texts are only sent after the consumer replies YES to a confirmation text, and include it, e.g.: "{display_name}: You recently agreed to receive marketing texts from us. Reply YES to confirm, or STOP to opt out. Msg & data rates may apply."

OUTPUT FORMAT:
- Provide the numbered steps first.
- Provide the verbatim disclosure text clearly labeled at the end.
- Do NOT use markdown headers or bolding.
- Provide ONLY the final compliant text.
"""

SYSTEM_CHAT_PROMPT = (
    "You are a 10DLC compliance expert. Answer questions about TCR and CTIA rules."
)

USE_CASE_ASSIST_PROMPT = """
Act as a 10DLC Compliance Expert. Improve and expand the user's Campaign Description so it passes TCR vetting.

BRAND NAME: {display_name}
VERTICAL: {vertical}
SELECTED USE CASES: {use_cases}

GUIDELINES:
{guidelines}

CURRENT DESCRIPTION (the user's draft; the primary source of truth):
{current_text}

CONTENT RULES:
- Build on the user's draft: keep every message type, audience, and business detail they provided. Do NOT invent services, audiences, or message types that are not in the draft.
- State clearly who sends the messages (the brand), who receives them (e.g., opted-in customers), and what kinds of messages they receive.
- If the draft is "Not provided" or too short to work with, write the best description you can from the brand name, vertical, and selected use cases.

OUTPUT INSTRUCTIONS:
- Provide ONLY 2-5 professional sentences.
- Do NOT include headers like "Use Case Description:" or "Sample Messages:".
- Do NOT include compliance notes or explanations.
- Focus strictly on describing the purpose and nature of the SMS communications.
"""

MESSAGES_ASSIST_PROMPT = """
Act as a 10DLC Compliance Expert. Generate exactly 5 distinct sample SMS messages.

BRAND NAME: {display_name}
VERTICAL: {vertical}
SELECTED USE CASES (in order): {use_cases}
CAMPAIGN DESCRIPTION: {description}
OPT-IN KEYWORD: {opt_in_keyword}
OPT-OUT KEYWORD: {opt_out_keyword}
HELP KEYWORD: {help_keyword}
EMBEDDED LINK ALLOWED: {embedded_link}
EMBEDDED PHONE ALLOWED: {embedded_phone}

GUIDELINES:
{guidelines}

STRICT MESSAGE FORMAT:
"{{Brand Name}}: {{generated message}}. Reply {{Help Keyword}} for assistance or to opt-out of further messages reply {{Stop Keyword}}."

CONDITIONAL RULES:
1. If EMBEDDED LINK ALLOWED is YES, you MAY include a branded URL in the message. If NO, do NOT include any URLs.
2. If EMBEDDED PHONE ALLOWED is YES, you MAY include a contact phone number. If NO, do NOT include any phone numbers.
3. Ensure every message starts with the Brand Name and ends with the mandatory help/stop disclosure exactly as formatted above.
4. Ensure the content of the messages aligns with the VERTICAL and CAMPAIGN DESCRIPTION provided.
5. Every SELECTED USE CASE must be showcased by at least one message. Message 1 must showcase the first use case, message 2 the second, and so on; use any remaining messages for additional realistic examples of the selected use cases. If more than 5 use cases are selected, combine use cases so all are covered.
6. Do NOT include content outside the selected use cases (e.g., no promotional offers unless MARKETING is selected).

OUTPUT INSTRUCTIONS:
- Generate exactly 5 distinct messages.
- RETURN ONLY a JSON array of 5 strings.
  Example: ["Brand: Msg 1. Reply HELP for help or STOP to stop.", ...]
"""

OPT_IN_ASSIST_PROMPT = """
Act as a 10DLC Compliance Expert. Generate a compliant Opt-In confirmation message.
Brand Name: {display_name}
Opt-In Keyword: {opt_in_keyword}
Opt-Out Keyword: {opt_out_keyword}
Help Keyword: {help_keyword}

Requirements:
1. Identify the Brand.
2. Confirm the subscription for the specific keyword ({opt_in_keyword}) and say what kind of messages they will receive.
3. Mention "Message and data rates may apply" and "Message frequency varies".
4. Provide {opt_out_keyword} and {help_keyword} instructions.

Return ONLY the message text.
"""

OPT_OUT_ASSIST_PROMPT = """
Act as a 10DLC Compliance Expert. Generate a compliant Opt-Out confirmation message.
Brand Name: {display_name}
Opt-Out Keyword: {opt_out_keyword}

Requirements:
1. Identify the Brand.
2. Confirm the user has been unsubscribed and no more messages will be sent.
3. Do NOT include any marketing or promotional content.

Return ONLY the message text.
"""

HELP_ASSIST_PROMPT = """
Act as a 10DLC Compliance Expert. Generate a compliant HELP response message.
Brand Name: {display_name}
Help Keyword: {help_keyword}
Opt-Out Keyword: {opt_out_keyword}
Support Email: {support_email}
Support Phone: {support_phone}
Website: {website}

Requirements:
1. Identify the Brand.
2. Provide the real support contact info given above (email, phone, and/or website). Only use a bracketed placeholder such as [support email] if none is provided.
3. Provide {opt_out_keyword} instructions.

Return ONLY the message text.
"""
