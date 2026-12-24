import collections
import time

from . import _api_util
from . import check_value
from . import command
from . import connect_core
from . import data_type
from . import exceptions
from . import i18n
from . import lib_util
from . import log
from . import screens

comment_option = [
    None,
    data_type.CommentType.PUSH,
    data_type.CommentType.BOO,
    data_type.CommentType.ARROW,
]


# 新留言系統 (mbbsd/bbs.c 的 COMMENT_MAX_LINES、include/comments.h 的 COMMENT_LINE_LEN)：
# 一則留言最多 15 行，每行 64 字元 (中文字算 2 字元)
COMMENT_MAX_LINES = 15
COMMENT_LINE_BYTES = 64


def _wrap_lines(content: str, max_bytes: int) -> list:
    """依換行與每行的 Big5 位元組上限切行，空行不留。"""
    lines = []
    for paragraph in content.split('\n'):
        while paragraph:
            line = paragraph
            while len(line.encode('big5uao', 'replace')) > max_bytes:
                line = line[:-1]
            if not line:
                # 單一字元就超過上限時至少送出一個字，避免無限迴圈
                line = paragraph[:1]
            lines.append(line)
            paragraph = paragraph[len(line):]
    return lines


def _send_multiline_comment(api, push_content: str) -> str:
    lines = _wrap_lines(push_content, COMMENT_LINE_BYTES)
    target_list = [
        connect_core.TargetUnit('確定要送出嗎', log_level=log.DEBUG, break_detect=True),
    ]
    index = api.connect_core.send(command.tab.join(lines[:COMMENT_MAX_LINES]) + command.enter, target_list)
    if index == -1:
        raise exceptions.UnknownError('unknown error in comment')

    target_list = [
        connect_core.TargetUnit(screens.Target.InBoard, log_level=log.DEBUG, break_detect=True),
    ]
    api.connect_core.send('y' + command.enter, target_list)
    return '\n'.join(lines[COMMENT_MAX_LINES:])


def _choose_comment_type(push_type: data_type.CommentType, push_option_line: str) -> str:
    available_push_type = collections.defaultdict(lambda: False)
    first_available_push_type = None

    if '值得推薦' in push_option_line:
        available_push_type[data_type.CommentType.PUSH] = True

        if first_available_push_type is None:
            first_available_push_type = data_type.CommentType.PUSH

    # 評分系統的傳統推文模式沒有「→」，第三項是「只留言」
    if '只加→註解' in push_option_line or '只留言' in push_option_line:
        available_push_type[data_type.CommentType.ARROW] = True

        if first_available_push_type is None:
            first_available_push_type = data_type.CommentType.ARROW

    if '給它噓聲' in push_option_line:
        available_push_type[data_type.CommentType.BOO] = True

        if first_available_push_type is None:
            first_available_push_type = data_type.CommentType.BOO

    log.logger.debug('available_push_type', available_push_type)

    if available_push_type[push_type] is False:
        if first_available_push_type:
            push_type = first_available_push_type

    if True in available_push_type.values():
        return str(comment_option.index(push_type))
    return ''


def _comment(api,
             board: str,
             push_type: data_type.CommentType,
             push_content: str,
             old_max_length: int,
             post_aid: str,
             post_index: int) -> str:
    """送出一則留言，回傳這一則放不下、還沒送出的內容。"""
    _api_util.goto_board(api, board)

    cmd_list = []

    if post_aid is not None:
        cmd_list.append(lib_util.check_aid(post_aid))
    elif post_index != 0:
        cmd_list.append(str(post_index))
    else:
        raise exceptions.ParameterError('post_aid and post_index cannot be None at the same time')

    cmd_list.append(command.enter)
    cmd_list.append(command.comment)

    cmd = ''.join(cmd_list)

    target_list = [
        connect_core.TargetUnit('您覺得這篇', log_level=log.DEBUG, break_detect=True),
        connect_core.TargetUnit(f'→ {api.ptt_id}: ', log_level=log.DEBUG, break_detect=True),
        connect_core.TargetUnit('加註方式', log_level=log.DEBUG, break_detect=True),
        connect_core.TargetUnit('請輸入留言 (可多行', log_level=log.DEBUG, break_detect=True),
        connect_core.TargetUnit('禁止快速連續推文', log_level=log.INFO, break_detect=True,
                                exceptions_=exceptions.NoFastComment()),
        connect_core.TargetUnit('禁止短時間內大量推文', log_level=log.INFO, break_detect=True,
                                exceptions_=exceptions.NoFastComment()),
        connect_core.TargetUnit('使用者不可發言', log_level=log.INFO, break_detect=True,
                                exceptions_=exceptions.NoPermission(i18n.no_permission)),
        connect_core.TargetUnit('◆ 抱歉, 禁止推薦', log_level=log.INFO, break_detect=True,
                                exceptions_=exceptions.CantComment()),
    ]

    index = api.connect_core.send(
        cmd,
        target_list)

    if index == -1:
        raise exceptions.UnknownError('unknown error in comment')

    log.logger.debug(i18n.has_comment_permission)

    if index == 3:
        return _send_multiline_comment(api, push_content)

    type_key = ''
    if index in (0, 1, 2):
        push_option_line = api.connect_core.get_screen_queue()[-1]
        push_option_line = push_option_line.split('\n')[-1]

        log.logger.debug('comment option line', push_option_line)

        type_key = _choose_comment_type(push_type, push_option_line)

        if '只留言' in push_option_line:
            # 評分系統：選完評分才進多行留言
            target_list = [
                connect_core.TargetUnit('請輸入留言 (可多行', log_level=log.DEBUG, break_detect=True),
            ]
            index = api.connect_core.send(type_key, target_list)
            if index == -1:
                raise exceptions.UnknownError('unknown error in comment')
            return _send_multiline_comment(api, push_content)

    lines = _wrap_lines(push_content, old_max_length)

    cmd_list = [type_key]
    cmd_list.append(lines[0])
    cmd_list.append(command.enter)
    cmd_list.append('y')
    cmd_list.append(command.enter)

    cmd = ''.join(cmd_list)

    target_list = [
        connect_core.TargetUnit(screens.Target.InBoard, log_level=log.DEBUG, break_detect=True),
    ]

    api.connect_core.send(
        cmd,
        target_list)
    return '\n'.join(lines[1:])


def comment(api, board: str, push_type: data_type.CommentType, push_content: str, post_aid: str,
            post_index: int) -> None:
    if not api.is_registered_user:
        raise exceptions.UnregisteredUser(lib_util.get_current_func_name())

    if not api._is_login:
        raise exceptions.RequireLogin(i18n.require_login)

    check_value.check_type(board, str, 'board')

    if not isinstance(push_type, data_type.CommentType):
        raise TypeError('CommentType must be data_type.CommentType')

    check_value.check_type(push_content, str, 'push_content')
    # 換行是推文分段用的 (下面會切成多則推文)，不會直接送進終端機
    _api_util.check_no_control_chars(push_content, 'push_content', allowed='\n')
    if post_aid is not None:
        check_value.check_type(post_aid, str, 'aid')
    check_value.check_type(post_index, int, 'index')

    if len(board) == 0:
        raise exceptions.ParameterError(f'wrong parameter board: {board}')

    if post_index != 0 and isinstance(post_aid, str):
        raise exceptions.ParameterError('wrong parameter index and aid can\'t both input')

    if post_index == 0 and post_aid is None:
        raise exceptions.ParameterError('wrong parameter index or aid must input')

    if post_index != 0:
        newest_index = api.get_newest_index(
            data_type.NewIndex.BOARD,
            board=board)
        check_value.check_index('index', post_index, newest_index)

    _api_util.check_board(api, board)

    board_info = api._board_info_list[board.lower()]

    if board_info[data_type.BoardField.is_comment_record_ip]:
        log.logger.debug(i18n.record_ip)
        if board_info[data_type.BoardField.is_comment_aligned]:
            log.logger.debug(i18n.push_aligned)
            max_push_length = 32
        else:
            log.logger.debug(i18n.not_push_aligned)
            max_push_length = 43 - len(api.ptt_id)
    else:
        log.logger.debug(i18n.not_record_ip)
        if board_info[data_type.BoardField.is_comment_aligned]:
            log.logger.debug(i18n.push_aligned)
            max_push_length = 46
        else:
            log.logger.debug(i18n.not_push_aligned)
            max_push_length = 58 - len(api.ptt_id)

    push_content = push_content.strip()
    for line in push_content.split('\n'):
        # 留言是逐鍵輸入：\t 會多開一行、\r 會提早送出
        _api_util.check_no_control_chars(line, 'push_content')

    while push_content:

        log.logger.info(i18n.comment)

        for retry in range(2):
            try:
                push_content = _comment(api, board, push_type, push_content, max_push_length,
                                        post_aid=post_aid, post_index=post_index)
                break
            except exceptions.NoFastComment:
                if retry == 1:
                    raise
                log.logger.info(i18n.wait_for_no_fast_comment)
                time.sleep(5.2)

        log.logger.info(f"{i18n.comment}...{i18n.success}")
