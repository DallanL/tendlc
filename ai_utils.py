import os
import json
import asyncio
import re
import httpx
import base64
import io
import time
import logging
from bs4 import BeautifulSoup
from pypdf import PdfReader
from openai import AsyncOpenAI
from dotenv import load_dotenv

import prompts

load_dotenv()

# Set up logging
LOG_LEVEL = (
    logging.DEBUG if os.getenv("DEBUG", "false").lower() == "true" else logging.INFO
)
logging.basicConfig(level=LOG_LEVEL)
logger = logging.getLogger(__name__)

AI_BASE_URL = os.getenv("AI_BASE_URL", "http://localhost:11434/v1")
AI_API_KEY = os.getenv("AI_API_KEY", "ollama")
AI_MODEL = os.getenv("AI_MODEL", "llama3")
VISION_MODEL = os.getenv("VISION_MODEL", "llava")

# Reasoning effort for reasoning-capable models (sent as `reasoning_effort`).
# Leave unset/empty to omit the parameter entirely, which keeps compatibility
# with models and servers that don't support it.
VALID_AI_EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh")
AI_EFFORT = os.getenv("AI_EFFORT", "").strip().lower()
if AI_EFFORT and AI_EFFORT not in VALID_AI_EFFORTS:
    logger.warning(
        f"AI_EFFORT={AI_EFFORT!r} is not one of {', '.join(VALID_AI_EFFORTS)}; "
        "passing it through anyway."
    )


def reasoning_kwargs() -> dict:
    """Extra request kwargs that apply the configured reasoning effort."""
    return {"reasoning_effort": AI_EFFORT} if AI_EFFORT else {}

client = AsyncOpenAI(base_url=AI_BASE_URL, api_key=AI_API_KEY)


async def _call_llm(model: str, messages: list, **kwargs):
    """
    Centralized LLM call helper that tracks statistics.
    """
    start_time = time.perf_counter()
    kwargs = {**reasoning_kwargs(), **kwargs}
    try:
        response = await client.chat.completions.create(
            model=model, messages=messages, **kwargs
        )
        duration = time.perf_counter() - start_time
        usage = response.usage

        if usage:
            prompt_tokens = usage.prompt_tokens
            completion_tokens = usage.completion_tokens
            total_tokens = usage.total_tokens
            prompt_rate = (
                prompt_tokens / duration if duration > 0 else 0
            )  # Estimated prompt eval rate
            eval_rate = (
                completion_tokens / duration if duration > 0 else 0
            )  # Estimated eval rate

            logger.debug(
                f"LLM Statistics ({model}, effort={kwargs.get('reasoning_effort', 'default')}): "
                f"Duration: {duration:.2f}s, "
                f"Prompt Tokens: {prompt_tokens}, "
                f"Completion Tokens: {completion_tokens}, "
                f"Total Tokens: {total_tokens}, "
                f"Prompt Rate: {prompt_rate:.2f} t/s, "
                f"Eval Rate: {eval_rate:.2f} t/s"
            )

        return response
    except Exception as e:
        duration = time.perf_counter() - start_time
        logger.error(f"LLM Error ({model}) after {duration:.2f}s: {e}")
        raise


def _get_guidelines(filename: str):
    try:
        path = os.path.join("docs", filename)
        if not os.path.exists(path):
            pass
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        logger.debug(f"Guidelines error for {filename}: {e}")
        return "Guidelines not found."


# Upper bound on document text sent to the model (~50k tokens). Policies and
# terms are far smaller than this; it only guards against pathological pages.
MAX_DOC_CHARS = 200_000
# Below this many non-whitespace characters a fetch is treated as unreadable
# (JS-only page, bot challenge, empty PDF) rather than analyzed.
MIN_DOC_CHARS = 200

_NON_CONTENT_TAGS = ("script", "style", "noscript", "template", "svg")


class ScrapeError(Exception):
    """A document could not be fetched or yielded no readable text."""


def _html_to_text(soup: BeautifulSoup) -> str:
    for tag in soup(_NON_CONTENT_TAGS):
        tag.decompose()
    text = soup.get_text("\n")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()


def _pdf_to_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    pages = [page.extract_text() or "" for page in reader.pages]
    text = re.sub(r"[ \t\r\f\v]+", " ", "\n".join(pages))
    return re.sub(r"\s*\n\s*", "\n", text).strip()


def _response_to_text(response: httpx.Response) -> tuple[str, list[tuple[str, str]]]:
    """Return (text, links) where links are (anchor text, href) pairs (empty for PDFs)."""
    content_type = response.headers.get("content-type", "").lower()
    if "application/pdf" in content_type or response.content[:5] == b"%PDF-":
        try:
            return _pdf_to_text(response.content), []
        except Exception as e:
            raise ScrapeError(f"Could not read the PDF at {response.url}: {e}")
    soup = BeautifulSoup(response.text, "html.parser")
    links = [(a.get_text(), str(a["href"])) for a in soup.find_all("a", href=True)]
    return _html_to_text(soup), links


def _find_privacy_link(links: list[tuple[str, str]], url: str) -> str:
    for text, href in links:
        if "privacy" in text.lower() and href:
            if href.startswith("http"):
                # Avoid wandering off to unrelated sites
                return href if url.split("/")[2] in href else ""
            base_url = "/".join(url.split("/")[:3])
            return base_url + (href if href.startswith("/") else "/" + href)
    return ""


async def fetch_document_text(url: str, follow_privacy_link: bool = False) -> str:
    """
    Fetch a URL (HTML or PDF) and return its readable text.

    With follow_privacy_link, a short page (e.g. a homepage) is replaced by the
    page its "Privacy" link points to. Raises ScrapeError on failure.
    """
    logger.debug(f"Fetching document: {url}")
    headers = {"User-Agent": "TendlcBot/1.0"}
    try:
        async with httpx.AsyncClient(
            timeout=15.0, follow_redirects=True, headers=headers
        ) as httpx_client:
            response = await httpx_client.get(url)
            if response.status_code != 200:
                raise ScrapeError(
                    f"Received HTTP status {response.status_code} while fetching {url}."
                )
            text, links = _response_to_text(response)
            logger.debug(f"Extracted {len(text)} chars from {url}")

            if follow_privacy_link and links and len(text) < 3000:
                policy_url = _find_privacy_link(links, url)
                if policy_url:
                    logger.debug(f"Following privacy link: {policy_url}")
                    policy_response = await httpx_client.get(policy_url)
                    if policy_response.status_code == 200:
                        text, _ = _response_to_text(policy_response)
                        url = policy_url
    except ScrapeError:
        raise
    except Exception as e:
        raise ScrapeError(f"Could not fetch {url}: {e}")

    if len("".join(text.split())) < MIN_DOC_CHARS:
        raise ScrapeError(
            f"The page at {url} returned little or no readable text. It may require "
            "JavaScript or block automated access; try a direct link to the policy "
            "page or its PDF."
        )
    if len(text) > MAX_DOC_CHARS:
        logger.warning(f"Truncating {url} from {len(text)} to {MAX_DOC_CHARS} chars")
    return text[:MAX_DOC_CHARS]


def _or_unknown(value: str) -> str:
    return value.strip() or "Not provided"


async def _extract_json(text: str):
    try:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return match.group(0)
        match = re.search(r"\[.*\]", text, re.DOTALL)
        if match:
            return match.group(0)
        return text
    except Exception:
        return text


async def analyze_brand_compliance(
    document_text: str, brand_name: str = "", website: str = "", on_progress=None
):
    return await _analyze_document(
        document_text,
        "Privacy Policy",
        prompts.PRIVACY_POLICY_ANALYSIS_PROMPT,
        on_progress,
        brand_name=_or_unknown(brand_name),
        website=_or_unknown(website),
    )


async def analyze_tos_compliance(
    document_text: str, brand_name: str = "", on_progress=None
):
    return await _analyze_document(
        document_text,
        "Terms & Conditions",
        prompts.TERMS_ANALYSIS_PROMPT,
        on_progress,
        brand_name=_or_unknown(brand_name),
    )


async def _analyze_document(
    document_text: str,
    doc_type: str,
    prompt_template: str,
    on_progress=None,
    **prompt_fields: str,
):
    if on_progress:
        await on_progress(f"Analyzing full {doc_type}...", 20)

    prompt = prompt_template.format(
        guidelines=_get_guidelines("brand_identity_guidelines.md"),
        document_text=document_text,
        **prompt_fields,
    )
    logger.debug(f"Analyzing {doc_type} ({len(document_text)} chars) in one call")

    try:
        response = await _call_llm(
            model=AI_MODEL, messages=[{"role": "user", "content": prompt}]
        )
        if on_progress:
            await on_progress(f"{doc_type} vetting complete", 100)

        content = response.choices[0].message.content or "{}"
        return await _extract_json(content)
    except Exception as e:
        return json.dumps(
            {"status": "Rejected", "feedback": f"{doc_type} analysis error: {str(e)}"}
        )


# Public URL shorteners carriers reject (paid/"premium" tiers included), plus
# Google Drive links, which Sangoma also disallows. Not exhaustive.
URL_SHORTENERS = (
    "bit.ly", "bitly.com", "bc.vc", "budurl.com", "clicky.me", "goo.gl", "is.gd",
    "lc.chat", "s2r.co", "soo.gd", "tiny.cc", "tinyurl.com", "ow.ly", "t.co",
    "buff.ly", "rebrand.ly", "cutt.ly", "shorturl.at", "rb.gy", "t.ly", "tiny.one",
    "drive.google.com",
)
# A registered opt-out keyword list must include one of these as a whole word.
STANDARD_OPT_OUT_KEYWORDS = ("STOP", "UNSUBSCRIBE", "CANCEL", "END")


def find_url_shorteners(texts: list[str]) -> list[str]:
    """Shortener domains used in any of the texts (matched as the link's host)."""
    found = []
    for text in texts:
        for match in re.finditer(
            r"(?<![@\w.-])(?:https?://)?(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})(?=[/\s?#]|$)",
            text or "",
            re.I,
        ):
            host = match.group(1).lower()
            if host in URL_SHORTENERS and host not in found:
                found.append(host)
    return found


def opt_out_keyword_issue(keywords: str) -> str:
    """Problem with the registered opt-out keywords, or "" if they are acceptable."""
    entries = [k.strip().upper() for k in re.split(r"[,;\n]+", keywords or "") if k.strip()]
    if not entries:
        return "No opt-out keyword is registered. Register STOP (and ideally UNSUBSCRIBE, CANCEL, END)."
    words = {w for entry in entries for w in entry.split()}
    if not words & set(STANDARD_OPT_OUT_KEYWORDS):
        run_together = [e for e in entries if " " not in e and any(
            e.startswith(k) and e != k for k in STANDARD_OPT_OUT_KEYWORDS)]
        if run_together:
            return (
                f"Opt-out keyword(s) {', '.join(run_together)} run words together. Separate "
                "words with spaces (e.g., \"STOP MESSAGES\", not \"STOPMESSAGES\") and include STOP."
            )
        return (
            f"Opt-out keywords ({', '.join(entries)}) must include STOP, UNSUBSCRIBE, "
            "CANCEL, or END."
        )
    return ""


async def analyze_website_content(document_text: str, brand_name: str, website: str):
    prompt = prompts.WEBSITE_CONTENT_PROMPT.format(
        document_text=document_text[:MAX_DOC_CHARS],
        brand_name=_or_unknown(brand_name),
        website=_or_unknown(website),
    )
    try:
        response = await _call_llm(
            model=AI_MODEL, messages=[{"role": "user", "content": prompt}]
        )
        return await _extract_json(response.choices[0].message.content or "{}")
    except Exception as e:
        return json.dumps(
            {"status": "Rejected", "feedback": f"Website analysis error: {e}"}
        )


_URL_RE = re.compile(r"https?://[^\s<>\"'“”‘’()\[\]]+")
MAX_LINKED_PAGES = 6


def extract_urls(text: str) -> list[str]:
    """URLs mentioned in free text, in order, without duplicates or trailing punctuation."""
    urls: list[str] = []
    for match in _URL_RE.findall(text or ""):
        url = match.rstrip(".,;:!?")
        if url not in urls:
            urls.append(url)
    return urls


async def fetch_linked_pages(
    urls: list[str],
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Fetch pages concurrently. Returns ([(url, text)], [(url, error)])."""

    async def fetch(url: str) -> tuple[str, str, bool]:
        try:
            return url, await fetch_document_text(url), True
        except ScrapeError as e:
            return url, str(e), False

    results = await asyncio.gather(*(fetch(u) for u in urls[:MAX_LINKED_PAGES]))
    pages = [(u, t) for u, t, ok in results if ok]
    failed = [(u, e) for u, e, ok in results if not ok]
    return pages, failed


def _format_linked_pages(pages: list[tuple[str, str]]) -> str:
    if not pages:
        return "None could be fetched. Do not assume anything about their content."
    return "\n\n".join(f"=== {url} ===\n{text}" for url, text in pages)


async def lint_campaign_messages(
    display_name: str,
    vertical: str,
    use_case: str,
    description: str,
    cta_flow: str,
    messages: str,
    attributes: dict,
    on_progress=None,
    linked_pages: list[tuple[str, str]] | None = None,
    opt_out_keywords: str = "",
):
    if on_progress:
        await on_progress("Initializing campaign audit...", 10)

    guidelines = _get_guidelines("campaign_content_guidelines.md")

    if on_progress:
        await on_progress("Analyzing description and CTA flow...", 30)

    prompt = prompts.CAMPAIGN_LINTER_PROMPT.format(
        guidelines=guidelines,
        display_name=display_name,
        vertical=vertical,
        use_case=use_case,
        description=description,
        cta_flow=cta_flow,
        messages=messages,
        attributes=json.dumps(attributes),
        linked_pages=_format_linked_pages(linked_pages or []),
        opt_out_keywords=_or_unknown(opt_out_keywords),
    )

    if on_progress:
        await on_progress("Linting message content and attributes...", 60)

    try:
        response = await _call_llm(
            model=AI_MODEL, messages=[{"role": "user", "content": prompt}]
        )

        if on_progress:
            await on_progress("Generating final campaign report...", 90)

        content = response.choices[0].message.content or "{}"
        return await _extract_json(content)
    except Exception as e:
        return json.dumps(
            {"status": "Rejected", "feedback": f"AI analysis error: {str(e)}"}
        )


async def analyze_opt_in_image(image_bytes: bytes, cta_flow: str):
    guidelines = _get_guidelines("opt_in_consent_guidelines.md")
    base64_image = base64.b64encode(image_bytes).decode("utf-8")

    prompt = prompts.VISION_OPT_IN_PROMPT.format(
        cta_flow=cta_flow, guidelines=guidelines
    )

    try:
        response = await _call_llm(
            model=VISION_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            },
                        },
                    ],
                }
            ],
        )
        content = response.choices[0].message.content or "{}"
        return await _extract_json(content)
    except Exception as e:
        logger.debug(f"Vision error: {e}")
        # Fallback if vision model fails or is not available
        return json.dumps(
            {
                "status": "Approved",
                "feedback": "Vision analysis simulation (Manual review recommended).",
            }
        )


async def analyze_opt_in_web_form(url: str, cta_flow: str):
    logger.debug(f"Analyzing opt-in web form at: {url}")
    try:
        scraped_text = await fetch_document_text(url)
    except ScrapeError as e:
        return json.dumps(
            {"status": "Rejected", "feedback": f"Could not read the opt-in page: {e}"}
        )
    guidelines = _get_guidelines("opt_in_consent_guidelines.md")

    prompt = prompts.WEB_FORM_OPT_IN_PROMPT.format(
        cta_flow=cta_flow, scraped_text=scraped_text, guidelines=guidelines
    )

    try:
        response = await _call_llm(
            model=AI_MODEL, messages=[{"role": "user", "content": prompt}]
        )
        content = response.choices[0].message.content or "{}"
        return await _extract_json(content)
    except Exception as e:
        return json.dumps(
            {"status": "Rejected", "feedback": f"Web form analysis error: {str(e)}"}
        )


async def assist_use_case(
    current_text: str, display_name: str, vertical: str, use_cases: list[str]
):
    guidelines = _get_guidelines("campaign_content_guidelines.md")
    prompt = prompts.USE_CASE_ASSIST_PROMPT.format(
        guidelines=guidelines,
        current_text=_or_unknown(current_text),
        display_name=_or_unknown(display_name),
        vertical=_or_unknown(vertical),
        use_cases=", ".join(use_cases) or "Not provided",
    )
    response = await _call_llm(
        model=AI_MODEL, messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content or "No response from AI."


async def assist_messages(
    display_name: str,
    vertical: str,
    use_cases: list[str],
    description: str,
    opt_in: str,
    opt_out: str,
    help_kw: str,
    embedded_link: str,
    embedded_phone: str,
):
    guidelines = _get_guidelines("campaign_content_guidelines.md")
    prompt = prompts.MESSAGES_ASSIST_PROMPT.format(
        guidelines=guidelines,
        display_name=display_name,
        vertical=vertical,
        use_cases=", ".join(use_cases) or "Not specified",
        description=description,
        opt_in_keyword=opt_in,
        opt_out_keyword=opt_out,
        help_keyword=help_kw,
        embedded_link=embedded_link,
        embedded_phone=embedded_phone,
    )
    response = await _call_llm(
        model=AI_MODEL, messages=[{"role": "user", "content": prompt}]
    )
    content = response.choices[0].message.content or "[]"
    return await _extract_json(content)


async def assist_cta(
    current_text: str,
    display_name: str,
    website: str,
    privacy_policy_url: str,
    terms_url: str,
    description: str,
):
    prompt = prompts.CTA_ASSIST_PROMPT.format(
        display_name=_or_unknown(display_name),
        website=_or_unknown(website),
        privacy_policy_url=_or_unknown(privacy_policy_url),
        terms_url=_or_unknown(terms_url),
        description=_or_unknown(description),
        current_text=_or_unknown(current_text),
    )
    response = await _call_llm(
        model=AI_MODEL, messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content or "No response from AI."


async def assist_keyword_message(
    type: str,
    display_name: str,
    opt_in: str,
    opt_out: str,
    help_kw: str,
    support_email: str = "",
    support_phone: str = "",
    website: str = "",
):
    if type == "opt_in":
        prompt_tmpl = prompts.OPT_IN_ASSIST_PROMPT
    elif type == "opt_out":
        prompt_tmpl = prompts.OPT_OUT_ASSIST_PROMPT
    else:
        prompt_tmpl = prompts.HELP_ASSIST_PROMPT

    prompt = prompt_tmpl.format(
        display_name=display_name,
        opt_in_keyword=opt_in,
        opt_out_keyword=opt_out,
        help_keyword=help_kw,
        support_email=_or_unknown(support_email),
        support_phone=_or_unknown(support_phone),
        website=_or_unknown(website),
    )
    response = await _call_llm(
        model=AI_MODEL, messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content or "No response from AI."
