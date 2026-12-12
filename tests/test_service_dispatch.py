"""No-network tests: Service.call only dispatches PyPtt.API's public methods.

Anything else on the API object (dunder methods such as __init__, private
helpers, instance attributes) must be refused before it reaches the worker
thread -- __init__ alone would re-point the shared session at another host.
"""
import pytest

import PyPtt
from PyPtt import Service


@pytest.fixture
def service():
    service = Service()
    yield service
    service.close()


@pytest.mark.parametrize('api', ['__init__', '__class__', '_goto_board_list', 'config', 'no_such_api'])
def test_non_public_api_rejected(service, api):
    with pytest.raises(PyPtt.exceptions.ParameterError):
        service.call(api, {'host': 'attacker.example'} if api == '__init__' else {})


def test_init_cannot_repoint_session(service):
    host_before = service._api.config.host
    with pytest.raises(PyPtt.exceptions.ParameterError):
        service.call('__init__', {'host': 'attacker.example'})
    assert service._api.config.host == host_before


def test_public_api_dispatched(service):
    url = 'https://www.ptt.cc/bbs/Python/M.1565335521.A.880.html'
    assert service.call('get_aid_from_url', {'url': url}) == ('Python', '1TJH_XY0')
