"""Expose the records UI and shared API through one App Service HTTP port."""
import asyncio
import os
from contextlib import suppress

import httpx
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from starlette.responses import Response
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed
from optima.api import app as api

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount('/api', api)
UPSTREAM = '127.0.0.1:' + os.getenv('OPTIMA_UI_PORT', '8501')
HOP_HEADERS = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization',
               'te', 'trailer', 'transfer-encoding', 'upgrade', 'content-length', 'content-encoding'}

@app.api_route('/{path:path}', methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS', 'HEAD'])
async def records_http(path: str, request: Request):
    url = httpx.URL('http://' + UPSTREAM + '/' + path).copy_with(query=request.url.query.encode())
    headers = {k:v for k,v in request.headers.items() if k.lower() not in HOP_HEADERS}
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            result = await client.request(request.method, url, headers=headers, content=await request.body())
        response = Response(result.content, status_code=result.status_code)
        response.raw_headers = [(k,v) for k,v in result.headers.raw if k.decode().lower() not in HOP_HEADERS]
        return response
    except httpx.RequestError:
        return Response('Invoice records is starting. Please retry shortly.', status_code=503)

@app.websocket('/{path:path}')
async def records_websocket(websocket: WebSocket, path: str):
    query = ('?' + websocket.url.query) if websocket.url.query else ''
    headers = {k:v for k,v in websocket.headers.items() if k.lower() not in HOP_HEADERS
               and not k.lower().startswith('sec-websocket-') and k.lower() != 'host'}
    protocols = websocket.scope.get('subprotocols', [])
    try:
        async with connect('ws://' + UPSTREAM + '/' + path + query,
                           additional_headers=headers, subprotocols=protocols,
                           max_size=32*1024*1024, open_timeout=30) as upstream:
            await websocket.accept(subprotocol=upstream.subprotocol)
            async def to_upstream():
                while True:
                    message = await websocket.receive()
                    if message['type'] == 'websocket.disconnect':
                        return
                    await upstream.send(message.get('bytes') if message.get('bytes') is not None else message.get('text', ''))
            async def to_browser():
                async for message in upstream:
                    if isinstance(message, bytes):
                        await websocket.send_bytes(message)
                    else:
                        await websocket.send_text(message)
            tasks = [asyncio.create_task(to_upstream()), asyncio.create_task(to_browser())]
            try:
                done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
    except (OSError, ConnectionClosed, WebSocketDisconnect):
        pass
    finally:
        with suppress(RuntimeError, WebSocketDisconnect):
            await websocket.close()
