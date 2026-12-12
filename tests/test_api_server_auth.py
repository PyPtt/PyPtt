"""No-network tests for the HTTP API server's bearer-token check.

The server shares one logged-in PTT session between every HTTP client, so
/api must only answer callers holding PYPTT_API_TOKEN.
"""
import importlib
import sys

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from fastapi.testclient import TestClient  # noqa: E402

TOKEN = 's3cret-token'
AID_URL = 'https://www.ptt.cc/bbs/Python/M.1565335521.A.880.html'


def _import_api_server():
    sys.modules.pop('PyPtt.api_server', None)
    return importlib.import_module('PyPtt.api_server')


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv('PYPTT_API_TOKEN', TOKEN)
    module = _import_api_server()
    yield module
    module.pyptt_service.close()


@pytest.fixture
def client(server):
    return TestClient(server.app)


def _call_aid(client, headers=None):
    return client.post('/api', json={'api': 'get_aid_from_url', 'args': {'url': AID_URL}}, headers=headers)


@pytest.mark.parametrize('token', [None, ''])
def test_refuses_to_start_without_token(monkeypatch, token):
    if token is None:
        monkeypatch.delenv('PYPTT_API_TOKEN', raising=False)
    else:
        monkeypatch.setenv('PYPTT_API_TOKEN', token)
    with pytest.raises(RuntimeError):
        _import_api_server()


@pytest.mark.parametrize('headers', [
    None,
    {'Authorization': 'Bearer wrong-token'},
    {'Authorization': f'Basic {TOKEN}'},
    {'Authorization': b'Bearer \xff'},
])
def test_api_rejects_missing_or_wrong_token(client, server, monkeypatch, headers):
    calls = []
    monkeypatch.setattr(server.pyptt_service, 'call', lambda *args: calls.append(args))

    response = _call_aid(client, headers)

    assert response.status_code == 401
    assert calls == []


def test_api_accepts_valid_token(client):
    response = _call_aid(client, {'Authorization': f'Bearer {TOKEN}'})

    assert response.status_code == 200
    assert response.json()['result'] == ['Python', '1TJH_XY0']


def test_failed_call_keeps_args_out_of_log_and_response(client, caplog):
    password = 'hunter2-secret'
    # 多帶一個 ptt_pw 讓呼叫必定失敗 (get_aid_from_url 不收這個參數)，模擬登入失敗時 args 含密碼
    response = client.post('/api', json={'api': 'get_aid_from_url', 'args': {'url': AID_URL, 'ptt_pw': password}},
                           headers={'Authorization': f'Bearer {TOKEN}'})

    assert 'error' in response.json()
    assert password not in response.text
    assert password not in caplog.text


def test_failed_call_keeps_exception_message_out_of_log(client, caplog):
    password = 98765432123
    # 型別檢查失敗時，例外訊息會帶出參數值 (check_type 的 but got <值>)
    response = client.post('/api', json={'api': 'get_aid_from_url', 'args': {'url': password}},
                           headers={'Authorization': f'Bearer {TOKEN}'})

    assert 'error' in response.json()
    assert str(password) not in response.text
    assert str(password) not in caplog.text
    assert 'get_aid_from_url' in caplog.text


def test_root_stays_public(client):
    assert client.get('/').status_code == 200
