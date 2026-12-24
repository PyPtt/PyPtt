import os
import secrets
import traceback
from typing import Optional, Dict, Any

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
import logging
from . import __version__
from . import service

# 所有 HTTP client 共用同一個已登入的 PTT session，沒有 token 就等於把帳號交給連得到這個 port 的任何人
_api_token = os.environ.get('PYPTT_API_TOKEN', '')
if not _api_token:
    raise RuntimeError('PYPTT_API_TOKEN must be set to start the PyPtt API server')

app = FastAPI()

pyptt_service = service.Service()

# auto_error=False：缺少 header 時也走下面的 401，而不是 FastAPI 預設的錯誤碼
_bearer = HTTPBearer(auto_error=False)


def _require_token(credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)) -> None:
    if credentials is None or not secrets.compare_digest(
            credentials.credentials.encode(), _api_token.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid or missing bearer token',
            headers={'WWW-Authenticate': 'Bearer'})


class ApiRequest(BaseModel):
    api: str
    args: Optional[Dict[str, Any]] = None


@app.get("/")
def root():
    return {"pyptt_version": __version__}


@app.post("/api", dependencies=[Depends(_require_token)])
def api_func(request: ApiRequest):
    try:
        api = request.api
        args = request.args
        result = pyptt_service.call(api, args)

    # args 可能含 ptt_pw / new_password，log 與回應都不放；
    # 例外訊息也可能帶出參數值 (check_type 的 but got <值>)，所以只記例外型別與 stack
    except Exception as e:
        stack = ''.join(traceback.format_tb(e.__traceback__))
        logging.error(f"Error in API call {request.api}: {type(e).__name__}\n{stack}")
        return {"api": request.api, "error": "An internal error has occurred."}

    if result is None:
        result = 'success without return value'

    return {"api": request.api, "result": result}
