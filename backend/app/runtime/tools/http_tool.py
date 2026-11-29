import asyncio
import ipaddress
import socket
from urllib.parse import urlparse, urljoin
import logging
from typing import Dict, Any, Tuple
import httpx
from langchain_core.tools import StructuredTool
from pydantic import create_model, Field

logger = logging.getLogger("agent_studio.http_tool")

CGNAT = ipaddress.ip_network("100.64.0.0/10")
MAX_BYTES = 1_000_000

async def resolve_public_ip(host: str, port: int) -> str:
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    pinned = None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if (not ip.is_global) or ip in CGNAT or ip.is_multicast or str(ip) == "0.0.0.0":
            raise ValueError(f"SSRF violation: blocked address {ip}")
        pinned = pinned or str(ip)
    if not pinned:
        raise ValueError("SSRF: could not resolve public host IP")
    return pinned

async def safe_http_request(method: str, url: str, headers: Dict[str, str], json_body: Any = None, timeout: float = 10.0) -> Tuple[int, str]:
    first = urlparse(url)
    first_origin = (first.scheme, first.hostname, first.port or (443 if first.scheme == "https" else 80))

    for _ in range(4):  # initial request + max 3 redirects
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            raise ValueError(f"Blocked URL with invalid scheme or host: {url}")

        port = u.port or (443 if u.scheme == "https" else 80)
        ip = await resolve_public_ip(u.hostname, port)
        ip_host = f"[{ip}]" if ":" in ip else ip
        target = u._replace(netloc=f"{ip_host}:{port}").geturl()

        same_origin = (u.scheme, u.hostname, port) == first_origin
        req_headers = {k: v for k, v in headers.items() if k.lower() != "host"} if same_origin else {}
        req_headers["Host"] = u.hostname if u.port is None else f"{u.hostname}:{u.port}"

        async with httpx.AsyncClient(follow_redirects=False, timeout=timeout, trust_env=False) as client:
            async with client.stream(
                method,
                target,
                headers=req_headers,
                json=json_body if method not in ("GET", "HEAD") else None,
                extensions={"sni_hostname": u.hostname},
            ) as resp:
                loc = resp.headers.get("location")
                if resp.status_code in (301, 302, 303, 307, 308) and loc:
                    url = urljoin(url, loc)
                    if resp.status_code in (301, 302, 303):
                        method, json_body = "GET", None
                    continue

                body = bytearray()
                async for chunk in resp.aiter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        break

                text = body[:MAX_BYTES].decode("utf-8", errors="replace")
                return resp.status_code, text

    raise ValueError("Too many redirects")


def build_http_tool(tool_id: str, name: str, description: str, config: Dict[str, Any], secret_map: Dict[str, str]):
    request_spec = config.get("request", {})
    method = request_spec.get("method", "GET").upper()
    url_template = request_spec.get("url", "")
    raw_headers = request_spec.get("headers", {})

    # Build dynamic Pydantic argument model from params_schema
    params_schema = config.get("params_schema", {})
    properties = params_schema.get("properties", {})
    fields = {}
    for prop_name, prop_meta in properties.items():
        prop_type = str
        t = prop_meta.get("type")
        if t in ("integer", "int"):
            prop_type = int
        elif t == "number":
            prop_type = float
        elif t == "boolean":
            prop_type = bool
        desc = prop_meta.get("description", "")
        fields[prop_name] = (prop_type, Field(default=..., description=desc))

    ArgModel = create_model(f"{name}_args", **fields) if fields else create_model(f"{name}_args")

    async def execute_tool(**kwargs) -> str:
        # Interpolate URL
        rendered_url = url_template
        for k, v in kwargs.items():
            rendered_url = rendered_url.replace(f"{{{k}}}", str(v))

        # Interpolate and decrypt secrets in headers
        headers = {}
        for h_key, h_val in raw_headers.items():
            val = str(h_val)
            for s_key, s_secret in secret_map.items():
                val = val.replace(f"{{{{secret:{s_key}}}}}", s_secret)
            headers[h_key] = val

        try:
            status_code, body = await safe_http_request(
                method=method,
                url=rendered_url,
                headers=headers,
                json_body=kwargs if method in ("POST", "PUT", "PATCH") else None,
            )
            return f"Status {status_code}: {body[:2000]}"
        except Exception as e:
            return f"HTTP Tool Execution Error: {e}"

    return StructuredTool.from_function(
        coroutine=execute_tool,
        name=name,
        description=description,
        args_schema=ArgModel,
    )
