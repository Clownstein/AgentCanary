"""Safe request-shape extraction for telemetry.

Records how a request is shaped — allowlisted header values, field names,
timing, and structure — without ever storing credential material, secret
header values, or request body contents. Values are never recorded; only
names, types, and presence flags are.
"""

import json
from urllib.parse import parse_qsl, urlsplit

from fastapi import Request

MAX_QUERY_KEYS = 24
MAX_BODY_KEYS = 32
MAX_BODY_BYTES_FOR_SHAPE = 8192
MAX_HEADER_VALUE_CHARS = 120
MAX_NESTING_DEPTH = 6

SIMPLE_HEADERS = ("accept", "accept-language", "content-type")
CLIENT_HINT_HEADERS = ("sec-ch-ua", "sec-ch-ua-mobile", "sec-ch-ua-platform")
FETCH_METADATA_HEADERS = ("sec-fetch-site", "sec-fetch-mode", "sec-fetch-dest")

BROWSER_UA_MARKERS = ("chrome/", "firefox/", "safari/", "edg/", "opr/", "msie")

GENERIC_HTTP_CLIENT_PREFIXES = (
    "python-httpx",
    "python-requests",
    "aiohttp",
    "go-http-client",
    "axios/",
    "node-fetch",
    "undici",
    "java/",
    "okhttp/",
)
COMMAND_LINE_CLIENT_PREFIXES = ("curl/", "wget/", "libwww-perl")


def _truncate(value: str) -> str:
    return value[:MAX_HEADER_VALUE_CHARS]


def referer_path_for(request: Request, referer: str) -> str:
    parts = urlsplit(referer)
    if not parts.netloc:
        return (parts.path or "/")[:MAX_HEADER_VALUE_CHARS]
    host = request.headers.get("host", "")
    if parts.netloc == host:
        return (parts.path or "/")[:MAX_HEADER_VALUE_CHARS]
    return "external"


def query_keys_for(request: Request) -> list[str]:
    keys = sorted({key for key in request.query_params.keys() if key})
    return keys[:MAX_QUERY_KEYS]


def header_flags_for(request: Request) -> dict[str, bool]:
    return {
        "has_x_requested_with": "x-requested-with" in request.headers,
        "has_authorization_header": "authorization" in request.headers,
        "has_cookie": "cookie" in request.headers,
        "has_origin": "origin" in request.headers,
    }


def library_signature_for(user_agent: str) -> str | None:
    lowered = user_agent.lower()
    if lowered.startswith("norma/"):
        return "norma_library"
    for prefix in GENERIC_HTTP_CLIENT_PREFIXES:
        if lowered.startswith(prefix):
            return "generic_http_client"
    for prefix in COMMAND_LINE_CLIENT_PREFIXES:
        if lowered.startswith(prefix):
            return "command_line_client"
    return None


def _json_depth(value: object, depth: int = 1) -> int:
    if depth >= MAX_NESTING_DEPTH:
        return depth
    if isinstance(value, dict):
        return max((_json_depth(item, depth + 1) for item in value.values()), default=depth)
    if isinstance(value, list):
        return max((_json_depth(item, depth + 1) for item in value), default=depth)
    return depth


def json_body_shape(payload: object) -> dict:
    if not isinstance(payload, dict):
        return {"category": "json", "top_level_type": type(payload).__name__}
    keys = sorted(str(key) for key in payload.keys())[:MAX_BODY_KEYS]
    value_types = sorted({type(value).__name__ for value in payload.values()})
    return {
        "category": "json",
        "keys": keys,
        "value_types": value_types,
        "nesting_depth": _json_depth(payload),
        "field_count": len(payload),
    }


def form_body_shape(body: bytes) -> dict:
    names = sorted({key for key, _ in parse_qsl(body.decode("utf-8", "replace"), keep_blank_values=True)})
    return {"category": "form", "field_names": names[:MAX_BODY_KEYS], "field_count": len(names)}


def body_shape_for(content_type: str, body: bytes) -> dict | None:
    if not body:
        return None
    base_type = content_type.split(";", 1)[0].strip().lower()
    if base_type == "application/json" or base_type.endswith("+json"):
        try:
            return json_body_shape(json.loads(body.decode("utf-8", "replace")))
        except (ValueError, UnicodeDecodeError):
            return {"category": "json", "parse_error": True}
    if base_type == "application/x-www-form-urlencoded":
        return form_body_shape(body)
    return {"category": base_type or "unknown"}


async def extract_request_shape(request: Request) -> dict:
    user_agent = request.headers.get("user-agent", "")
    shape: dict = {}

    referer = request.headers.get("referer")
    if referer:
        shape["referer_path"] = referer_path_for(request, referer)

    for name in SIMPLE_HEADERS:
        value = request.headers.get(name)
        if value:
            shape[name.replace("-", "_")] = _truncate(value)
    for name in CLIENT_HINT_HEADERS + FETCH_METADATA_HEADERS:
        value = request.headers.get(name)
        if value:
            shape[name.replace("-", "_")] = _truncate(value)

    flags = header_flags_for(request)
    if any(marker in user_agent.lower() for marker in BROWSER_UA_MARKERS) and not any(
        request.headers.get(name) for name in CLIENT_HINT_HEADERS
    ):
        flags["browser_ua_without_client_hints"] = True
    shape["header_flags"] = flags

    shape["query_keys"] = query_keys_for(request)

    signature = library_signature_for(user_agent)
    if signature:
        shape["library_signature"] = signature

    content_type = request.headers.get("content-type", "")
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit():
        shape["content_length"] = int(content_length)
        if 0 < int(content_length) <= MAX_BODY_BYTES_FOR_SHAPE:
            body = await request.body()
            parsed = body_shape_for(content_type, body[: MAX_BODY_BYTES_FOR_SHAPE + 1])
            if parsed:
                shape["body_shape"] = parsed

    return shape
