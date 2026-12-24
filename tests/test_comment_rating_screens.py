"""PTT 新留言與評分系統（推文拆成留言＋評分；PTT2 2026-11-28 上線，PTT1 預定 2027-01-09）的畫面。

fixtures/comment_rating/ 是從開了 CONFIG_NEST 的 pttbbs（upstream main）實錄的畫面，
不需要網路。
"""
import pathlib
from unittest.mock import MagicMock

import pytest

from PyPtt import _api_comment, _api_util, connect_core, screens
from PyPtt.data_type import CommentType

FIX = pathlib.Path(__file__).parent / 'fixtures' / 'comment_rating'


def _fx(name: str) -> str:
    return (FIX / name).read_text(encoding='utf-8')


def test_board_list_with_rating_footer_is_in_board():
    # 開了評分，頁尾多了 (%)評分，(b)進板 被擠出頁尾
    assert connect_core.TargetUnit(screens.Target.InBoard).is_match(_fx('board_list.txt'), '>')


def test_search_list_with_rating_footer_is_in_search_list():
    assert connect_core.TargetUnit(screens.Target.InSearchList).is_match(_fx('search_list.txt'), '>')


@pytest.mark.parametrize('target', [screens.Target.PTT1_QueryPost, screens.Target.PTT2_QueryPost])
def test_query_post_info_box_with_rating_is_query_post(target):
    # 新版文章資訊框不再「請按任意鍵繼續」，改成頁尾的「文章資訊」選單；本機站台沒有文章網址
    screen = _fx('query_post.txt')
    if target is screens.Target.PTT1_QueryPost:
        screen = screen.replace('│ 價值:', '│ 文章網址: https://www.ptt.cc/bbs/Python/M.1.A.2.html\n│ 價值:', 1)
    assert connect_core.TargetUnit(target).is_match(screen, '>')


@pytest.mark.parametrize('target', [screens.Target.PTT1_QueryPost, screens.Target.PTT2_QueryPost])
def test_half_drawn_post_info_box_is_not_query_post(target):
    # 頁尾最後才畫出來，還沒看到就解析會讀到不完整的資訊框
    screen = _fx('query_post.txt').replace('│ 價值:', '│ 文章網址: https://www.ptt.cc/bbs/Python/M.1.A.2.html\n│ 價值:', 1)
    half_drawn = screen[:screen.index(' 文章資訊 ')]
    assert not connect_core.TargetUnit(target).is_match(half_drawn, '>')


def _query(screen):
    api = MagicMock()
    api.cursor = '>'
    return _api_util.parse_query_post(api, screen)


def test_parse_query_post_reads_rating_info_box():
    q = _query(_fx('query_post.txt'))
    assert q.aid == '1h3CCLq3'
    assert q.money == 0
    assert q.author == 'pypttbot2'


def test_parse_query_post_reads_money_with_any_currency_name():
    # 價值後面接的是站台的貨幣名稱（PTT1 是 Ptt幣）
    q = _query(_fx('query_post.txt').replace('價值:0 Dtt幣', '價值:15 Ptt幣'))
    assert q.money == 15


def test_parse_query_post_without_price_in_rating_info_box():
    q = _query(_fx('query_post.txt').replace('價值:0 Dtt幣', '價值:無'))
    assert q.money == -1


class ScreenCore:
    """connect_core 替身：每次 send() 換下一張實錄畫面（最後一張重複），用真的 target 比對。"""

    def __init__(self, screen_list):
        self._screens = list(screen_list)
        self._queue = []
        self.sent = []
        self.last_timeout_was_silent = False

    def send(self, msg, target_list, screen_timeout=0, refresh=True, secret=False):
        self.sent.append(msg)
        screen = self._screens.pop(0) if len(self._screens) > 1 else self._screens[0]
        self._queue.append(screen)
        for i, target in enumerate(target_list):
            if target.is_match(screen, '>'):
                target.raise_exception()
                return i
        return -1

    def get_screen_queue(self):
        return self._queue[-1:]


def _comment(monkeypatch, screens_list, content, comment_type=CommentType.ARROW):
    monkeypatch.setattr(_api_util, 'goto_board', lambda api, board: None)
    core = ScreenCore(screens_list)
    api = MagicMock()
    api.ptt_id = 'pypttbot1'
    api.cursor = '>'
    api.connect_core = core
    rest = _api_comment._comment(api, 'Python', comment_type, content, old_max_length=40, post_aid=None, post_index=1)
    return core.sent, rest


def _new_flow_screens():
    return [_fx('comment_input.txt'), _fx('comment_confirm.txt'), _fx('board_list.txt')]


def test_comment_types_lines_with_tab_then_confirms(monkeypatch):
    sent, rest = _comment(monkeypatch, _new_flow_screens(), '第一行\n第二行')
    assert sent == ['1\rX', '第一行\t第二行\r', 'y\r']
    assert rest == ''


def test_comment_wraps_a_line_at_64_bytes(monkeypatch):
    sent, rest = _comment(monkeypatch, _new_flow_screens(), 'a' * 60 + '中文字')
    assert sent[1] == 'a' * 60 + '中文\t字\r'
    assert rest == ''


def test_comment_sends_at_most_15_lines_and_returns_the_rest(monkeypatch):
    lines = [f'line {i}' for i in range(17)]
    sent, rest = _comment(monkeypatch, _new_flow_screens(), '\n'.join(lines))
    assert sent[1] == '\t'.join(lines[:15]) + '\r'
    assert rest == 'line 15\nline 16'


def test_comment_skips_empty_lines(monkeypatch):
    sent, rest = _comment(monkeypatch, _new_flow_screens(), '第一行\n\n第二行')
    assert sent[1] == '第一行\t第二行\r'


def _with_last_line(screen, line):
    return '\n'.join(screen.split('\n')[:-1] + [line])


OLD_TYPE_MENU = '您覺得這篇文章 1.值得推薦 2.給它噓聲 3.只加→註解 [1]? '
# 評分系統下選了「傳統推文模式」的使用者，在開放評分的看板按 X 會先問評分 (mbbsd/bbs.c)
LEGACY_RATING_MENU = '您覺得這篇文章 1.值得推薦 2.給它噓聲 3.只留言 [1]? '


@pytest.mark.parametrize('comment_type, key', [
    (CommentType.PUSH, '1'), (CommentType.BOO, '2'), (CommentType.ARROW, '3')])
def test_comment_old_type_menu_sends_type_and_one_line(monkeypatch, comment_type, key):
    menu = _with_last_line(_fx('board_list.txt'), OLD_TYPE_MENU)
    sent, rest = _comment(monkeypatch, [menu, _fx('board_list.txt')], '第一行\n第二行', comment_type)
    assert sent == ['1\rX', f'{key}第一行\ry\r']
    assert rest == '第二行'


@pytest.mark.parametrize('comment_type, key', [
    (CommentType.PUSH, '1'), (CommentType.BOO, '2'), (CommentType.ARROW, '3')])
def test_comment_legacy_rating_menu_picks_type_then_multiline(monkeypatch, comment_type, key):
    menu = _with_last_line(_fx('board_list.txt'), LEGACY_RATING_MENU)
    sent, rest = _comment(monkeypatch, [menu] + _new_flow_screens(), '第一行\n第二行', comment_type)
    assert sent == ['1\rX', key, '第一行\t第二行\r', 'y\r']
    assert rest == ''


def test_comment_legacy_rating_menu_without_boo_falls_back_to_push(monkeypatch):
    menu = _with_last_line(_fx('board_list.txt'), '您覺得這篇文章 1.值得推薦 3.只留言 [1]? ')
    sent, _ = _comment(monkeypatch, [menu] + _new_flow_screens(), '留言', CommentType.BOO)
    assert sent[1] == '1'
