"""Shared URL and transport checks for requests that contain speech or text."""
from __future__ import annotations

import ipaddress
import re
import urllib.parse
import urllib.request


def _is_loopback(hostname: str) -> bool:
    if hostname == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def _parse_endpoint(url: str) -> urllib.parse.SplitResult:
    url = url.strip()
    if not url or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url):
        raise ValueError("API 網址格式不正確。")
    if any(c in url for c in "\\?#"):
        raise ValueError("API 網址不可包含反斜線、查詢參數或片段。")
    try:
        result = urllib.parse.urlsplit(url)
        host = result.hostname
        port = result.port
    except ValueError:
        raise ValueError("API 網址格式不正確。") from None
    if result.scheme not in ("http", "https") or not host or port == 0:
        raise ValueError("API 網址必須是有效的 HTTP 或 HTTPS 網址。")
    if ":" in host:
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            raise ValueError("API 網址格式不正確。") from None
        if "%" in host:
            raise ValueError("API 網址格式不正確。")
        authority = f"[{host}]"
    else:
        if not re.fullmatch(r"[a-z0-9.-]+", host):
            raise ValueError("API 網址格式不正確。")
        authority = host
    if not re.fullmatch(re.escape(authority) + r"(?::[0-9]+)?", result.netloc, re.ASCII | re.IGNORECASE):
        raise ValueError("API 網址格式不正確，不可包含帳號或密碼。")
    if result.scheme != "https" and not _is_loopback(host):
        raise ValueError("非本機 API 必須使用 HTTPS。")
    return result


def endpoint_hostname(base_url: str) -> str:
    """Use only a validated hostname when looking up a provider's environment key."""
    try:
        return _parse_endpoint(base_url).hostname or ""
    except ValueError:
        return ""


def validate_endpoint(base_url: str, suffix: str, api_key: str) -> str:
    """Accept a complete endpoint or append its API route to the configured base URL."""
    parsed = _parse_endpoint(base_url)
    if not api_key.strip() and not _is_loopback(parsed.hostname or ""):
        raise ValueError("非本機 API 必須設定 API Key。")
    if any(ord(c) < 32 or ord(c) == 127 for c in api_key):
        raise ValueError("API Key 格式不正確。")
    path = parsed.path.rstrip("/")
    if not path.endswith(suffix):
        path += suffix
    return parsed._replace(path=path).geturl()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def open_without_redirect(request, timeout: float):
    """Keep request bodies and credentials on the configured endpoint.

    Bypass system proxies for loopback services so local-only data stays local.
    """
    parsed = _parse_endpoint(request.full_url)
    handlers = [_NoRedirect()]
    if _is_loopback(parsed.hostname or ""):
        handlers.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers).open(request, timeout=timeout)
