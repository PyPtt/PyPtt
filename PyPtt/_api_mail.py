from __future__ import annotations

import re
from typing import Dict, Optional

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
from .data_type import MailField


# 寄信
def mail(api,
         ptt_id: str,
         title: str,
         content: str,
         sign_file,
         backup: bool = True) -> None:
    _api_util.one_thread(api)

    if not api._is_login:
        raise exceptions.RequireLogin(i18n.require_login)

    if not api.is_registered_user:
        raise exceptions.UnregisteredUser(lib_util.get_current_func_name())

    check_value.check_type(ptt_id, str, 'ptt_id')
    _api_util.check_no_control_chars(ptt_id, 'ptt_id')
    check_value.check_type(title, str, 'title')
    _api_util.check_no_control_chars(title, 'title')
    # mbbsd/mail.c:774-775 char tmp_title[STRLEN-20]; include/pttstruct.h:313
    # STRLEN 80 -> len=60 -> vtuikit.c's getdata() only accepts len-1 bytes,
    # and vkey_purge() clears the whole input queue if the overflow byte
    # lands right after a Big5 lead byte -- so the safe cap is len-2 = 58.
    try:
        encoded_title = title.encode('big5uao')
    except UnicodeEncodeError as e:
        raise exceptions.ParameterError(
            f'title contains a character that cannot be encoded in Big5: {e}') from e
    if len(encoded_title) > 58:
        raise exceptions.ParameterError('title must not exceed 58 bytes')
    check_value.check_type(content, str, 'content')
    _api_util.check_editor_content(content, 'content')
    # 沒擋型別的話，backup='False' 這種字串是 truthy，會靜靜地存底稿。
    check_value.check_type(backup, bool, 'backup')

    _api_util.check_user_exist(api, ptt_id)

    check_sign_file = False
    for i in range(0, 10):
        if str(i) == sign_file or i == sign_file:
            check_sign_file = True
            break

    if not check_sign_file:
        if sign_file.lower() != 'x':
            raise exceptions.ParameterError(f'wrong parameter sign_file: {sign_file}')

    content = lib_util.uniform_new_line(content)

    cmd_list = []
    # 回到主選單
    cmd_list.append(command.go_main_menu)
    # 私人信件區
    cmd_list.append('M')
    cmd_list.append(command.enter)
    # 站內寄信
    cmd_list.append('S')
    cmd_list.append(command.enter)
    # 輸入 id
    cmd_list.append(ptt_id)
    cmd_list.append(command.enter)

    cmd = ''.join(cmd_list)

    # 定義如何根據情況回覆訊息
    target_list = [
        connect_core.TargetUnit('主題：', break_detect=True),
        connect_core.TargetUnit('【電子郵件】', exceptions_=exceptions.NoSuchUser(ptt_id))
    ]

    api.connect_core.send(
        cmd,
        target_list,
        screen_timeout=api.config.screen_long_timeout
    )

    cmd_list = []
    # 輸入標題
    cmd_list.append(title)
    cmd_list.append(command.enter)
    # 輸入內容
    cmd_list.append(content)
    # 儲存檔案
    cmd_list.append(command.ctrl_x)

    cmd = ''.join(cmd_list)

    # send() 逾時和 break_detect_after_send 都回傳 -1，只能靠 handler 分辨有沒有看到寄出畫面
    mail_sent = False

    def mail_sent_handler(screen):
        nonlocal mail_sent
        mail_sent = True

    # 定義如何根據情況回覆訊息
    target_list = [
        # PTT1 2026-12 起結尾是「◆ 信件已寄出 [按任意鍵繼續]」；不能只比對「任意鍵繼續」，
        # 其他錯誤訊息也用同樣的結尾
        connect_core.TargetUnit('信件已寄出', response=command.enter, handler=mail_sent_handler,
                                break_detect_after_send=True),
        connect_core.TargetUnit('請按任意鍵繼續', response=command.enter, handler=mail_sent_handler,
                                break_detect_after_send=True),
        connect_core.TargetUnit('確定要儲存檔案嗎', response='s' + command.enter),
        connect_core.TargetUnit('是否自存底稿', response=('y' if backup else 'n') + command.enter),
        # max_match=1 是防禦性上限，簽名檔提示只該被回答一次。真 PTT 與本地 pttbbs 都
        # 實測過（monkeypatch TargetUnit.is_match 計數）：寄信流程從「確定要儲存檔案嗎」
        # 直接跳到「已順利寄出，是否自存底稿」，這個 target 一次都沒命中，推測要帳號設過
        # 簽名檔才會出現。假說是沒有上限時提示殘留在重繪畫面上會二次命中、多送的 enter
        # 被自存底稿當成預設 Y 吃掉讓 backup 失效——該情境尚未實際復現，上限先留著。
        # 巢狀 list = 命中任一字串；'選擇簽名檔' 與 'x=隨機' 是同一行提示的兩種寫法。
        connect_core.TargetUnit([['選擇簽名檔', 'x=隨機']],
                                response=str(sign_file) + command.enter, max_match=1),
    ]

    # 送出訊息
    api.connect_core.send(
        cmd,
        target_list,
        screen_timeout=api.config.screen_post_timeout)
    if not mail_sent:
        log.logger.info(i18n.send_mail, '...', i18n.fail)
        raise exceptions.UnknownError(api.connect_core.get_screen_queue()[-1])

    log.logger.info(i18n.send_mail, '...', i18n.success)


# --
# ※ 發信站: 批踢踢實業坊(ptt.cc)
# ◆ From: 220.142.14.95
content_start = '───────────────────────────────────────'
content_ip_old = '◆ From: '

mail_author_pattern = re.compile(r'作者  (.+)')
mail_title_pattern = re.compile(r'標題  (.+)')
mail_date_pattern = re.compile(r'時間  (.+)')
ip_pattern = re.compile(r'[\d]+\.[\d]+\.[\d]+\.[\d]+')


def get_mail(api, index: int, search_type: Optional[data_type.SearchType] = None,
             search_condition: Optional[str] = None,
             search_list: Optional[list] = None) -> Dict:
    _api_util.one_thread(api)

    if not api._is_login:
        raise exceptions.RequireLogin(i18n.require_login)

    if not api.is_registered_user:
        raise exceptions.UnregisteredUser(lib_util.get_current_func_name())

    log.logger.info(i18n.get_mail)

    if not isinstance(index, int):
        raise exceptions.ParameterError('index must be int')

    # search_type/search_condition 併入 search_list（比照 get_post），
    # 否則單獨使用 search_type 搜尋會被忽略。
    if search_list is None:
        search_list = []
    else:
        check_value.check_type(search_list, list, 'search_list')
        search_list = list(search_list)  # 別就地改到呼叫端傳進來的 list

    if (search_type, search_condition) != (None, None):
        search_list.insert(0, (search_type, search_condition))

    for search_type, search_condition in search_list:
        check_value.check_type(search_type, data_type.SearchType, 'search_type')
        check_value.check_type(search_condition, str, 'search_condition')
        _api_util.check_no_control_chars(search_condition, 'search_condition')

    current_index = api.get_newest_index(data_type.NewIndex.MAIL)
    if index <= 0 or current_index < index:
        raise exceptions.NoSuchMail()
    # check_value.check_index('index', index, current_index)

    cmd_list = []
    # 回到主選單
    cmd_list.append(command.go_main_menu)
    # 進入信箱
    cmd_list.append(command.ctrl_z)
    cmd_list.append('m')

    # 處理條件整理出指令
    _cmd_list = _api_util.get_search_condition_cmd(data_type.NewIndex.MAIL, search_list)

    cmd_list.extend(_cmd_list)

    # 前進至目標信件位置
    cmd_list.append(str(index))
    cmd_list.append(command.enter)
    cmd = ''.join(cmd_list)

    # 有時候會沒有最底下一列，只好偵測游標是否出現
    if api.cursor == data_type.Cursor.NEW:
        space_length = 6 - len(api.cursor) - len(str(index))
    else:
        space_length = 5 - len(api.cursor) - len(str(index))
    fast_target = f"{api.cursor}{' ' * space_length}{index}"

    # 定義如何根據情況回覆訊息
    target_list = [
        connect_core.TargetUnit(screens.Target.InMailBox, log_level=log.DEBUG, break_detect=True),
        connect_core.TargetUnit(fast_target, log_level=log.DEBUG, break_detect=True)
    ]

    # 送出訊息
    api.connect_core.send(
        cmd,
        target_list)

    # 取得信件全文
    origin_mail, _ = _api_util.get_content(api, post_mode=False)

    # 使用表示式分析信件作者
    pattern_result = mail_author_pattern.search(origin_mail)
    if pattern_result is None:
        mail_author = None
    else:
        mail_author = pattern_result.group(0)[2:].strip()
        if '看板' in mail_author:
            mail_author = mail_author[:mail_author.find('看板')].strip()

    # 使用表示式分析信件標題
    pattern_result = mail_title_pattern.search(origin_mail)
    if pattern_result is None:
        mail_title = None
    else:
        mail_title = pattern_result.group(0)[2:].strip()

    # 使用表示式分析信件日期
    pattern_result = mail_date_pattern.search(origin_mail)
    if pattern_result is None:
        mail_date = None
    else:
        mail_date = pattern_result.group(0)[2:].strip()

    # 從全文拿掉信件開頭作為信件內文
    mail_content = '\n'.join(origin_mail.split('\n')[4:])

    for EC in screens.Target.content_end_list:
        # + 3 = 把 --\n 拿掉
        if EC in mail_content:
            mail_content = mail_content[:mail_content.rfind(EC)].rstrip()
            break

    # 紅包偵測
    red_envelope = False
    if not any(EC in origin_mail for EC in screens.Target.content_end_list) and 'Ptt幣的大紅包喔' in origin_mail:
        mail_content = mail_content.strip()
        red_envelope = True

    if red_envelope:
        mail_ip = None
        mail_location = None
    else:
        # ※ 發信站: 批踢踢實業坊(ptt.cc), 來自: 111.242.182.114
        # ※ 發信站: 批踢踢實業坊(ptt.cc), 來自: 59.104.127.126 (臺灣)

        # 非紅包開始解析 ip 與 地區

        ip_line_list = origin_mail.split('\n')
        ip_line = [x for x in ip_line_list
                   if any(x.startswith(EC[3:]) for EC in screens.Target.content_end_list)]

        if len(ip_line) == 0:
            # 沒 ip 就沒地區
            mail_ip = None
            mail_location = None
        else:
            ip_line = ip_line[0]

            result = ip_pattern.search(ip_line)
            if result is None:
                ip_line = [x for x in ip_line_list if x.startswith(content_ip_old)]

                if len(ip_line) == 0:
                    mail_ip = None
                else:
                    ip_line = ip_line[0]
                    result = ip_pattern.search(ip_line)
                    mail_ip = result.group(0)
            else:
                mail_ip = result.group(0)

            location = ip_line[ip_line.find(mail_ip) + len(mail_ip):].strip()
            if len(location) == 0:
                mail_location = None
            else:
                # print(location)
                mail_location = location[1:-1]

    log.logger.info(i18n.get_mail, '...', i18n.success)

    return {
        MailField.origin_mail: origin_mail,
        MailField.author: mail_author,
        MailField.title: mail_title,
        MailField.date: mail_date,
        MailField.content: mail_content,
        MailField.ip: mail_ip,
        MailField.location: mail_location,
        MailField.is_red_envelope: red_envelope}


def del_mail(api, index) -> None:
    _api_util.one_thread(api)

    if not api._is_login:
        raise exceptions.RequireLogin(i18n.require_login)

    if not api.is_registered_user:
        raise exceptions.UnregisteredUser(lib_util.get_current_func_name())

    current_index = api.get_newest_index(data_type.NewIndex.MAIL)
    check_value.check_index('index', index, current_index)

    cmd_list = []
    # 進入主選單
    cmd_list.append(command.go_main_menu)
    # 進入信箱
    cmd_list.append(command.ctrl_z)
    cmd_list.append('m')
    if index > 20:
        # speed up
        cmd_list.append(str(1))
        cmd_list.append(command.enter)

    # 前進到目標信件位置
    cmd_list.append(str(index))
    cmd_list.append(command.enter)
    # 刪除
    cmd_list.append('dy')
    cmd_list.append(command.enter)
    cmd = ''.join(cmd_list)

    # 定義如何根據情況回覆訊息
    target_list = [
        connect_core.TargetUnit(screens.Target.InMailBox, log_level=log.DEBUG, break_detect=True)
    ]

    # 送出
    api.connect_core.send(
        cmd,
        target_list)

    if api.is_mailbox_full:
        api.logout()
        raise exceptions.MailboxFull()
