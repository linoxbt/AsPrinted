"""Ask the model for fonts and widths, only after the built-in search ended in Needs your eyes.

The model sees two pictures and a list of choices. It can only answer with fonts and widths from that list, the
bench checks every plan again with valid_plan(), and engine/stamp.py alone decides the stamp.
"""
import base64
import json
from pathlib import Path

import anthropic
import httpx

GATEWAY_LIST = "http://sprite.internal/v1/gateway/list"
MODEL = "claude-opus-5-6"
MAX_PLANS = 4


class SuggestError(RuntimeError):
    pass


def gateway():
    """The Anthropic connector's address on this Sprite. The gateway adds the key; none is kept here."""
    try:
        reply = httpx.get(GATEWAY_LIST, params={"provider": "anthropic"}, timeout=20)
        reply.raise_for_status()
    except httpx.HTTPError as e:
        raise SuggestError(f"The keeper could not find its Anthropic connector: {e}") from e
    for c in reply.json().get("connections", []):
        if c.get("provider") == "anthropic" and c.get("gateway_base_url"):
            return c["gateway_base_url"]
    raise SuggestError("The Anthropic connector is not connected to this Sprite.")


def schema(missing, fonts, widths):
    pick = {"type": "object", "additionalProperties": False, "required": ["face", "family", "width"],
            "properties": {"face": {"type": "string", "enum": list(missing)},
                           "family": {"type": "string", "enum": list(fonts)},
                           "width": {"type": "integer", "enum": list(widths)}}}
    plan = {"type": "object", "additionalProperties": False, "required": ["fonts"],
            "properties": {"fonts": {"type": "array", "items": pick}}}
    return {"type": "object", "additionalProperties": False, "required": ["plans"],
            "properties": {"plans": {"type": "array", "items": plan}}}


def png(path):
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                         "data": base64.standard_b64encode(Path(path).read_bytes()).decode()}}


def ask(hidden_picture, plain_page, receipt, choices):
    """Up to four plans in the engine's own shape: {"fonts": {face: [family, width]}}."""
    missing = receipt.get("missing_fonts") or []
    if not missing:
        raise SuggestError("No fonts are missing, so there is nothing for the model to suggest.")
    before = receipt.get("before", {}).get("page_one") or {}
    after = (receipt.get("after") or {}).get("page_one") or {}
    text = (
        "The first picture is a small picture of page one that Microsoft Publisher saved inside an old .pub file. "
        "The second is the same page after LibreOffice converted the file. Some fonts the file uses are not "
        f"installed, so LibreOffice drew them with other fonts. Missing fonts: {', '.join(missing)}.\n\n"
        f"Picture match before any repair: {before.get('score')}. Best match after the built-in search of "
        f"{receipt.get('tries')} tries: {after.get('score', 'none kept')}. The stamp is still Needs your eyes.\n\n"
        "Suggest up to four plans. Each plan maps every missing font to one installed font and a width in percent, "
        "chosen so the converted text takes the same space and look as in the saved picture. Look at line "
        "lengths, where text wraps, and whether each font has serifs or is narrow. Order the plans best first."
    )
    try:
        client = anthropic.Anthropic(base_url=gateway(), api_key="added-by-the-fly-gateway", timeout=120, max_retries=2)
        reply = client.messages.create(
            model=MODEL, max_tokens=4000, output_config={
                "effort": "medium", "format": {"type": "json_schema", "schema": schema(missing, choices["fonts"], choices["widths"])}},
            messages=[{"role": "user", "content": [png(hidden_picture), png(plain_page), {"type": "text", "text": text}]}])
    except anthropic.APIStatusError as e:
        raise SuggestError(f"The model refused the request with status {e.status_code}.") from e
    except anthropic.APIConnectionError as e:
        raise SuggestError("The model could not be reached through the connector.") from e
    if reply.stop_reason != "end_turn":
        raise SuggestError(f"The model stopped without a usable answer ({reply.stop_reason}).")
    raw = json.loads(next(b.text for b in reversed(reply.content) if b.type == "text"))
    plans = [{"fonts": {p["face"]: [p["family"], p["width"]] for p in plan["fonts"]}} for plan in raw["plans"]]
    return plans[:MAX_PLANS], {"input_tokens": reply.usage.input_tokens, "output_tokens": reply.usage.output_tokens}
