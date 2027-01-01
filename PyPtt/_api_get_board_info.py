import re
from typing import Dict

from . import _api_util
from . import check_value
from . import command
from . import connect_core
from . import exceptions
from . import i18n
from . import log
from . import screens
from .data_type import BoardField


def get_board_info(api, board: str, get_post_kind: bool, call_by_others: bool) -> Dict:
    logger = log.init(log.DEBUG if call_by_others else log.INFO)

    _api_util.one_thread(api)

    if not api._is_login:
        raise exceptions.RequireLogin(i18n.require_login)

    check_value.check_type(board, str, 'board')

    logger.info(
        i18n.replace(i18n.get_board_info, board))

    _api_util.goto_board(api, board, refresh=True)

    # last_timeout_was_silent is only meaningful right after a send(), and
    # goto_board()'s last action is one. Nothing below sends until the 'i'
    # further down, so the flag stays valid for the whole parse block: a
    # totally silent timeout means goto_board never redrew and we are about
    # to parse a stale screen -- a half-dead connection, not a missing board.
    ori_screen = api.connect_core.get_screen_queue()[-1]
    # print(ori_screen)

    online_user_line = None
    for line in ori_screen.split('\n'):
        if '作  者' not in line:
            continue
        if '日 期' not in line:
            continue

        online_user_line = line
        break

    if online_user_line is None:
        if api.connect_core.last_timeout_was_silent:
            raise exceptions.ConnectionClosed()
        raise exceptions.NoSuchBoard(api.config, board)

    if '[靜]' in online_user_line:
        online_user = 0
    else:
        if '日 期' not in online_user_line or '作  者' not in online_user_line:
            if api.connect_core.last_timeout_was_silent:
                raise exceptions.ConnectionClosed()
            raise exceptions.NoSuchBoard(api.config, board)
        pattern = re.compile(r'[\d]+')
        r = pattern.search(online_user_line)
        if r is None:
            if api.connect_core.last_timeout_was_silent:
                raise exceptions.ConnectionClosed()
            raise exceptions.NoSuchBoard(api.config, board)
        # 減一是把自己本身拿掉
        online_user = int(r.group(0)) - 1

    logger.debug('人氣', online_user)

    target_list = [
        # 新版「看板設定與管理」畫面沒有任意鍵提示；等頁尾畫完再解析
        connect_core.TargetUnit('(PgUp)上頁 (PgDn)下頁', log_level=log.DEBUG if call_by_others else log.INFO,
                                break_detect=True),
        connect_core.TargetUnit('任意鍵繼續', log_level=log.DEBUG if call_by_others else log.INFO,
                                break_detect=True),
    ]

    api.connect_core.send(
        'i',
        target_list)

    # Same flag window as above: the 'i' send() right before is the last one
    # until the get_post_kind block, so the flag still describes it here.
    ori_screen = api.connect_core.get_screen_queue()[-1]
    # print(ori_screen)

    # 新版「看板設定與管理」沒有任意鍵提示，會一直停在選單上 (之後 API 開頭的 Space
    # 會落在選單裡)。畫面已存下來，先用一個 ← 退回文章列表再解析；確認不了就斷線。
    if screens.in_board_setting(ori_screen):
        api.connect_core.send(command.left, [
            connect_core.TargetUnit(screens.Target.InBoard, log_level=log.DEBUG, break_detect=True)])
        if not _api_util.is_article_list(api, api.connect_core.get_screen_queue()[-1]):
            _api_util.close_session(api)
            raise exceptions.ConnectionClosed()

    boardname = None
    # 2026-11-01 起: '名稱: Test  板主: ...'；2026-10: '看板名稱: Test 板主名單: ...'；
    # 舊版: '《Test》看板設定'
    r = re.search(r'^(?:看板)?名稱: (\S+)|《(.+)》看板設定', ori_screen, re.M)
    new_layout = r is not None and r.group(1) is not None
    if r is not None:
        boardname = (r.group(1) or r.group(2)).strip()

    if boardname is None:
        if api.connect_core.last_timeout_was_silent:
            raise exceptions.ConnectionClosed()
        raise exceptions.NoSuchBoard(api.config, board)
    logger.debug('看板名稱', boardname, board)

    if boardname.lower() != board.lower():
        if api.connect_core.last_timeout_was_silent:
            raise exceptions.ConnectionClosed()
        raise exceptions.NoSuchBoard(api.config, board)

    chinese_des = ''
    p = re.compile(r'中文敘述: (.+)')
    r = p.search(ori_screen)
    if r is not None:
        chinese_des = r.group(0)[5:].strip()
    logger.debug('中文敘述', chinese_des)

    moderators = []
    # 2026-11-01 起帳號板主以 '/' 串接，非帳號的板主稱號接在後面、以空白分隔:
    #   '板主: ubcs/redDest 初音未來'
    p = re.compile(r'板主(?:名單)?: (.+)')
    r = p.search(ori_screen)
    if r is not None:
        moderator_line = r.group(1).strip()
        if '(無)' not in moderator_line:
            moderators = [m for m in re.split(r'[/\s]+', moderator_line) if m not in ('徵求中', '')]
    logger.debug('板主名單', moderators)

    if new_layout:
        # 新版畫面每項一列: '  9.   快速連推文章           限制 (間隔 5 秒)'。
        # 2026-10-19 起欄寬變寬；編輯模式另有熱鍵標示 ' 1. (b)中文敘述' 與
        # 權限註記 '開放 (限站長)'，兩者都去掉再比對。
        # 值要整串比對：'開放' 是 '不開放' 的子字串，'對齊' 是 '不用對齊' 的子字串。
        def value(label: str) -> str:
            m = re.search(r'^[> ]*\d+\. +(?:\(\w\))?' + re.escape(label) + r' +(.+?) *$', ori_screen, re.M)
            return re.sub(r' *\(限[^)]*\)$', '', m.group(1)) if m else ''

        # 2027-01-01 起 PTT1 改名為「看板標題(敘述)」
        chinese_des = value('看板標題(敘述)') or value('中文敘述')
        open_status = value('公開狀態 (是否隱形)') == '公開'
        into_top_ten_when_hide = value('隱板時進入十大排行榜') == '可以'
        non_board_members_post = value('非看板會員發文') == '開放'
        reply_post = value('回應文章') == '開放'
        self_del_post = value('自刪文章') == '開放'
        # 新留言與評分系統把推文拆成「留言 (X推文)」與「評分 (%推噓)」，噓文改列為「[評分] 噓文」
        push_post = (value('推薦文章 (推文)') or value('留言 (X推文)')) == '開放'
        boo_post = (value('噓文') or value('[評分] 噓文')) == '開放'
        fast_push = value('快速連推文章') == '開放'
        m = re.search(r'間隔 (\d+) 秒', value('快速連推文章'))
        min_interval = int(m.group(1)) if m else 0
        push_record_ip = value('推文時記錄來源 IP') == '自動記錄'
        push_aligned = value('推文開頭自動對齊') == '對齊'
        moderator_can_del_illegal_content = value('板主刪除部份違規文字') == '可'
        # 2027-01-01 起 PTT1 開啟時只寫「會」，之前是「會 (需發文權限)」；關閉都是「不會」
        tran_post_auto_recorded_and_require_post_permissions = value('轉錄文章自動記錄').startswith('會')
        cool_mode = value('冷靜模式') != '未設定'
        require18 = value('未滿十八歲進入') == '禁止'
        # 2026-10-19 起有發文條件兩列:
        #   '16.    [發文條件] 登入次數       500 次以上 (您: 6614 次)'
        #   '17.    [發文條件] 退文篇數       1 篇以下 (您: 0 篇)'
        # '無限制' 或沒有這兩列 (2026-10-18 的畫面) 都給 0 (= 無限制)
        m = re.match(r'(\d+) 次以上', value('[發文條件] 登入次數'))
        require_login_time = int(m.group(1)) if m else 0
        m = re.match(r'(\d+) 篇以下', value('[發文條件] 退文篇數'))
        require_illegal_post = int(m.group(1)) if m else 0
    else:
        open_status = ('公開狀態(是否隱形): 公開' in ori_screen)
        logger.debug('公開狀態', open_status)

        into_top_ten_when_hide = ('隱板時 可以 進入十大排行榜' in ori_screen)
        logger.debug('隱板時可以進入十大排行榜', into_top_ten_when_hide)

        non_board_members_post = ('開放 非看板會員發文' in ori_screen)
        logger.debug('非看板會員發文', non_board_members_post)

        reply_post = ('開放 回應文章' in ori_screen)
        logger.debug('回應文章', reply_post)

        self_del_post = ('開放 自刪文章' in ori_screen)
        logger.debug('自刪文章', self_del_post)

        push_post = ('開放 推薦文章' in ori_screen)
        logger.debug('推薦文章', push_post)

        boo_post = ('開放 噓文' in ori_screen)
        logger.debug('噓文', boo_post)

        # 限制 快速連推文章, 最低間隔時間: 5 秒
        # 開放 快速連推文章

        fast_push = ('開放 快速連推文章' in ori_screen)
        logger.debug('快速連推文章', fast_push)

        if not fast_push:
            p = re.compile(r'最低間隔時間: [\d]+')
            r = p.search(ori_screen)
            if r is not None:
                min_interval = r.group(0)[7:].strip()
                min_interval = int(min_interval)
            else:
                min_interval = 0
            logger.debug('最低間隔時間', min_interval)
        else:
            min_interval = 0

        # 推文時 自動 記錄來源 IP
        # 推文時 不會 記錄來源 IP
        push_record_ip = ('推文時 自動 記錄來源 IP' in ori_screen)
        logger.debug('記錄來源 IP', push_record_ip)

        # 推文時 對齊 開頭
        # 推文時 不用對齊 開頭
        push_aligned = ('推文時 對齊 開頭' in ori_screen)
        logger.debug('對齊開頭', push_aligned)

        # 板主 可 刪除部份違規文字
        moderator_can_del_illegal_content = ('板主 可 刪除部份違規文字' in ori_screen)
        logger.debug('板主可刪除部份違規文字', moderator_can_del_illegal_content)

        # 轉錄文章 會 自動記錄，且 需要 發文權限
        tran_post_auto_recorded_and_require_post_permissions = ('轉錄文章 會 自動記錄，且 需要 發文權限' in ori_screen)
        logger.debug('轉錄文章 會 自動記錄，且 需要 發文權限', tran_post_auto_recorded_and_require_post_permissions)

        cool_mode = ('未 設為冷靜模式' not in ori_screen)
        logger.debug('冷靜模式', cool_mode)

        require18 = ('禁止 未滿十八歲進入' in ori_screen)
        logger.debug('禁止未滿十八歲進入', require18)

        p = re.compile(r'登入次數 [\d]+ 次以上')
        r = p.search(ori_screen)
        if r is not None:
            require_login_time = r.group(0).split(' ')[1]
            require_login_time = int(require_login_time)
        else:
            require_login_time = 0
        logger.debug('發文限制登入次數', require_login_time)

        p = re.compile(r'退文篇數 [\d]+ 篇以下')
        r = p.search(ori_screen)
        if r is not None:
            require_illegal_post = r.group(0).split(' ')[1]
            require_illegal_post = int(require_illegal_post)
        else:
            require_illegal_post = 0
        logger.debug('發文限制退文篇數', require_illegal_post)

    kind_list = []
    if get_post_kind:

        _api_util.goto_board(api, board)

        # Go certain board, then post to get post type info
        cmd_list = []
        cmd_list.append(command.ctrl_p)
        cmd = ''.join(cmd_list)

        target_list = [
            connect_core.TargetUnit('無法發文: 未達看板要求權限', break_detect=True),
            connect_core.TargetUnit('或不選)', break_detect=True)
        ]

        index = api.connect_core.send(
            cmd,
            target_list)

        if index == 0:
            raise exceptions.NoPermission(i18n.no_permission)
            # no post permission

        ori_screen = api.connect_core.get_screen_queue()[-1]
        screen_lines = ori_screen.split('\n')

        for i in screen_lines:
            if '種類：' in i:
                type_pattern = re.compile(r'\d\.([^\ ]*)')
                # 0 is not present any type that the key hold None object
                kind_list = type_pattern.findall(i)
                break

        # Clear post status
        cmd_list = []
        cmd_list.append(command.ctrl_c)
        cmd_list.append(command.ctrl_c)
        cmd = ''.join(cmd_list)

        target_list = [
            connect_core.TargetUnit(screens.Target.InBoard, break_detect=True)
        ]
        api.connect_core.send(
            cmd,
            target_list)

    logger.info(
        i18n.replace(i18n.get_board_info, board),
        '...', i18n.success
    )

    return {
        BoardField.board: boardname,
        BoardField.online_user: online_user,
        BoardField.mandarin_des: chinese_des,
        BoardField.moderators: moderators,
        BoardField.open_status: open_status,
        BoardField.into_top_ten_when_hide: into_top_ten_when_hide,
        BoardField.can_non_board_members_post: non_board_members_post,
        BoardField.can_reply_post: reply_post,
        BoardField.self_del_post: self_del_post,
        BoardField.can_comment_post: push_post,
        BoardField.can_boo_post: boo_post,
        BoardField.can_fast_push: fast_push,
        BoardField.min_interval_between_comments: min_interval,
        BoardField.is_comment_record_ip: push_record_ip,
        BoardField.is_comment_aligned: push_aligned,
        BoardField.can_moderators_del_illegal_content: moderator_can_del_illegal_content,
        BoardField.does_tran_post_auto_recorded_and_require_post_permissions: tran_post_auto_recorded_and_require_post_permissions,
        BoardField.is_cool_mode: cool_mode,
        BoardField.is_require18: require18,
        BoardField.require_login_time: require_login_time,
        BoardField.require_illegal_post: require_illegal_post,
        BoardField.post_kind_list: kind_list
    }
