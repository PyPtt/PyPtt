"""No-network tests for the screens `mail` walks through after ^X.

PTT1 changed the last prompt in 2026-12 from 「請按任意鍵繼續」 to
「◆ 信件已寄出 [按任意鍵繼續]」. `mail` no longer matched it, waited out the whole
screen_post_timeout (60s) and logged success without having seen any result.
"""
from types import SimpleNamespace

import pytest

from PyPtt import _api_mail
from PyPtt import _api_util
from PyPtt import command
from PyPtt import exceptions

SUBJECT = '主題：'
SAVE_PROMPT = '確定要儲存檔案嗎？ [S]'
BACKUP_PROMPT = '已順利寄出，是否自存底稿(Y/N)？ [N]'
SENT_NEW = ' ◆ 信件已寄出                                                  [按任意鍵繼續] '
SENT_OLD = ' ▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄ 請按任意鍵繼續 ▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄'
REJECTED = ' ◆ 信件無法寄出                                                [按任意鍵繼續] '


class LoopCore:
    """Replays one scripted screen per round trip, like connect_core.send."""

    def __init__(self, screen_list):
        self.screen_list = list(screen_list)
        self.queue = ['']
        self.keys = []

    def get_screen_queue(self):
        return self.queue

    def send(self, msg, target_list, screen_timeout=0, refresh=True, secret=False):
        self.keys.append(msg)
        while self.screen_list:
            screen = self.screen_list.pop(0)
            self.queue.append(screen)
            for index, target in enumerate(target_list):
                if not target.is_match(screen, '>'):
                    continue
                if target._Handler is not None:
                    target._Handler(screen)
                if target.is_break():
                    return index
                self.keys.append(target.get_response(screen))
                if target.is_break_after_send():
                    return -1
                break
            else:
                return -1
        return -1


@pytest.fixture
def send_mail(monkeypatch):
    for name in ('one_thread', 'check_user_exist'):
        monkeypatch.setattr(_api_util, name, lambda *args, **kwargs: None)

    def _send(screen_list, backup=False):
        core = LoopCore(screen_list)
        api = SimpleNamespace(
            connect_core=core,
            config=SimpleNamespace(screen_long_timeout=10, screen_post_timeout=60),
            _is_login=True,
            is_registered_user=True,
        )
        _api_mail.mail(api, 'someone', 'title', 'content', 0, backup)
        return core.keys[2:]

    return _send


@pytest.mark.parametrize('sent_screen', [SENT_NEW, SENT_OLD])
def test_mail_dismisses_the_sent_prompt(send_mail, sent_screen):
    keys = send_mail([SUBJECT, SAVE_PROMPT, BACKUP_PROMPT, sent_screen])
    assert keys == ['s' + command.enter, 'n' + command.enter, command.enter]


@pytest.mark.parametrize('last_screens', [[], [REJECTED]])
def test_mail_raises_when_the_sent_prompt_never_appears(send_mail, last_screens):
    with pytest.raises(exceptions.UnknownError):
        send_mail([SUBJECT, SAVE_PROMPT, BACKUP_PROMPT, *last_screens])
