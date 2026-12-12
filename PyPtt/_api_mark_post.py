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


def mark_post(api, mark_type: int, board: str, post_aid: str, post_index: int, search_type: int,
              search_condition: str) -> None:
    _api_util.one_thread(api)

    if not api._is_login:
        raise exceptions.RequireLogin(i18n.require_login)

    if not api.is_registered_user:
        raise exceptions.UnregisteredUser(lib_util.get_current_func_name())

    if not isinstance(mark_type, data_type.MarkType):
        raise TypeError('mark_type must be data_type.MarkType')

    check_value.check_type(board, str, 'board')
    if post_aid is not None:
        check_value.check_type(post_aid, str, 'PostAID')
    check_value.check_type(post_index, int, 'PostIndex')

    if not isinstance(search_type, data_type.SearchType):
        raise TypeError('search_type must be data_type.SearchType')

    if search_condition is not None:
        check_value.check_type(search_condition, str, 'SearchCondition')
        _api_util.check_no_control_chars(search_condition, 'SearchCondition')

    if len(board) == 0:
        raise exceptions.ParameterError(f'board error parameter: {board}')

    if mark_type != data_type.MarkType.DELETE_D:
        if post_index != 0 and isinstance(post_aid, str):
            raise exceptions.ParameterError('wrong parameter index and aid can\'t both input')

        if post_index == 0 and post_aid is None:
            raise exceptions.ParameterError('wrong parameter index or aid must input')

    if search_condition is not None and search_type == 0:
        raise exceptions.ParameterError('wrong parameter index or aid must input')

    if search_type == data_type.SearchType.COMMENT:
        try:
            S = int(search_condition)
        except ValueError:
            raise exceptions.ParameterError(f'wrong parameter search_condition: {search_condition}')

        check_value.check_range(S, -100, 100, 'search_condition')

    if post_aid is not None and search_condition is not None:
        raise exceptions.ParameterError('wrong parameter aid and search_condition can\'t both input')

    if post_index != 0:
        newest_index = api.get_newest_index(
            data_type.NewIndex.BOARD,
            board=board,
            search_type=search_type,
            search_condition=search_condition)
        check_value.check_index(
            'index',
            post_index,
            max_value=newest_index)

    if mark_type == data_type.MarkType.UNCONFIRMED:
        # 批踢踢兔沒有待證文章功能 QQ
        if api.config.host == data_type.HOST.PTT2:
            raise exceptions.HostNotSupport(lib_util.get_current_func_name())

    _api_util.check_board(
        api,
        board,
        check_moderator=True)

    search_list = None
    if post_aid is None and search_condition is not None:
        # 用編號找文章時要停在同一組條件的搜尋結果裡，編號才對得上
        search_list = [(search_type, search_condition)]
    _api_util.goto_board(api, board, search_list=search_list)

    cmd_list = []
    if post_aid is not None:
        cmd_list.append(lib_util.check_aid(post_aid))
        cmd_list.append(command.enter)
    elif post_index != 0:
        cmd_list.append(str(post_index))

        cmd_list.append(command.enter)
    else:
        raise exceptions.ParameterError('post_aid and post_index cannot be None at the same time')

    if mark_type == data_type.MarkType.S:
        cmd_list.append('L')
    elif mark_type == data_type.MarkType.D:
        cmd_list.append('t')
    elif mark_type == data_type.MarkType.DELETE_D:
        cmd_list.append(command.ctrl_d)
    elif mark_type == data_type.MarkType.M:
        cmd_list.append('m')
    elif mark_type == data_type.MarkType.UNCONFIRMED:
        cmd_list.append(command.ctrl_e + 'S')

    cmd = ''.join(cmd_list)

    target_list = [
        connect_core.TargetUnit('刪除所有標記', log_level=log.INFO, response='y' + command.enter),
        connect_core.TargetUnit(screens.Target.InBoard, log_level=log.INFO, break_detect=True),
        connect_core.TargetUnit(screens.Target.InSearchList, log_level=log.INFO, break_detect=True),
    ]

    api.connect_core.send(cmd, target_list)
