import os
import json
import uuid
import markdown
import time
import logging
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, Request, Form, UploadFile, File, BackgroundTasks
from fastapi.responses import (
    HTMLResponse,
    StreamingResponse,
    PlainTextResponse,
    JSONResponse,
)
from fastapi.templating import Jinja2Templates
from openai import AsyncOpenAI
from dotenv import load_dotenv

import access
import ai_utils
import db
import hosted
import prompts
from schemas import CampaignDetails, CampaignAttributes

load_dotenv()

# Set up logging
LOG_LEVEL = logging.DEBUG if os.getenv("DEBUG", "false").lower() == "true" else logging.INFO
logging.basicConfig(level=LOG_LEVEL)
logger = logging.getLogger(__name__)

AI_BASE_URL = os.getenv("AI_BASE_URL", "http://localhost:11434/v1")
AI_API_KEY = os.getenv("AI_API_KEY", "ollama")
AI_MODEL = os.getenv("AI_MODEL", "llama3")
ENABLE_CHAT_WIDGET = os.getenv("ENABLE_CHAT_WIDGET", "false").lower() == "true"

app = FastAPI()
client = AsyncOpenAI(base_url=AI_BASE_URL, api_key=AI_API_KEY)
templates = Jinja2Templates(directory="templates")

db.init_db()
app.include_router(hosted.router)


@app.middleware("http")
async def restrict_private_pages(request: Request, call_next):
    blocked = access.check_access(request, access.ALLOWED_NETWORKS)
    if blocked is not None:
        return blocked
    return await call_next(request)


@app.get("/healthz", response_class=PlainTextResponse)
async def healthz():
    return "ok"

# Required warnings for restricted (allowed, but extra-scrutiny) campaign attributes.
DIRECT_LENDING_WARNING = (
    "Direct Lending is declared. Carriers allow this only for a lender messaging about its "
    "own (first-party) loan products. Third-party loan offers, payday/short-term high-interest "
    "loans, debt consolidation, and credit repair are prohibited. Expect additional vetting "
    "scrutiny and be ready to show the brand is the licensed lender that collected consent. "
    "Keep it set to Yes whenever the brand does any direct lending or loan arrangement, even "
    "if this campaign's messages are not about loans."
)
AGE_GATED_WARNING = (
    "Age-Gated Content is declared. The opt-in flow must include a real age-verification step "
    "(e.g., date-of-birth entry, 21+ for alcohol), not just a self-declared checkbox, and messages "
    "may only go to verified adults. Tobacco/vape, cannabis/CBD, and firearms remain prohibited "
    "on 10DLC regardless of age gating. Expect additional vetting scrutiny."
)


# TCR accepts up to 5 sample messages. Each selected use case needs at least one
# sample showcasing it, with a floor of 2. Mirrored in templates/index.html.
MIN_SAMPLE_MESSAGES = 2
MAX_SAMPLE_MESSAGES = 5


def required_sample_count(num_use_cases: int) -> int:
    return min(MAX_SAMPLE_MESSAGES, max(MIN_SAMPLE_MESSAGES, num_use_cases))


def unreachable_page_warning(url: str, error: str) -> str:
    return (
        f"Could not open {url} ({error}) so it was not checked. Carrier reviewers "
        "open every link in the CTA: make sure it is publicly reachable and that the "
        "live page shows the same disclosure your CTA describes (brand name, message "
        "types, message frequency, message and data rates, Reply HELP / Reply STOP, "
        "and Privacy Policy and Terms links). Linked terms must include HELP and STOP "
        "instructions for this brand's program."
    )


def campaign_attribute_warnings(attrs: CampaignAttributes) -> List[str]:
    warnings = []
    if attrs.direct_lending:
        warnings.append(DIRECT_LENDING_WARNING)
    if attrs.age_gated:
        warnings.append(AGE_GATED_WARNING)
    return warnings


# Background task states
brand_tasks: Dict[str, Any] = {}
campaign_tasks: Dict[str, Any] = {}


@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"enable_chat": ENABLE_CHAT_WIDGET}
    )


@app.get("/docs/{doc_name}", response_class=HTMLResponse)
async def serve_doc(request: Request, doc_name: str):
    try:
        safe_name = os.path.basename(doc_name)
        if not safe_name.endswith(".md"):
            safe_name += ".md"

        file_path = os.path.join("docs", safe_name)
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()

        html_content = markdown.markdown(text)
        title = safe_name.replace("_", " ").replace(".md", "").title()
        return templates.TemplateResponse(
            request=request,
            name="doc_view.html",
            context={
                "content": html_content,
                "title": title,
                "raw_text": text,
                "filename": safe_name.replace(".md", ""),
            },
        )
    except Exception:
        return HTMLResponse("Not found.", status_code=404)


@app.post("/evaluate/brand", response_class=HTMLResponse)
async def evaluate_brand(
    background_tasks: BackgroundTasks,
    request: Request,
    legal_name: str = Form(...),
    dba_name: Optional[str] = Form(None),
    legal_form: str = Form(...),
    country_of_registration: str = Form(...),
    ein: str = Form(...),
    tax_id_issuing_country: str = Form(...),
    alt_business_id_type: str = Form(...),
    alt_business_id: Optional[str] = Form(None),
    address: str = Form(...),
    website_url: str = Form(...),
    privacy_policy_url: str = Form(...),
    terms_and_conditions_url: str = Form(...),
    stock_symbol: Optional[str] = Form(None),
    stock_exchange: Optional[str] = Form(None),
    contact_first_name: str = Form(...),
    contact_last_name: str = Form(...),
    contact_email: str = Form(...),
    contact_phone: str = Form(...),
):
    task_id = str(uuid.uuid4())
    brand_tasks[task_id] = {"status": "Initializing...", "progress": 0, "results": []}

    async def run_analysis():
        urls = [privacy_policy_url]
        if terms_and_conditions_url != privacy_policy_url:
            urls.append(terms_and_conditions_url)

        logger.debug(f"Starting brand analysis task {task_id}")

        for i, url in enumerate(urls):
            doc_type = "Privacy Policy" if i == 0 else "Terms & Conditions"
            brand_tasks[task_id]["status"] = f"Fetching {doc_type}..."
            try:
                website_text = await ai_utils.fetch_document_text(
                    url, follow_privacy_link=(i == 0)
                )
            except ai_utils.ScrapeError as e:
                logger.debug(f"Fetch failed for {doc_type}: {e}")
                brand_tasks[task_id]["results"].append(
                    {
                        "doc_type": doc_type,
                        "status": "Rejected",
                        "feedback": f"Could not read the {doc_type}: {e}",
                    }
                )
                continue

            async def on_progress(status, progress):
                total_progress = (i * 100 + progress) // len(urls)
                brand_tasks[task_id]["status"] = f"[{doc_type}] {status}"
                brand_tasks[task_id]["progress"] = total_progress

            brand_name = legal_name + (f" (DBA {dba_name})" if dba_name else "")
            if i == 0:
                result_raw = await ai_utils.analyze_brand_compliance(
                    website_text, brand_name, website_url, on_progress
                )
            else:
                result_raw = await ai_utils.analyze_tos_compliance(
                    website_text, brand_name, on_progress
                )

            try:
                result = json.loads(result_raw)
                if not isinstance(result, dict):
                    result = {
                        "status": "Rejected",
                        "feedback": f"AI error: Got {type(result).__name__}",
                    }
                result["doc_type"] = doc_type
                brand_tasks[task_id]["results"].append(result)
            except Exception as e:
                brand_tasks[task_id]["results"].append(
                    {
                        "doc_type": doc_type,
                        "status": "Rejected",
                        "feedback": f"Error: {e}",
                    }
                )

        brand_tasks[task_id]["status"] = "Checking website content..."
        brand_name = legal_name + (f" (DBA {dba_name})" if dba_name else "")
        try:
            site_text = await ai_utils.fetch_document_text(website_url)
            site_raw = await ai_utils.analyze_website_content(
                site_text, brand_name, website_url
            )
            try:
                site_result = json.loads(site_raw)
                if not isinstance(site_result, dict):
                    raise ValueError("unexpected AI response shape")
            except Exception as e:
                site_result = {"status": "Rejected", "feedback": f"AI error: {e}"}
        except ai_utils.ScrapeError as e:
            site_result = {
                "status": "Not Checked",
                "feedback": (
                    f"Could not read the website ({e}). Reviewers will visit it: make sure "
                    "it is public, clearly represents this brand, and has no prohibited "
                    "content (SHAFT-C, high-risk financial, gambling, crypto) anywhere on it."
                ),
            }
        site_result["doc_type"] = "Website Content"
        brand_tasks[task_id]["results"].append(site_result)

        brand_tasks[task_id]["progress"] = 100
        logger.debug(f"Brand analysis task {task_id} completed.")

    background_tasks.add_task(run_analysis)
    return templates.TemplateResponse(
        request=request,
        name="partials/brand_polling.html",
        context={"task_id": task_id}
    )


@app.get("/evaluate/brand/status/{task_id}", response_class=HTMLResponse)
async def evaluate_brand_status(request: Request, task_id: str):
    task = brand_tasks.get(task_id)
    if not task:
        return HTMLResponse("Not found", status_code=404)

    if task["progress"] == 100 and task["results"]:
        return templates.TemplateResponse(
            request=request,
            name="partials/brand_report_multi.html",
            context={"results": task["results"]},
        )

    return templates.TemplateResponse(
        request=request,
        name="partials/brand_progress.html",
        context={
            "task_id": task_id,
            "status": task["status"],
            "progress": task["progress"],
        },
    )


@app.post("/evaluate/campaign", response_class=HTMLResponse)
async def evaluate_campaign(
    background_tasks: BackgroundTasks,
    request: Request,
    display_name: str = Form(...),
    vertical: str = Form(...),
    selected_use_cases: List[str] = Form([]),
    is_high_volume: str = Form("no"),
    description: str = Form(...),
    cta_flow: str = Form(...),
    sample_message_1: str = Form(...),
    sample_message_2: str = Form(...),
    sample_message_3: Optional[str] = Form(None),
    sample_message_4: Optional[str] = Form(None),
    sample_message_5: Optional[str] = Form(None),
    embedded_link_sample: Optional[str] = Form(None),
    subscriber_opt_in: str = Form(...),
    opt_in_keyword: Optional[str] = Form(None),
    opt_in_message: Optional[str] = Form(None),
    subscriber_opt_out: str = Form(...),
    opt_out_keyword: Optional[str] = Form(None),
    opt_out_message: Optional[str] = Form(None),
    subscriber_help: str = Form(...),
    help_keyword: Optional[str] = Form(None),
    help_message: Optional[str] = Form(None),
    number_pooling: str = Form(...),
    direct_lending: str = Form(...),
    embedded_link: str = Form(...),
    embedded_phone: str = Form(...),
    affiliate_marketing: str = Form(...),
    age_gated: str = Form(...),
):
    task_id = str(uuid.uuid4())
    campaign_tasks[task_id] = {
        "status": "Initializing...",
        "progress": 0,
        "result": None,
    }

    async def run_campaign_analysis():
        messages = [
            m
            for m in [
                sample_message_1,
                sample_message_2,
                sample_message_3,
                sample_message_4,
                sample_message_5,
            ]
            if m
        ]

        attrs = CampaignAttributes(
            subscriber_opt_in=subscriber_opt_in.lower() == "yes",
            opt_in_keyword=opt_in_keyword,
            opt_in_message=opt_in_message,
            subscriber_opt_out=subscriber_opt_out.lower() == "yes",
            opt_out_keyword=opt_out_keyword,
            opt_out_message=opt_out_message,
            subscriber_help=subscriber_help.lower() == "yes",
            help_keyword=help_keyword,
            help_message=help_message,
            number_pooling=number_pooling.lower() == "yes",
            direct_lending=direct_lending.lower() == "yes",
            embedded_link=embedded_link.lower() == "yes",
            embedded_phone=embedded_phone.lower() == "yes",
            affiliate_marketing=affiliate_marketing.lower() == "yes",
            age_gated=age_gated.lower() == "yes",
        )

        details = CampaignDetails(
            display_name=display_name,
            vertical=vertical,
            selected_use_cases=selected_use_cases,
            is_high_volume=is_high_volume.lower() == "yes",
            description=description,
            cta_flow=cta_flow,
            sample_messages=messages,
            embedded_link_sample=embedded_link_sample,
            attributes=attrs,
        )

        all_msgs = list(details.sample_messages)
        if details.attributes.opt_in_message:
            all_msgs.append(f"OPT-IN: {details.attributes.opt_in_message}")
        if details.attributes.opt_out_message:
            all_msgs.append(f"OPT-OUT: {details.attributes.opt_out_message}")
        if details.attributes.help_message:
            all_msgs.append(f"HELP: {details.attributes.help_message}")

        if not details.selected_use_cases:
            use_case_str = "None selected"
        elif len(details.selected_use_cases) == 1:
            use_case_str = details.selected_use_cases[0]
        else:
            use_case_str = f"{'Mixed' if details.is_high_volume else 'Low Volume Mixed'} ({', '.join(details.selected_use_cases)})"

        required_samples = required_sample_count(len(details.selected_use_cases))
        if len(details.sample_messages) < required_samples:
            campaign_tasks[task_id]["result"] = {
                "status": "Rejected",
                "feedback": (
                    f"{len(details.selected_use_cases)} use case(s) selected, so at least "
                    f"{required_samples} sample messages are required (one showcasing each "
                    f"use case), but {len(details.sample_messages)} were provided."
                ),
                "warnings": campaign_attribute_warnings(details.attributes),
            }
            campaign_tasks[task_id]["progress"] = 100
            return

        async def on_progress(status, progress):
            campaign_tasks[task_id]["status"] = status
            campaign_tasks[task_id]["progress"] = progress

        await on_progress("Fetching pages linked in the CTA...", 5)
        linked_pages, failed_pages = await ai_utils.fetch_linked_pages(
            ai_utils.extract_urls(details.cta_flow)
        )

        result_raw = await ai_utils.lint_campaign_messages(
            details.display_name,
            details.vertical,
            use_case_str,
            details.description,
            details.cta_flow,
            "\n---\n".join(all_msgs),
            details.attributes.model_dump(),
            on_progress,
            linked_pages,
            details.attributes.opt_out_keyword or "",
        )

        try:
            result = json.loads(result_raw)
            if not isinstance(result, dict):
                raise ValueError("unexpected AI response shape")
        except Exception:
            result = {
                "status": "Rejected",
                "feedback": f"AI Error: {result_raw}",
            }
        # Rule checks that don't need the model; they override an AI approval.
        rule_issues = []
        shorteners = ai_utils.find_url_shorteners(
            details.sample_messages + [details.embedded_link_sample or ""]
        )
        if shorteners:
            rule_issues.append(
                f"URL shortener(s) not allowed: {', '.join(shorteners)}. Use full links on "
                "your own branded domain."
            )
        if details.attributes.subscriber_opt_out:
            issue = ai_utils.opt_out_keyword_issue(details.attributes.opt_out_keyword or "")
            if issue:
                rule_issues.append(issue)
        if rule_issues:
            result["status"] = "Rejected"
            result["feedback"] = " ".join(rule_issues + [str(result.get("feedback", ""))]).strip()

        result["warnings"] = campaign_attribute_warnings(details.attributes) + [
            unreachable_page_warning(url, error) for url, error in failed_pages
        ]
        campaign_tasks[task_id]["result"] = result

        campaign_tasks[task_id]["progress"] = 100

    background_tasks.add_task(run_campaign_analysis)
    return templates.TemplateResponse(
        request=request,
        name="partials/campaign_polling.html", 
        context={"task_id": task_id}
    )


@app.get("/evaluate/campaign/status/{task_id}", response_class=HTMLResponse)
async def evaluate_campaign_status(request: Request, task_id: str):
    task = campaign_tasks.get(task_id)
    if not task:
        return HTMLResponse("Not found", status_code=404)

    if task["progress"] == 100 and task["result"]:
        result = task["result"]
        return templates.TemplateResponse(
            request=request,
            name="partials/report_item.html",
            context={
                "title": "Campaign Compliance Vetting",
                "status": result.get("status", "Rejected"),
                "feedback": result.get("feedback", "Review required."),
                "warnings": result.get("warnings", []),
            },
        )

    return templates.TemplateResponse(
        request=request,
        name="partials/campaign_progress.html",
        context={
            "task_id": task_id,
            "status": task["status"],
            "progress": task["progress"],
        },
    )


@app.post("/assist/attribute-message/{attr_type}")
async def assist_attribute_message(request: Request, attr_type: str):
    form_data = await request.form()
    display_name = str(form_data.get("display_name") or "Brand")
    opt_in = str(form_data.get("subscriber_opt_in_keyword") or "START")
    opt_out = str(form_data.get("subscriber_opt_out_keyword") or "STOP")
    help_kw = str(form_data.get("subscriber_help_keyword") or "HELP")
    message = await ai_utils.assist_keyword_message(
        attr_type,
        display_name,
        opt_in,
        opt_out,
        help_kw,
        support_email=str(form_data.get("contact_email") or ""),
        support_phone=str(form_data.get("contact_phone") or ""),
        website=str(form_data.get("website_url") or ""),
    )
    return PlainTextResponse(message)


@app.post("/evaluate/opt-in", response_class=HTMLResponse)
async def evaluate_opt_in(
    request: Request,
    cta_flow: str = Form(...),
    opt_in_file: Optional[UploadFile] = File(None),
    opt_in_url: Optional[str] = Form(None),
):
    if opt_in_file and opt_in_file.filename:
        content = await opt_in_file.read()
        result_raw = await ai_utils.analyze_opt_in_image(content, cta_flow)
    elif opt_in_url:
        result_raw = await ai_utils.analyze_opt_in_web_form(opt_in_url, cta_flow)
    else:
        return templates.TemplateResponse(
            request=request,
            name="partials/report_item.html",
            context={
                "title": "Opt-In Proof Vetting",
                "status": "Rejected",
                "feedback": "Provide upload or URL.",
            },
        )

    try:
        result = json.loads(result_raw)
    except Exception:
        result = {"status": "Rejected", "feedback": f"AI Error: {result_raw}"}

    return templates.TemplateResponse(
        request=request,
        name="partials/report_item.html",
        context={
            "title": "Opt-In Proof Vetting",
            "status": result.get("status", "Rejected"),
            "feedback": result.get("feedback", "Manual review recommended."),
        },
    )


@app.get("/chat-stream")
async def chat_stream(request: Request, message: Optional[str] = None):
    if not message:
        return StreamingResponse(iter([]), media_type="text/event-stream")

    async def event_generator():
        start_time = time.perf_counter()
        token_count = 0
        try:
            response = await client.chat.completions.create(
                model=AI_MODEL,
                messages=[
                    {"role": "system", "content": prompts.SYSTEM_CHAT_PROMPT},
                    {"role": "user", "content": message},
                ],
                stream=True,
                stream_options={"include_usage": True},
                **ai_utils.reasoning_kwargs(),
            )
            async for chunk in response:
                # Handle usage if present in the final chunk
                if hasattr(chunk, 'usage') and chunk.usage:
                    duration = time.perf_counter() - start_time
                    usage = chunk.usage
                    prompt_tokens = usage.prompt_tokens
                    completion_tokens = usage.completion_tokens
                    logger.debug(
                        f"Stream Statistics ({AI_MODEL}): "
                        f"Duration: {duration:.2f}s, "
                        f"Prompt Tokens: {prompt_tokens}, "
                        f"Completion Tokens: {completion_tokens}, "
                        f"Eval Rate: {completion_tokens / duration:.2f} t/s"
                    )
                
                if chunk.choices and chunk.choices[0].delta.content:
                    token_count += 1
                    yield f"event: message\ndata: {json.dumps({'content': chunk.choices[0].delta.content})}\n\n"
            
            # Final stats if usage wasn't included or for general tracking
            duration = time.perf_counter() - start_time
            if token_count > 0:
                logger.debug(
                    f"Stream Finished ({AI_MODEL}): "
                    f"Duration: {duration:.2f}s, "
                    f"Estimated Chunks/Tokens: {token_count}, "
                    f"Estimated Rate: {token_count / duration:.2f} t/s"
                )
            
            yield f"event: message\ndata: {json.dumps({'content': '[DONE]'})}\n\n"
        except Exception as e:
            duration = time.perf_counter() - start_time
            logger.error(f"Stream Error ({AI_MODEL}) after {duration:.2f}s: {e}")
            yield f"event: message\ndata: {json.dumps({'content': f'Error: {e}'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.post("/assist/use-case")
async def assist_use_case_endpoint(request: Request):
    form_data = await request.form()
    return PlainTextResponse(
        await ai_utils.assist_use_case(
            current_text=str(form_data.get("description") or ""),
            display_name=str(form_data.get("display_name") or ""),
            vertical=str(form_data.get("vertical") or ""),
            use_cases=[str(u) for u in form_data.getlist("selected_use_cases")],
        )
    )


@app.post("/assist/cta")
async def assist_cta_endpoint(
    cta_flow: str = Form(""),
    display_name: str = Form(""),
    website_url: str = Form(""),
    privacy_policy_url: str = Form(""),
    terms_and_conditions_url: str = Form(""),
    description: str = Form(""),
):
    return PlainTextResponse(
        await ai_utils.assist_cta(
            current_text=cta_flow,
            display_name=display_name,
            website=website_url,
            privacy_policy_url=privacy_policy_url,
            terms_url=terms_and_conditions_url,
            description=description,
        )
    )


@app.post("/assist/messages")
async def assist_messages_endpoint(request: Request):
    form_data = await request.form()
    display_name = str(form_data.get("display_name") or "Brand")
    vertical = str(form_data.get("vertical") or "Other")
    description = str(form_data.get("description") or "")
    opt_in = str(form_data.get("subscriber_opt_in_keyword") or "START")
    opt_out = str(form_data.get("subscriber_opt_out_keyword") or "STOP")
    help_kw = str(form_data.get("subscriber_help_keyword") or "HELP")
    embedded_link = str(form_data.get("embedded_link") or "no").upper()
    embedded_phone = str(form_data.get("embedded_phone") or "no").upper()
    use_cases = [str(u) for u in form_data.getlist("selected_use_cases")]

    raw_json = await ai_utils.assist_messages(
        display_name,
        vertical,
        use_cases,
        description,
        opt_in,
        opt_out,
        help_kw,
        embedded_link,
        embedded_phone,
    )
    try:
        return JSONResponse(content=json.loads(raw_json))
    except Exception:
        return JSONResponse(content=[raw_json] + [""] * 4)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
