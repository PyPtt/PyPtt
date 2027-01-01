"""No-network tests: caller-supplied strings are typed straight into the PTT
terminal, so a control character (\\r = Enter, \\x18 = Ctrl-X, ESC ...) in
them would run as extra BBS keys under the bot's account. Each API must
reject such input with ParameterError before sending a single key.
"""
from types import SimpleNamespace

import pytest

import PyPtt
from PyPtt import _api_comment
from PyPtt import _api_del_post
from PyPtt import _api_get_board_info
from PyPtt import _api_get_newest_index
from PyPtt import _api_get_post
from PyPtt import _api_get_user
from PyPtt import _api_give_money
from PyPtt import _api_mail
from PyPtt import _api_mark_post
from PyPtt import _api_post
from PyPtt import _api_reply_post
from PyPtt import _api_search_user
from PyPtt import _api_set_signature_file
from PyPtt import _api_util
from PyPtt import command
from PyPtt import data_type


class _RecordingCore:
    """Records every key sent; any send means the guard came too late."""

    def __init__(self):
        self.keys = []
        self.last_timeout_was_silent = False

    def send(self, msg, target_list, *args, **kwargs):
        self.keys.append(msg)
        return -1

    def get_screen_queue(self):
        return ['']


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(_api_util, 'one_thread', lambda *args, **kwargs: None)
    return SimpleNamespace(
        connect_core=_RecordingCore(),
        config=SimpleNamespace(screen_timeout=3.0, screen_long_timeout=10.0, screen_post_timeout=10.0),
        _is_login=True,
        is_registered_user=True,
        ptt_id='pypttbot1',
        cursor='>',
        _goto_board_list=set(),
        _exist_board_list=set(),
        _exist_user_list=set(),
        _newest_index_data={},
    )


ENTER_INJECTION = 'x\ry'
EDITOR_ESCAPE = 'body' + command.ctrl_x + 'q'


def _assert_rejected(api, func, *args, **kwargs):
    with pytest.raises(PyPtt.exceptions.ParameterError):
        func(api, *args, **kwargs)
    assert api.connect_core.keys == []


def _assert_accepted(api, func, *args, **kwargs):
    """驗證放行的輸入會開始送按鍵。假終端機沒有真的畫面，之後的流程失敗是預期的。"""
    try:
        func(api, *args, **kwargs)
    except PyPtt.exceptions.ParameterError:
        raise
    except Exception:
        pass
    assert api.connect_core.keys


class TestIdentifiers:
    @pytest.mark.parametrize('board', ['Test\rq', 'Test\x1b[A', 'Te\x7fst'])
    def test_board_rejected(self, api, board):
        _assert_rejected(api, _api_util.goto_board, board)

    def test_board_rejected_through_public_api(self, api):
        _assert_rejected(api, _api_get_board_info.get_board_info, 'Test\rq', False, False)

    @pytest.mark.parametrize('ptt_id', ['CodingMan\rq', 'Coding\x1bMan'])
    def test_get_user_id_rejected(self, api, ptt_id):
        _assert_rejected(api, _api_get_user.get_user, ptt_id)

    def test_search_user_id_rejected(self, api):
        _assert_rejected(api, _api_search_user.search_user, ENTER_INJECTION, None, None)

    def test_mail_receiver_rejected(self, api):
        _assert_rejected(api, _api_mail.mail, ENTER_INJECTION, 'title', 'content', 0)

    def test_give_money_receiver_rejected(self, api):
        _assert_rejected(api, _api_give_money.give_money, ENTER_INJECTION, 100, None, None)

    def test_get_post_search_condition_rejected(self, api):
        _assert_rejected(api, _api_get_post.get_post, 'Test', index=1,
                         search_type=data_type.SearchType.KEYWORD, search_condition=ENTER_INJECTION)

    def test_get_newest_index_search_condition_rejected(self, api):
        _assert_rejected(api, _api_get_newest_index.get_newest_index, data_type.NewIndex.BOARD, board='Test',
                         search_type=data_type.SearchType.KEYWORD, search_condition=ENTER_INJECTION)

    def test_get_mail_search_condition_rejected(self, api):
        _assert_rejected(api, _api_mail.get_mail, 1, search_type=data_type.SearchType.KEYWORD,
                         search_condition=ENTER_INJECTION)

    def test_mark_post_search_condition_rejected(self, api):
        _assert_rejected(api, _api_mark_post.mark_post, data_type.MarkType.S, 'Test', None, 1,
                         data_type.SearchType.KEYWORD, ENTER_INJECTION)

    def test_search_list_condition_rejected(self, api):
        _assert_rejected(api, _api_get_post.get_post, 'Test', index=1,
                         search_list=[(data_type.SearchType.AUTHOR, 'CodingMan'),
                                      (data_type.SearchType.KEYWORD, ENTER_INJECTION)])

    def test_plain_search_condition_accepted(self, api):
        _assert_accepted(api, _api_get_newest_index.get_newest_index, data_type.NewIndex.BOARD, board='Test',
                         search_type=data_type.SearchType.KEYWORD, search_condition='[問題] 測試')


class TestOneLineText:
    def test_post_title_rejected(self, api):
        _assert_rejected(api, _api_post.post, 'Test', ENTER_INJECTION, 'content', 1, 0)

    def test_mail_title_rejected(self, api):
        _assert_rejected(api, _api_mail.mail, 'CodingMan', ENTER_INJECTION, 'content', 0)

    def test_red_bag_title_rejected(self, api):
        _assert_rejected(api, _api_give_money.give_money, 'CodingMan', 100, ENTER_INJECTION, None)

    @pytest.mark.parametrize('push_content', ['ok\rq', 'ok' + command.ctrl_x])
    def test_comment_control_chars_rejected(self, api, push_content):
        _assert_rejected(api, _api_comment.comment, 'Test', data_type.CommentType.PUSH, push_content,
                         '1TJH_XY0', 0)

    def test_comment_newline_accepted(self, api):
        _assert_accepted(api, _api_comment.comment, 'Test', data_type.CommentType.PUSH, '第一行\n第二行',
                         '1TJH_XY0', 0)

    def test_display_id_rejected(self, api):
        _assert_rejected(api, _api_post.post, 'Test', 'title', 'content', 1, 0, anonymous=True,
                         display_id=ENTER_INJECTION)

    def test_del_post_reason_still_rejected(self, api):
        with pytest.raises(PyPtt.exceptions.ParameterError):
            _api_del_post._check_reason(ENTER_INJECTION)


@pytest.mark.parametrize('title, content', [(ENTER_INJECTION, 'content'), ('title', EDITOR_ESCAPE)])
class TestFastPost:
    def test_fast_post_step0_rejected(self, api, title, content):
        _assert_rejected(api, _api_post.fast_post_step0, 'Test', title, content, 1)

    def test_fast_post_rejected(self, api, title, content):
        _assert_rejected(api, _api_post.fast_post, 'Test', title, content, 1, 0)


class TestEditorContent:
    def test_post_content_rejected(self, api):
        _assert_rejected(api, _api_post.post, 'Test', 'title', EDITOR_ESCAPE, 1, 0)

    def test_reply_content_rejected(self, api):
        _assert_rejected(api, _api_reply_post.reply_post, data_type.ReplyTo.BOARD, 'Test', EDITOR_ESCAPE, 0,
                         '1TJH_XY0', 0)

    @pytest.mark.parametrize('content', ['第一行\n第二行', '第一行\r\n第二行'])
    def test_reply_keeps_line_breaks(self, api, monkeypatch, content):
        monkeypatch.setattr(_api_util, 'check_board', lambda *args, **kwargs: None)
        monkeypatch.setattr(_api_util, 'goto_board', lambda *args, **kwargs: None)
        editor_keys = []

        def send(msg, target_list, *args, **kwargs):
            editor = next(t for t in target_list if t.is_match('編輯文章', '>'))
            editor_keys.append(editor.get_response('編輯文章'))
            return 0

        api.connect_core.send = send
        _api_reply_post.reply_post(api, data_type.ReplyTo.BOARD, 'Test', content, 0, '1TJH_XY0', 0)
        assert editor_keys == ['第一行\r\n第二行' + command.enter + command.ctrl_x]

    def test_mail_content_rejected(self, api):
        _assert_rejected(api, _api_mail.mail, 'CodingMan', 'title', EDITOR_ESCAPE, 0)

    def test_red_bag_content_rejected(self, api):
        _assert_rejected(api, _api_give_money.give_money, 'CodingMan', 100, None, EDITOR_ESCAPE)

    def test_signature_content_rejected(self, api):
        _assert_rejected(api, _api_set_signature_file.set_signature_file, EDITOR_ESCAPE)

    def test_post_with_color_keys_accepted(self, api):
        c, left, right = command.ctrl_c, command.left, command.right
        content = c + left + '1;33;44' + right + ' 亮黃字藍底 ' + c + '\n第二行'
        _assert_accepted(api, _api_post.post, 'Test', '[問題] 測試標題', content, 1, 0)

    def test_documented_color_keys_allowed(self):
        c, left, right = command.ctrl_c, command.left, command.right
        content = c + left + '1;31' + right + '紅' + c + '\n第二行\r\n\tTab' + command.up + command.down
        _api_util.check_editor_content(content, 'content')

    @pytest.mark.parametrize('content', [
        'a' + command.ctrl_x,
        'a\x1b',
        'a\x1bOA'[:-1] + 'Z',
        # 拿掉中間的方向鍵後會拼出另一個方向鍵；實際送出的位元組裡仍有孤立的 ESC
        '\x1bO' + command.up + 'D',
        'a\x7f',
    ])
    def test_other_editor_control_keys_rejected(self, content):
        with pytest.raises(PyPtt.exceptions.ParameterError):
            _api_util.check_editor_content(content, 'content')
