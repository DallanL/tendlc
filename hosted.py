"""
Hosted, brand-specific compliance pages: Privacy Policy, SMS Terms and a
contact form with SMS consent, generated from a brand's saved profile.

Public pages (/p/{slug}/...) only serve published brands. Everything under
/admin requires HTTP Basic auth with ADMIN_PASSWORD; with no password set the
admin is disabled, so nobody can publish pages for arbitrary brand names.
"""

import csv
import io
import os
import re
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime
from typing import Any, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates

import db

router = APIRouter()
templates = Jinja2Templates(directory="templates")
security = HTTPBasic(auto_error=False)

# TCR use case ids -> plain-language message types, used to prefill a profile.
USE_CASE_MESSAGE_TYPES = {
    "2FA": "one-time passcodes and account verification codes",
    "ACCOUNT_NOTIFICATION": "account notifications, reminders and alerts",
    "CUSTOMER_CARE": "customer care and replies to your questions",
    "DELIVERY_NOTIFICATION": "order and delivery status updates",
    "FRAUD_ALERT": "fraud alerts",
    "HIGHER_EDUCATION": "school and campus announcements",
    "POLLING_VOTING": "surveys and polls",
    "PSA": "public service announcements",
    "SECURITY_ALERT": "security alerts",
}
USE_CASE_LABELS = {
    "2FA": "2FA",
    "ACCOUNT_NOTIFICATION": "Account Notification",
    "CUSTOMER_CARE": "Customer Care",
    "DELIVERY_NOTIFICATION": "Delivery Notification",
    "FRAUD_ALERT": "Fraud Alert",
    "HIGHER_EDUCATION": "Higher Education",
    "MARKETING": "Marketing",
    "POLLING_VOTING": "Polling and Voting",
    "PSA": "Public Service Announcement",
    "SECURITY_ALERT": "Security Alert",
}
DEFAULT_MARKETING_TYPES = "promotional offers and updates about our products and services"
DEFAULT_FREQUENCY = "Message frequency varies."
OPT_OUT_KEYWORDS = ["STOP", "QUIT", "END", "REVOKE", "OPT OUT", "CANCEL", "UNSUBSCRIBE"]
# TCR's limit for the Message Flow / Call-to-Action field.
MAX_CTA_CHARS = 2048

PROFILE_TEXT_FIELDS = [
    "legal_name",
    "dba_name",
    "address",
    "website_url",
    "support_email",
    "support_phone",
    "sms_number",
    "opt_in_keyword",
    "service_message_types",
    "marketing_message_types",
    "frequency",
    "other_sharing",
    "embed_domains",
]


# --------------------------------------------------------------------------
# Auth and request helpers
# --------------------------------------------------------------------------


def require_admin(
    request: Request, credentials: Optional[HTTPBasicCredentials] = Depends(security)
) -> str:
    password = os.getenv("ADMIN_PASSWORD", "")
    username = os.getenv("ADMIN_USERNAME", "admin")
    if not password:
        raise HTTPException(
            status_code=503,
            detail="Hosted pages admin is disabled. Set ADMIN_PASSWORD to enable it.",
        )
    valid = credentials is not None and (
        secrets.compare_digest(credentials.username.encode(), username.encode())
        & secrets.compare_digest(credentials.password.encode(), password.encode())
    )
    if not valid:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
            headers={"WWW-Authenticate": 'Basic realm="tendlc admin"'},
        )
    # Browsers resend Basic credentials on cross-site form posts; refuse them.
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            raise HTTPException(status_code=403, detail="Cross-site request refused.")
    assert credentials is not None
    return credentials.username


def public_base_url(request: Request) -> str:
    return (os.getenv("PUBLIC_BASE_URL") or str(request.base_url)).rstrip("/")


def page_urls(request: Request, slug: str) -> dict[str, str]:
    base = f"{public_base_url(request)}/p/{slug}"
    return {
        "privacy": f"{base}/privacy",
        "terms": f"{base}/terms",
        "contact": f"{base}/contact",
        "embed_js": f"{base}/embed.js",
    }


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else ""


_RATE_WINDOW_SECONDS = 600
_RATE_MAX_SUBMISSIONS = 10
_recent_submissions: dict[str, deque[float]] = defaultdict(deque)


def rate_limited(ip: str) -> bool:
    now = time.monotonic()
    hits = _recent_submissions[ip]
    while hits and now - hits[0] > _RATE_WINDOW_SECONDS:
        hits.popleft()
    if len(hits) >= _RATE_MAX_SUBMISSIONS:
        return True
    hits.append(now)
    return False


# --------------------------------------------------------------------------
# Profile -> page content
# --------------------------------------------------------------------------


def brand_name(data: dict[str, Any]) -> str:
    return data.get("dba_name") or data["legal_name"]


def includes_marketing(data: dict[str, Any]) -> bool:
    return "MARKETING" in data.get("use_cases", [])


def includes_service(data: dict[str, Any]) -> bool:
    use_cases = data.get("use_cases", [])
    return not use_cases or any(u != "MARKETING" for u in use_cases)


def _sentence(text: str) -> str:
    text = text.strip()
    return text if not text or text[-1] in ".!?" else text + "."


def consent_options(data: dict[str, Any]) -> list[dict[str, str]]:
    """
    The SMS consent checkboxes shown on the contact form.

    Marketing gets its own checkbox so service texts never depend on agreeing to
    marketing, and each checkbox carries the full disclosure next to it.
    """
    name = brand_name(data)
    frequency = _sentence(data.get("frequency") or DEFAULT_FREQUENCY)
    tail = (
        f"{frequency} Message and data rates may apply. Reply HELP for help or "
        "STOP to opt out at any time. Consent is not a condition of purchase."
    )
    options = []
    if includes_service(data):
        options.append(
            {
                "key": "sms_service",
                "text": (
                    f"I agree to receive text messages from {name} about "
                    f"{data.get('service_message_types', '').strip()} at the mobile "
                    f"number provided. {tail}"
                ),
            }
        )
    if includes_marketing(data):
        options.append(
            {
                "key": "sms_marketing",
                "text": (
                    f"I agree to receive marketing text messages from {name}, such as "
                    f"{data.get('marketing_message_types', '').strip()}, at the mobile "
                    "number provided. Messages may be sent using automated technology. "
                    f"{tail}"
                ),
            }
        )
    return options


def marketing_confirmation_text(data: dict[str, Any]) -> str:
    """The double opt-in text a marketing subscriber must reply YES to (Sangoma requirement)."""
    return (
        f"{brand_name(data)}: You recently agreed to receive marketing texts from us. "
        "Reply YES to confirm, or STOP to opt out. Msg & data rates may apply."
    )


def links_text(urls: dict[str, str]) -> str:
    return f"Privacy Policy: {urls['privacy']} SMS Terms: {urls['terms']}"


def suggested_cta(data: dict[str, Any], urls: dict[str, str]) -> str:
    """A Call-to-Action / Message Flow description matching the hosted form."""
    name = brand_name(data)
    options = consent_options(data)
    boxes = "an optional SMS consent checkbox" if len(options) == 1 else (
        "optional SMS consent checkboxes (one for account and service texts, one for "
        "marketing texts)"
    )
    website = data.get("website_url", "").strip()
    steps = [
        f"1. Web form: Consumers open {name}'s contact form at {urls['contact']}"
        + (f" (also embedded on {website})" if website else "")
        + ". They enter their name, email and mobile number and may check "
        + f"{boxes}. The boxes are unchecked by default and the form can be submitted "
        + "without them. Links to the Privacy Policy and SMS Terms are shown directly "
        + "below the checkboxes. Each consent is recorded with the date, time and the "
        + "exact text shown.",
    ]
    keyword = data.get("opt_in_keyword", "").strip()
    number = data.get("sms_number", "").strip()
    if keyword and number:
        steps.append(
            f"{len(steps) + 1}. Keyword: Consumers may text {keyword.upper()} to {number}. "
            "They receive a confirmation with the brand name, message frequency, rates "
            "and HELP/STOP instructions."
        )
    if includes_marketing(data):
        steps.append(
            f"{len(steps) + 1}. Marketing double opt-in: before any marketing text, a consumer "
            "who checked the marketing box receives this confirmation and must reply YES: "
            f'"{marketing_confirmation_text(data)}" No marketing texts are sent without a '
            "YES reply."
        )
    disclosure = " ".join(f'"{o["text"]}"' for o in options)
    steps.append(f"Verbatim checkbox disclosure: {disclosure} {links_text(urls)}")
    return "\n\n".join(steps)


def effective_date(version: Optional[dict[str, Any]]) -> str:
    if not version:
        return ""
    stamp = datetime.fromisoformat(version["created_at"])
    return f"{stamp:%B} {stamp.day}, {stamp.year}"


def frame_ancestors(data: dict[str, Any]) -> str:
    sources = ["'self'"]
    for domain in re.split(r"[\s,]+", data.get("embed_domains", "")):
        host = urlparse(domain).netloc if "//" in domain else domain
        host = host.strip().strip("/")
        if host and re.fullmatch(r"[A-Za-z0-9.-]+(:\d+)?", host):
            sources.append(f"https://{host}")
    return " ".join(sources)


def default_embed_domains(website_url: str) -> str:
    host = urlparse(website_url).netloc
    if not host:
        return ""
    bare = host[4:] if host.startswith("www.") else host
    return f"{bare} www.{bare}"


def normalize_phone(phone: str) -> Optional[str]:
    """US/Canada numbers to +1XXXXXXXXXX; None if it isn't a valid 10-digit number."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10 or digits[0] in "01":
        return None
    return f"+1{digits}"


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_profile(data: dict[str, Any]) -> list[str]:
    errors = []
    for field, label in [
        ("legal_name", "Legal business name"),
        ("address", "Physical address"),
        ("website_url", "Website"),
    ]:
        if not data.get(field):
            errors.append(f"{label} is required.")
    if not data.get("support_email") and not data.get("support_phone"):
        errors.append("Provide a support email or phone number (both is best).")
    if data.get("support_email") and not EMAIL_RE.match(data["support_email"]):
        errors.append("Support email is not a valid email address.")
    if not data.get("use_cases"):
        errors.append("Select at least one use case.")
    if includes_service(data) and not data.get("service_message_types"):
        errors.append("Describe the account / service messages subscribers will receive.")
    if includes_marketing(data) and not data.get("marketing_message_types"):
        errors.append("Describe the marketing messages subscribers will receive.")
    if bool(data.get("opt_in_keyword")) != bool(data.get("sms_number")):
        errors.append("An opt-in keyword needs the SMS number it is texted to (and vice versa).")
    return errors


def profile_from_form(form: Any) -> dict[str, Any]:
    data: dict[str, Any] = {f: str(form.get(f) or "").strip() for f in PROFILE_TEXT_FIELDS}
    data["use_cases"] = [u for u in form.getlist("use_cases") if u in USE_CASE_LABELS]
    if data["opt_in_keyword"]:
        data["opt_in_keyword"] = data["opt_in_keyword"].upper()
    data["frequency"] = _sentence(data["frequency"] or DEFAULT_FREQUENCY)
    return data


def profile_from_campaign(form: Any, existing: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Prefill a profile from the portal's saved application, keeping existing extras."""
    use_cases = [u for u in form.getlist("selected_use_cases") if u in USE_CASE_LABELS]
    service_types = [USE_CASE_MESSAGE_TYPES[u] for u in use_cases if u in USE_CASE_MESSAGE_TYPES]
    from_campaign = {
        "legal_name": str(form.get("legal_name") or "").strip(),
        "dba_name": str(form.get("dba_name") or form.get("display_name") or "").strip(),
        "address": str(form.get("address") or "").strip(),
        "website_url": str(form.get("website_url") or "").strip(),
        "support_email": str(form.get("contact_email") or "").strip(),
        "support_phone": str(form.get("contact_phone") or "").strip(),
        "use_cases": use_cases,
        "service_message_types": _join_human(service_types),
        "marketing_message_types": DEFAULT_MARKETING_TYPES if "MARKETING" in use_cases else "",
    }
    if str(form.get("subscriber_opt_in") or "").lower() == "yes":
        from_campaign["opt_in_keyword"] = str(form.get("subscriber_opt_in_keyword") or "").upper()

    data: dict[str, Any] = {f: "" for f in PROFILE_TEXT_FIELDS}
    data["frequency"] = DEFAULT_FREQUENCY
    data["use_cases"] = []
    if existing:
        data.update(existing)
        # Keep wording the user already refined for the same use cases.
        if existing.get("use_cases") == use_cases:
            from_campaign.pop("service_message_types")
            from_campaign.pop("marketing_message_types")
    data.update({k: v for k, v in from_campaign.items() if v})
    if from_campaign["dba_name"] == from_campaign["legal_name"]:
        data["dba_name"] = ""
    if not data.get("embed_domains"):
        data["embed_domains"] = default_embed_domains(data.get("website_url", ""))
    return data


def _join_human(items: list[str]) -> str:
    if len(items) <= 2:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


# --------------------------------------------------------------------------
# Admin
# --------------------------------------------------------------------------


def _render_edit(
    request: Request,
    data: dict[str, Any],
    brand: Optional[dict[str, Any]],
    errors: Optional[list[str]] = None,
    from_campaign: bool = False,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="admin/edit.html",
        context={
            "data": data,
            "brand": brand,
            "errors": errors or [],
            "from_campaign": from_campaign,
            "use_case_labels": USE_CASE_LABELS,
        },
        status_code=400 if errors else 200,
    )


@router.get("/admin", response_class=HTMLResponse)
def admin_home(request: Request, user: str = Depends(require_admin)):
    return templates.TemplateResponse(
        request=request, name="admin/list.html", context={"brands": db.list_brands()}
    )


@router.get("/admin/brands/new", response_class=HTMLResponse)
def admin_new_brand(request: Request, user: str = Depends(require_admin)):
    data: dict[str, Any] = {f: "" for f in PROFILE_TEXT_FIELDS}
    data.update(frequency=DEFAULT_FREQUENCY, use_cases=[])
    return _render_edit(request, data, None)


@router.post("/admin/brands/from-campaign", response_class=HTMLResponse)
async def admin_from_campaign(request: Request, user: str = Depends(require_admin)):
    form = await request.form()
    legal_name = str(form.get("legal_name") or "").strip()
    brand = db.find_brand_by_legal_name(legal_name) if legal_name else None
    existing = None
    if brand and brand["current_version_id"]:
        version = db.get_version(brand["current_version_id"])
        existing = version["data"] if version else None
    data = profile_from_campaign(form, existing)
    return _render_edit(request, data, brand, from_campaign=True)


@router.get("/admin/brands/{brand_id}/edit", response_class=HTMLResponse)
def admin_edit_brand(request: Request, brand_id: int, user: str = Depends(require_admin)):
    brand = _get_brand_or_404(brand_id)
    version = db.get_version(brand["current_version_id"])
    return _render_edit(request, version["data"] if version else {}, brand)


@router.post("/admin/brands/save")
async def admin_save_brand(request: Request, user: str = Depends(require_admin)):
    form = await request.form()
    brand_id_raw = str(form.get("brand_id") or "")
    brand = _get_brand_or_404(int(brand_id_raw)) if brand_id_raw else None
    data = profile_from_form(form)
    errors = validate_profile(data)
    if errors:
        return _render_edit(request, data, brand, errors)
    saved_id = db.save_brand(brand["id"] if brand else None, data)
    return RedirectResponse(f"/admin/brands/{saved_id}", status_code=303)


@router.get("/admin/brands/{brand_id}", response_class=HTMLResponse)
def admin_brand(request: Request, brand_id: int, user: str = Depends(require_admin)):
    brand = _get_brand_or_404(brand_id)
    current = db.get_version(brand["current_version_id"])
    published = (
        db.get_version(brand["published_version_id"]) if brand["published_version_id"] else None
    )
    if current is None:
        raise HTTPException(status_code=404, detail="Brand has no saved content.")
    urls = page_urls(request, brand["slug"])
    cta = suggested_cta(current["data"], urls)
    embed_snippet = (
        f'<div data-tendlc-form="{brand["slug"]}"></div>\n'
        f'<script src="{urls["embed_js"]}" async></script>'
    )
    return templates.TemplateResponse(
        request=request,
        name="admin/brand.html",
        context={
            "brand": brand,
            "data": current["data"],
            "current": current,
            "published": published,
            "urls": urls,
            "cta": cta,
            "cta_too_long": len(cta) > MAX_CTA_CHARS,
            "max_cta_chars": MAX_CTA_CHARS,
            "embed_snippet": embed_snippet,
            "consents": consent_options(current["data"]),
            "marketing_confirmation": (
                marketing_confirmation_text(current["data"])
                if includes_marketing(current["data"])
                else ""
            ),
            "versions": db.list_versions(brand_id),
            "submissions": db.list_submissions(brand_id, limit=50),
            "user": user,
        },
    )


@router.post("/admin/brands/{brand_id}/publish")
async def admin_publish(request: Request, brand_id: int, user: str = Depends(require_admin)):
    brand = _get_brand_or_404(brand_id)
    form = await request.form()
    attested_by = str(form.get("attested_by") or "").strip()
    if form.get("attest") != "yes" or not attested_by:
        raise HTTPException(
            status_code=400,
            detail="Confirm the customer reviewed and accepted the documents, and enter their name.",
        )
    db.publish_brand(brand["id"], attested_by)
    return RedirectResponse(f"/admin/brands/{brand_id}", status_code=303)


@router.post("/admin/brands/{brand_id}/unpublish")
def admin_unpublish(brand_id: int, user: str = Depends(require_admin)):
    brand = _get_brand_or_404(brand_id)
    db.unpublish_brand(brand["id"])
    return RedirectResponse(f"/admin/brands/{brand_id}", status_code=303)


@router.get("/admin/brands/{brand_id}/preview/{doc}", response_class=HTMLResponse)
def admin_preview(
    request: Request,
    brand_id: int,
    doc: str,
    version: Optional[int] = None,
    user: str = Depends(require_admin),
):
    brand = _get_brand_or_404(brand_id)
    if version is not None:
        selected = db.get_brand_version(brand_id, version)
    else:
        selected = db.get_version(brand["current_version_id"])
    if selected is None or doc not in ("privacy", "terms", "contact"):
        raise HTTPException(status_code=404)
    return _render_public(request, brand, selected, doc, preview=True)


@router.get("/admin/brands/{brand_id}/submissions.csv")
def admin_submissions_csv(brand_id: int, user: str = Depends(require_admin)):
    brand = _get_brand_or_404(brand_id)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        [
            "submitted_at_utc", "first_name", "last_name", "email", "phone", "message",
            "sms_service_consent", "sms_marketing_consent", "consent_text_shown",
            "document_version", "ip_address", "user_agent", "page_url",
        ]
    )
    for s in db.list_submissions(brand_id):
        agreed = {c["key"] for c in s["consents"] if c.get("agreed")}
        writer.writerow(
            [
                s["created_at"], s["first_name"], s["last_name"], s["email"], s["phone"],
                s["message"], "sms_service" in agreed, "sms_marketing" in agreed,
                " | ".join(c["text"] for c in s["consents"] if c.get("agreed")),
                s["document_version"], s["ip_address"], s["user_agent"], s["page_url"],
            ]
        )
    filename = f"{brand['slug']}-submissions.csv"
    return Response(
        out.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _get_brand_or_404(brand_id: int) -> dict[str, Any]:
    brand = db.get_brand(brand_id)
    if brand is None:
        raise HTTPException(status_code=404, detail="Brand not found.")
    return brand


# --------------------------------------------------------------------------
# Public pages
# --------------------------------------------------------------------------


def _published(slug: str) -> tuple[dict[str, Any], dict[str, Any]]:
    brand = db.get_brand_by_slug(slug)
    if not brand or not brand["published"] or not brand["published_version_id"]:
        raise HTTPException(status_code=404, detail="Not found.")
    version = db.get_version(brand["published_version_id"])
    if version is None:
        raise HTTPException(status_code=404, detail="Not found.")
    return brand, version


def _render_public(
    request: Request,
    brand: dict[str, Any],
    version: dict[str, Any],
    doc: str,
    preview: bool = False,
    embed: bool = False,
    errors: Optional[list[str]] = None,
    values: Optional[dict[str, Any]] = None,
    status_code: int = 200,
) -> HTMLResponse:
    data = version["data"]
    urls = page_urls(request, brand["slug"])
    response = templates.TemplateResponse(
        request=request,
        name=f"hosted/{doc}.html",
        context={
            "brand": brand,
            "data": data,
            "name": brand_name(data),
            "urls": urls,
            "effective_date": effective_date(version),
            "version": version,
            "consents": consent_options(data),
            "opt_out_keywords": OPT_OUT_KEYWORDS,
            "includes_marketing": includes_marketing(data),
            "includes_service": includes_service(data),
            "preview": preview,
            "embed": embed,
            "errors": errors or [],
            "values": values or {},
            "page_url": request.query_params.get("page", ""),
        },
        status_code=status_code,
    )
    if doc == "contact":
        response.headers["Content-Security-Policy"] = f"frame-ancestors {frame_ancestors(data)}"
    return response


@router.get("/p/{slug}/privacy", response_class=HTMLResponse)
def public_privacy(request: Request, slug: str):
    brand, version = _published(slug)
    return _render_public(request, brand, version, "privacy")


@router.get("/p/{slug}/terms", response_class=HTMLResponse)
def public_terms(request: Request, slug: str):
    brand, version = _published(slug)
    return _render_public(request, brand, version, "terms")


@router.get("/p/{slug}/contact", response_class=HTMLResponse)
def public_contact(request: Request, slug: str, embed: bool = False):
    brand, version = _published(slug)
    return _render_public(request, brand, version, "contact", embed=embed)


@router.post("/p/{slug}/contact", response_class=HTMLResponse)
async def public_contact_submit(request: Request, slug: str, embed: bool = False):
    brand, version = _published(slug)
    form = await request.form()
    values: dict[str, Any] = {
        k: str(form.get(k) or "").strip()
        for k in ("first_name", "last_name", "email", "phone", "message", "page_url")
    }
    consents = consent_options(version["data"])
    agreed = {c["key"] for c in consents if form.get(c["key"]) == "yes"}
    values["agreed"] = agreed

    # Honeypot field: real visitors never see or fill it.
    if form.get("company_website"):
        return _thanks(request, brand, version, embed, bool(agreed))

    errors = []
    if not values["first_name"] or not values["last_name"]:
        errors.append("Please enter your first and last name.")
    if not values["email"] and not values["phone"]:
        errors.append("Please enter an email address or phone number so we can reach you.")
    if values["email"] and not EMAIL_RE.match(values["email"]):
        errors.append("Please enter a valid email address.")
    phone = normalize_phone(values["phone"]) if values["phone"] else None
    if values["phone"] and phone is None:
        errors.append("Please enter a valid 10-digit US mobile number.")
    if agreed and not values["phone"]:
        errors.append("Please enter your mobile number to receive text messages.")
    if len(values["message"]) > 2000:
        errors.append("Please keep your message under 2,000 characters.")
    if errors:
        return _render_public(
            request, brand, version, "contact", embed=embed, errors=errors,
            values=values, status_code=400,
        )

    ip = client_ip(request)
    if rate_limited(ip):
        return _render_public(
            request, brand, version, "contact", embed=embed,
            errors=["Too many submissions. Please try again later."],
            values=values, status_code=429,
        )

    urls = page_urls(request, brand["slug"])
    db.add_submission(
        brand_id=brand["id"],
        document_version_id=version["id"],
        first_name=values["first_name"],
        last_name=values["last_name"],
        email=values["email"],
        phone=phone or "",
        message=values["message"],
        consents=[
            {
                "key": c["key"],
                "text": f"{c['text']} {links_text(urls)}",
                "agreed": c["key"] in agreed,
            }
            for c in consents
        ],
        ip_address=ip,
        user_agent=request.headers.get("user-agent", "")[:500],
        page_url=(values["page_url"] or request.headers.get("referer", ""))[:500],
    )
    return _thanks(
        request, brand, version, embed, bool(agreed), "sms_marketing" in agreed
    )


def _thanks(
    request: Request,
    brand: dict[str, Any],
    version: dict[str, Any],
    embed: bool,
    sms: bool,
    marketing: bool = False,
) -> HTMLResponse:
    response = templates.TemplateResponse(
        request=request,
        name="hosted/contact_thanks.html",
        context={
            "name": brand_name(version["data"]),
            "data": version["data"],
            "urls": page_urls(request, brand["slug"]),
            "embed": embed,
            "sms": sms,
            "marketing": marketing,
        },
    )
    response.headers["Content-Security-Policy"] = (
        f"frame-ancestors {frame_ancestors(version['data'])}"
    )
    return response


EMBED_JS = """(function () {
  var script = document.currentScript;
  var base = script.src.replace(/\\/embed\\.js(\\?.*)?$/, "");
  var origin = new URL(base).origin;
  var target = document.querySelector('[data-tendlc-form="%(slug)s"]');
  if (!target) {
    target = document.createElement("div");
    script.parentNode.insertBefore(target, script);
  }
  var frame = document.createElement("iframe");
  frame.src = base + "/contact?embed=true&page=" + encodeURIComponent(location.href);
  frame.title = "Contact form";
  frame.style.cssText = "width:100%%;border:0;min-height:640px;display:block;";
  target.appendChild(frame);
  window.addEventListener("message", function (event) {
    if (event.origin !== origin || event.source !== frame.contentWindow) return;
    if (event.data && typeof event.data.tendlcHeight === "number") {
      frame.style.minHeight = "0";
      frame.style.height = event.data.tendlcHeight + "px";
    }
  });
})();
"""


@router.get("/p/{slug}/embed.js")
def public_embed_js(slug: str):
    brand, _ = _published(slug)
    return Response(
        EMBED_JS % {"slug": brand["slug"]},
        media_type="application/javascript",
        headers={"Cache-Control": "public, max-age=300"},
    )
