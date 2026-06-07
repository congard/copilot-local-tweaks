import re
import sys
import argparse
import httpx
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import StreamingResponse

logging.basicConfig(level=logging.INFO, format="[%(name)s] %(message)s")
log = logging.getLogger("proxy")

def remove_session_log_line(content: str) -> str:
    """Strip any line containing `VSCODE_TARGET_SESSION_LOG`, which is unique for every chat session."""
    return re.sub(r"^.*VSCODE_TARGET_SESSION_LOG.*$", "", content, flags=re.M | re.I)

def remove_context_based_tags(content: str) -> str:
    """Replace verbose context-based `<workspace_info>`, `<userMemory>`, `<sessionMemory>`, and `<repoMemory>` tags with short placeholders."""

    content = re.sub(
        r"(<workspace_info>[\s\S]*?I am working in a workspace with the following folders:\n- .+?\n)(?:[\s\S]*?)(</workspace_info>)",
        r"\1You can use tools to collect more context if needed.\n\2",
        content
    )

    content = re.sub(
        r"<userMemory>[\s\S]*?</userMemory>", 
        "<userMemory>Use the memory tool to read or store persistent notes under /memories/.</userMemory>", 
        content
    )

    content = re.sub(
        r"<sessionMemory>[\s\S]*?</sessionMemory>",
        "<sessionMemory>Session memory can be retrieved using tools.</sessionMemory>",
        content
    )

    content = re.sub(
        r"<repoMemory>[\s\S]*?</repoMemory>",
        "<repoMemory>Repository memory can be retrieved using tools.</repoMemory>",
        content
    )

    return content

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create a single, persistent connection pool.
    # read=None accommodates long-running LLM streaming responses.
    timeout = httpx.Timeout(60.0, read=None)

    async with httpx.AsyncClient(timeout=timeout, limits=httpx.Limits(max_connections=500)) as client:
        app.state.client = client
        yield

app = FastAPI(lifespan=lifespan)

def get_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.client

@app.post("/v1/chat/completions")
async def handle_chat_completions(request: Request, client: httpx.AsyncClient = Depends(get_client)):
    log.info("Received request to /v1/chat/completions")
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    # Modify payload
    messages = body.get("messages", [])
    if isinstance(messages, list) and len(messages) >= 2:
        if messages[0].get("role") == "system" and isinstance(messages[0].get("content"), str):
            messages[0]["content"] = remove_session_log_line(messages[0]["content"])
        if isinstance(messages[1].get("content"), str):
            messages[1]["content"] = remove_context_based_tags(messages[1]["content"])

    # Forward payload to target
    headers = {"Content-Type": "application/json"}
    if "authorization" in request.headers:
        headers["Authorization"] = request.headers["authorization"]

    try:
        # Build and send request, streaming the response back
        rp_req = client.build_request("POST", f"{request.app.state.target}/v1/chat/completions", json=body, headers=headers)
        rp_resp = await client.send(rp_req, stream=True)
        
        return StreamingResponse(
            rp_resp.aiter_bytes(),
            status_code=rp_resp.status_code,
            headers={k: v for k, v in rp_resp.headers.items() if k.lower() not in ("content-encoding", "transfer-encoding")}
        )
    except Exception as e:
        log.exception("Error forwarding request")
        raise HTTPException(status_code=502, detail=f"Bad Gateway: {str(e)}")

# 2. Fully Streaming Catch-All Route
@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
async def proxy_all(path: str, request: Request, client: httpx.AsyncClient = Depends(get_client)):
    query_string = f"?{request.url.query}" if request.url.query else ""
    target_url = f"{request.app.state.target}/{path}{query_string}"
    log.info(f"Forwarding {request.method} to {target_url}")

    headers = {k: v for k, v in request.headers.items() if k.lower() != "host"}
    
    try:
        rp_req = client.build_request(
            method=request.method,
            url=target_url,
            headers=headers,
            content=request.stream() if request.method not in ("GET", "HEAD") else None
        )
        rp_resp = await client.send(rp_req, stream=True)
        
        return StreamingResponse(
            rp_resp.aiter_bytes(),
            status_code=rp_resp.status_code,
            headers={k: v for k, v in rp_resp.headers.items() if k.lower() not in ("content-encoding", "transfer-encoding")}
        )
    except Exception as e:
        log.exception("Error forwarding request")
        raise HTTPException(status_code=502, detail="Bad Gateway")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--target", type=str, default="http://127.0.0.1:12345", help="Target URL to proxy requests to")
    p.add_argument("--host", type=str, default="0.0.0.0", help="Host to bind to")
    p.add_argument("--port", type=int, default=12346, help="Port to listen on")
    args, remaining = p.parse_known_args()

    app.state.target = args.target

    sys.argv[:] = [sys.argv[0]] + remaining

    import uvicorn

    # Pass app object directly (not string import) to avoid module re-import
    # which would reset cli_target to the default
    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
    )