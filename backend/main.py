"""
ZeroCharge FastAPI backend — reasoning engine for email parsing via Amazon Nova 2 Lite.
Credentials: use local env only (~/.aws/credentials). No hardcoded secrets.
"""

import asyncio
import json
import logging
import re
from datetime import date, datetime
from typing import Any

import boto3
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent import run_exhumation_agent

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class EmailRequest(BaseModel):
    """Request body for /api/parse-email."""
    raw_email_text: str

class ExtractedTrialData(BaseModel):
    """Structured result of email parsing, including computed days until cancellation."""
    vendor_name: str
    monthly_cost: float
    cancellation_url: str
    trial_end_date: str
    days_until_cancellation: int  # 0 = expires today; -1 = could not parse

class ExhumeRequest(BaseModel):
    """Request body for /api/exhume."""
    target_url: str

# ---------------------------------------------------------------------------
# App and CORS
# ---------------------------------------------------------------------------

app = FastAPI(
    title="ZeroCharge API",
    description="Email parsing and subscription extraction via Amazon Nova 2 Lite.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Bedrock client (lazy, uses ~/.aws/credentials — no hardcoded keys)
# ---------------------------------------------------------------------------

_bedrock_client: Any = None

def get_bedrock_client():
    global _bedrock_client
    if _bedrock_client is None:
        _bedrock_client = boto3.client("bedrock-runtime", region_name="us-east-1")
    return _bedrock_client

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def strip_markdown_json(raw: str) -> str:
    """Remove markdown code fences so json.loads() can parse cleanly."""
    text = raw.strip()
    fence = "`" * 3
    pattern = r"^" + fence + r"(?:json)?\s*\n?(.*?)\n?" + fence + r"\s*$"
    match = re.match(pattern, text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text


def compute_days_until(trial_end_date: str, raw_email_text: str) -> int:
    """
    Return 0 if trial ends today, (days - 1) to cancel one day prior,
    or -1 if unparseable.
    Handles both absolute dates and relative strings like '7 days' / 'in 7 days'.
    """
    combined = trial_end_date.lower() + " " + raw_email_text.lower()

    # Plain-English "today"
    if "today" in combined:
        return 0

    # ✅ Relative: "7 days", "in 7 days", "7 days from now", "7-day trial"
    relative_match = re.search(r"\b(\d+)\s*[-\s]?day", trial_end_date.lower())
    if relative_match:
        total_days = int(relative_match.group(1))
        return max(0, total_days - 1)  # cancel one day before charge

    # Absolute date formats
    for fmt in ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y", "%m/%d/%Y"):
        try:
            end = datetime.strptime(trial_end_date, fmt).date()
            days_left = (end - date.today()).days
            return max(0, days_left - 1)  # cancel one day before charge
        except ValueError:
            continue

    return -1


def invoke_nova_extract(raw_email_text: str) -> str:
    """
    Synchronous Bedrock call — run via asyncio.to_thread to avoid blocking.
    Returns raw LLM text (may contain markdown-fenced JSON).
    """
    client = get_bedrock_client()
    model_id = "us.amazon.nova-2-lite-v1:0"

    system_prompt = (
        "You are an expert data extractor. Your only job is to read the user's email text "
        "and return a single valid JSON object with exactly these keys: "
        '"vendor_name" (string), "monthly_cost" (number, e.g. 14.99), '
        '"cancellation_url" (string), and "trial_end_date" (string, e.g. "YYYY-MM-DD", '
        '"today", or the exact date phrase mentioned). '
        "Return ONLY that JSON. No explanation, no markdown, no other text."
    )
    user_prompt = f"Extract subscription data from this email:\n\n{raw_email_text}"

    request_payload = {
        "modelId": model_id,
        "messages": [{"role": "user", "content": [{"text": user_prompt}]}],
        "system": [{"text": system_prompt}],
        "inferenceConfig": {"maxTokens": 1024, "temperature": 0.0},
    }

    response = client.converse(**request_payload)
    output_message = response.get("output", {}).get("message", {})
    content_blocks = output_message.get("content", [])

    if not content_blocks:
        raise ValueError("Bedrock response had no content in output.message.content")
    text_block = content_blocks[0]
    if "text" not in text_block:
        raise ValueError("Bedrock response content block had no 'text' key")

    return text_block["text"]

# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/")
def health_check() -> dict[str, str]:
    return {"status": "ZeroCharge API is secure and online"}


@app.post("/api/parse-email", response_model=ExtractedTrialData)
async def parse_email(body: EmailRequest) -> ExtractedTrialData:
    """
    Parse a trial/welcome email with Amazon Nova 2 Lite.
    Returns structured vendor + subscription data including days_until_cancellation.
    The frontend owns orchestration — no background tasks are fired here.
    """
    raw_text = body.raw_email_text

    try:
        # 1. Call LLM in a thread so the event loop stays unblocked
        llm_raw_response = await asyncio.to_thread(invoke_nova_extract, raw_text)

        # 2. Strip markdown fences and parse JSON
        json_str = strip_markdown_json(llm_raw_response)
        parsed = json.loads(json_str)

        # 3. Extract fields
        vendor_name = str(parsed["vendor_name"]).strip()
        monthly_cost = float(parsed["monthly_cost"])
        cancellation_url = str(parsed["cancellation_url"]).strip()
        trial_end_date = str(parsed.get("trial_end_date", "Unknown")).strip()

        # 4. Compute days remaining — 0 means the frontend should fire the agent
        days = compute_days_until(trial_end_date, raw_text)
        logger.info(
            "Parsed email: vendor=%s cost=%.2f days_until_cancellation=%d",
            vendor_name, monthly_cost, days,
        )

        return ExtractedTrialData(
            vendor_name=vendor_name,
            monthly_cost=monthly_cost,
            cancellation_url=cancellation_url,
            trial_end_date=trial_end_date,
            days_until_cancellation=days,
        )

    except json.JSONDecodeError as e:
        logger.exception("LLM response was not valid JSON after strip: %s", e)
        raise HTTPException(status_code=500, detail="Could not parse extraction result.") from e
    except (KeyError, TypeError, ValueError) as e:
        logger.exception("Extracted JSON did not match schema: %s", e)
        raise HTTPException(status_code=500, detail="Extraction result was invalid.") from e
    except Exception as e:
        logger.exception("Bedrock converse call failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Extraction failed: {str(e)}") from e


@app.post("/api/exhume")
async def exhume_subscription(body: ExhumeRequest) -> dict[str, str]:
    """
    Await the Nova Act Playwright agent to cancel a subscription.
    Blocks until the agent completes (~20s) and returns {"status": "success"} on success.
    The frontend fires this endpoint only when days_until_cancellation == 0.
    """
    logger.info("Exhume requested for: %s", body.target_url)
    result = await run_exhumation_agent(body.target_url)

    if result.get("status") != "success":
        raise HTTPException(
            status_code=500,
            detail=result.get("message", "Exhumation agent failed."),
        )

    logger.info("Exhumation succeeded for: %s", body.target_url)
    return result