from __future__ import annotations

import functools
import threading
from typing import Dict, Tuple, List, Optional, Any

from . import __version__
from . import _api_bucket
from . import _api_change_pw
from . import _api_comment
from . import _api_del_post
from . import _api_get_board_info
from . import _api_get_board_list
from . import _api_get_bottom_post_list
from . import _api_get_favourite_board
from . import _api_get_newest_index
from . import _api_get_post
from . import _api_get_post_list
from . import _api_get_time
from . import _api_get_user
from . import _api_give_money
from . import _api_loginout
from . import _api_get_waterball
from . import _api_mail
from . import _api_mark_post
from . import _api_post
from . import _api_reply_post
from . import _api_search_user
from . import _api_set_board_title
from . import _api_set_post_template
from . import _api_set_signature_file
from . import check_value
from . import config
from . import connect_core
from . import data_type
from . import exceptions
from . import i18n
from . import lib_util
from . import log


class API:
    def __init__(self, **kwargs):
        """

        初始化 PyPtt。

        Args:
            language (:ref:`language`): PyPtt 顯示訊息的語言。預設為 **MANDARIN**。
            log_level (LogLevel_): PyPtt 顯示訊息的等級。預設為 **INFO**。
            screen_timeout (int): 經過 screen_timeout 秒之後， PyPtt 將會判定無法判斷目前畫面的狀況。預設為 **3 秒**。
            screen_long_timeout (int): 經過 screen_long_timeout 秒之後，PyPtt 將會判定無法判斷目前畫面的狀況，這會用在較長的等待時間，例如踢掉其他連線等等。預設為 **10 秒**。
            screen_post_timeout (int): 經過 screen_post_timeout 秒之後，PyPtt 將會判定無法判斷目前畫面的狀況，這會用在較長的等待時間，例如發佈文章等等。預設為 **60 秒**。
            connect_mode (:ref:`connect-mode`): PyPtt 連線的模式。預設為 **WEBSOCKETS**。
            logger_callback (Callable): PyPtt 顯示訊息的 callback。預設為 None。
            port (int): PyPtt 連線的 port。預設為 **23**。
            host (:ref:`host`): PyPtt 連線的 PTT 伺服器。預設為 **PTT1**。
            verify_ssl (bool): 是否驗證 PTT server 端的 TLS 憑證。預設為 **True**。若你的網路環境透過 SSL 攔截 proxy（如企業防火牆），可設為 **False** 以停用驗證。
            check_update (bool): 是否檢查 PyPtt 的更新。預設為 **False**。

        Returns:
            None

        範例::

            import PyPtt
            ptt_bot = PyPtt.API()

        參考: :ref:`language`、LogLevel_、:ref:`connect-mode`、:ref:`host`

        .. _LogLevel: https://github.com/PttCodingMan/SingleLog/blob/d7c19a1b848dfb1c9df8201f13def9a31afd035c/SingleLog/SingleLog.py#L22

        英文顯示範例::

            import PyPtt

            ptt_bot = PyPtt.API(
                language=PyPtt.Language.ENGLISH)

        除錯範例::

            import PyPtt

            ptt_bot = PyPtt.API(
                log_level=PyPtt.LogLevel.DEBUG)


        """

        log_level = kwargs.get('log_level', log.INFO)
        if not isinstance(log_level, log.LogLv):
            raise TypeError('[PyPtt] log_level must be log.Level')

        logger_callback = kwargs.get('logger_callback', None)
        log.init(log_level=log_level, logger_callback=logger_callback)

        language = kwargs.get('language', data_type.Language.MANDARIN)
        if not isinstance(language, str):
            raise TypeError('[PyPtt] language must be PyPtt.Language')
        if language not in i18n.locale_pool:
            raise TypeError('[PyPtt] language must be PyPtt.Language')

        self.config = config.Config()
        self.config.log_level = log_level

        self.config.language = language

        i18n.init(self.config.language)

        self.is_mailbox_full: bool = False
        self.is_registered_user: bool = False
        self.process_picks: int = 0

        self.ptt_id: str = ''
        self._ptt_pw: str = ''
        self._is_login: bool = False
        # login() 停在兩階段驗證畫面時保留 target 清單, 給 submit_otp() 接續使用
        self._otp_target_list = None

        host = kwargs.get('host', data_type.HOST.PTT1)
        screen_timeout = kwargs.get('screen_timeout', 3.0)
        screen_long_timeout = kwargs.get('screen_long_timeout', 10.0)
        screen_post_timeout = kwargs.get('screen_post_timeout', 60.0)

        check_value.check_type(host, (data_type.HOST, str), 'host')
        check_value.check_type(screen_timeout, float, 'screen_timeout')
        check_value.check_type(screen_long_timeout, float, 'screen_long_timeout')
        check_value.check_type(screen_post_timeout, float, 'screen_post_timeout')

        if screen_timeout != 0:
            self.config.screen_timeout = screen_timeout
        if screen_long_timeout != 0:
            self.config.screen_long_timeout = screen_long_timeout
        if screen_post_timeout != 0:
            self.config.screen_post_timeout = screen_post_timeout

        self.config.host = host
        self.host = host

        port = kwargs.get('port', 23)

        check_value.check_type(port, int, 'port')
        check_value.check_range(port, 1, 65535 - 1, 'port')
        self.config.port = port

        connect_mode = kwargs.get('connect_mode', data_type.ConnectMode.WEBSOCKETS)

        check_value.check_type(connect_mode, data_type.ConnectMode, 'connect_mode')
        if host in [data_type.HOST.PTT1, data_type.HOST.PTT2] and connect_mode is data_type.ConnectMode.TELNET:
            raise exceptions.ParameterError('[PyPtt] TELNET is not available on PTT1 and PTT2')
        self.config.connect_mode = connect_mode

        verify_ssl = kwargs.get('verify_ssl', True)
        check_value.check_type(verify_ssl, bool, 'verify_ssl')
        self.config.verify_ssl = verify_ssl

        screen_height = kwargs.get('screen_height', 24)
        check_value.check_type(screen_height, int, 'screen_height')
        check_value.check_range(screen_height, 24, 254, 'screen_height')
        self.config.screen_height = screen_height

        self.connect_core = connect_core.API(self)
        self._exist_board_list = set()
        self._exist_user_list = set()
        self._moderators = dict()
        self._thread_id = threading.get_ident()
        self._goto_board_list = set()
        self._current_board = None
        self._current_search = ()
        self._board_info_list = dict()
        self._newest_index_data = data_type.TimedDict(timeout=2)
        self._mail_capacity = None
        self.cursor = None

        log.logger.debug('thread_id', self._thread_id)

        log.logger.info(
            i18n.replace(i18n.welcome, __version__))

        log.logger.info('PyPtt', i18n.initialization)

        if self.config.connect_mode == data_type.ConnectMode.TELNET:
            log.logger.info(i18n.set_connect_mode, '...', i18n.connect_mode_TELNET)
        elif self.config.connect_mode == data_type.ConnectMode.WEBSOCKETS:
            log.logger.info(i18n.set_connect_mode, '...', i18n.connect_mode_WEBSOCKET)

        if self.config.language == data_type.Language.MANDARIN:
            log.logger.info(i18n.set_up_lang_module, '...', i18n.mandarin_module)
        elif self.config.language == data_type.Language.ENGLISH:
            log.logger.info(i18n.set_up_lang_module, '...', i18n.english_module)

        if self.config.host == data_type.HOST.PTT1:
            log.logger.info(i18n.set_connect_host, '...', i18n.PTT)
        elif self.config.host == data_type.HOST.PTT2:
            log.logger.info(i18n.set_connect_host, '...', i18n.PTT2)
        elif self.config.host == data_type.HOST.LOCALHOST:
            log.logger.info(i18n.set_connect_host, '...', i18n.localhost)
        else:
            log.logger.info(i18n.set_connect_host, '...', self.config.host)

        log.logger.info('PyPtt', i18n.initialization, '...', i18n.done)

        check_update = kwargs.get('check_update', False)
        check_value.check_type(check_update, bool, 'check_update')

        if check_update:
            version_compare, remote_version = lib_util.sync_version()

            if version_compare is data_type.Compare.SMALLER:
                log.logger.info(i18n.current_version, __version__)
                log.logger.info(i18n.new_version, remote_version)
            elif version_compare is data_type.Compare.BIGGER:
                log.logger.info(i18n.development_version, __version__)
            else:
                log.logger.info(i18n.latest_version, __version__)
        else:
            log.logger.info(i18n.current_version, __version__)

    def __del__(self):
        if log and log.logger:
            log.logger.debug(i18n.goodbye)

    def login(self, ptt_id: str, ptt_pw: str, kick_other_session: bool = False) -> None:

        """
        登入 PTT。

        Args:
            ptt_id (str): PTT ID。
            ptt_pw (str): PTT 密碼。
            kick_other_session (bool): 是否踢掉其他登入的 session。預設為 False。

        Returns:
            None

        Raises:
            LoginError: 登入失敗。
            TwoFactorAuthRequired: 此帳號需要兩階段驗證。連線會停在驗證碼輸入畫面，請取得驗證碼後呼叫 :py:meth:`submit_otp` 繼續登入。
            WrongIDorPassword: 帳號或密碼錯誤。
            OnlySecureConnection: 只能使用安全連線。
            ResetYourContactEmail: 請先至信箱設定連絡信箱。

        範例::

            import PyPtt
            ptt_bot = PyPtt.API()

            try:
                ptt_bot.login(
                    ptt_id='ptt_id', ptt_pw='ptt_pw', kick_other_session=True)
            except PyPtt.TwoFactorAuthRequired:
                print('需要兩階段驗證，請參考 submit_otp 的範例')
            except PyPtt.LoginError:
                print('登入失敗')
            except PyPtt.WrongIDorPassword:
                print('帳號密碼錯誤')
            except PyPtt.OnlySecureConnection:
                print('只能使用安全連線')
            except PyPtt.ResetYourContactEmail:
                print('請先至信箱設定連絡信箱')

        """

        _api_loginout.login(self, ptt_id, ptt_pw, kick_other_session)

    def submit_otp(self, otp: str) -> None:
        """
        送出兩階段驗證碼，接續被 :py:exc:`TwoFactorAuthRequired` 中斷的登入。

        PyPtt 不會自己向使用者要驗證碼：:py:meth:`login` 遇到兩階段驗證畫面時丟出
        :py:exc:`TwoFactorAuthRequired` 並保留連線，由 app 用自己的介面取得驗證碼後呼叫本方法。
        驗證碼錯誤時會再丟出 :py:exc:`TwoFactorAuthRequired`，連線仍保留，可以再呼叫一次。
        錯誤次數過多時 PTT 會中斷連線，此時必須重新呼叫 :py:meth:`login`。

        Args:
            otp (str): 6 位數字的限時驗證碼，或 8 位數字的救援碼。

        Returns:
            None

        Raises:
            TwoFactorAuthRequired: 驗證碼錯誤，可以再呼叫一次本方法。
            ConnectionClosed: 錯誤次數過多，PTT 已中斷連線。
            RequireLogin: 目前沒有等待輸入的兩階段驗證。

        範例::

            import PyPtt
            ptt_bot = PyPtt.API()

            try:
                ptt_bot.login(ptt_id='ptt_id', ptt_pw='ptt_pw')
            except PyPtt.TwoFactorAuthRequired:
                while True:
                    # 由 app 用自己的介面（對話框、網頁表單等）取得驗證碼
                    otp = ask_user_for_otp()
                    try:
                        ptt_bot.submit_otp(otp)
                        break
                    except PyPtt.TwoFactorAuthRequired:
                        print('驗證碼錯誤，請重新輸入')
        """

        _api_loginout.submit_otp(self, otp)

    def logout(self) -> None:
        """
        登出 PTT。

        Returns:
            None

        範例::

            import PyPtt
            ptt_bot = PyPtt.API()

            try:
                # .. login ..
                # .. do something ..
            finally:
                ptt_bot.logout()

        """

        _api_loginout.logout(self)

    def get_time(self) -> str:

        """
        取得 PTT 系統時間。

        Returns:
            None

        範例::

            import PyPtt
            ptt_bot = PyPtt.API()

            try:
                # .. login ..
                time = ptt_bot.get_time()
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        return _api_get_time.get_time(self)

    def get_post(self, board: str, aid: Optional[str] = None, index: Optional[int] = None,
                 search_type: Optional[data_type.SearchType] = None, search_condition: Optional[str] = None,
                 search_list: Optional[List[tuple]] = None, query: bool = False) -> Dict:
        """
        取得文章。

        Args:
            board (str): 看板名稱。
            aid (str): 文章 AID，例如 ``'1TJH_XY0'``。
            index (int): 文章編號。
            search_type (:ref:`search-type`): 搜尋類型，與 ``search_condition`` 搭配使用。
            search_condition (str): 搜尋條件，例如關鍵字或作者 ID。
            search_list (List[Tuple]): 多條件搜尋清單，每個元素為 ``(SearchType, condition)``。
            query (bool): 是否為查詢模式，不進入文章內容，僅取得列表資訊。

        Returns:
            Dict，文章內容。詳見 :ref:`post-field`

        Raises:
            RequireLogin: 需要登入。
            NoSuchBoard: 看板不存在。

        使用 AID 範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                post_info = ptt_bot.get_post('Python', aid='1TJH_XY0')
                # .. do something ..
            finally:
                ptt_bot.logout()

        使用 index 範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                post_info = ptt_bot.get_post('Python', index=1)
                # .. do something ..
            finally:
                ptt_bot.logout()

        使用搜尋範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                post_info = ptt_bot.get_post(
                    'Python',
                    index=1,
                    search_list=[(PyPtt.SearchType.KEYWORD, 'PyPtt')]
                )
                # .. do something ..
            finally:
                ptt_bot.logout()

        | 更多範例參考 :ref:`取得文章 <check_post_status>`
        | 參考 :ref:`取得最新文章編號 <api-get-newest-index>`
        """
        return _api_get_post.get_post(
            self, board, aid=aid, index=index, search_type=search_type, search_condition=search_condition,
            search_list=search_list, query=query)

    def get_newest_index(self, index_type: data_type.NewIndex, board: Optional[str] = None,
                         search_type: Optional[data_type.SearchType] = None, search_condition: Optional[str] = None,
                         search_list: Optional[List[Tuple[Any, str]]] = None) -> int:
        """
        取得最新文章或信箱編號。

        Args:
            index_type (:ref:`new-index`): 編號類型。
            board (str): 看板名稱。
            search_list (List[Tuple[Any | str]]): 搜尋清單。

        Returns:
            int，最新文章或信箱編號。

        Raises:
            RequireLogin: 需要登入。
            NoSuchBoard: 看板不存在。

        取得最新看板編號::

            import PyPtt

            ptt_bot = PyPtt.API()

            # get newest index of board
            try:
                # .. login ..
                newest_index = ptt_bot.get_newest_index(PyPtt.NewIndex.BOARD, 'Python')
                # .. do something ..
            finally:
                ptt_bot.logout()


        取得最新文章編號使用搜尋::

            import PyPtt

            ptt_bot = PyPtt.API()

            search_list = [(PyPtt.SearchType.KEYWORD, 'PyPtt')]

            try:
                # .. login ..
                newest_index = ptt_bot.get_newest_index(PyPtt.NewIndex.BOARD, 'Python', search_list=search_list)
                # .. do something ..
            finally:
                ptt_bot.logout()

        取得最新信箱編號::

            import PyPtt

            ptt_bot = PyPtt.API()

            # get newest index of mail
            try:
                # .. login ..
                newest_index = ptt_bot.get_newest_index(PyPtt.NewIndex.MAIL)
                # .. do something ..
            finally:
                ptt_bot.logout()

        參考 :ref:`搜尋編號種類 <new-index>`、:ref:`取得文章 <api-get-post>`
        """

        return _api_get_newest_index.get_newest_index(
            self, index_type, board, search_type, search_condition, search_list)

    def post(self, board: str, title_index: int, title: str, content: str, sign_file: [str | int] = 0,
             anonymous: bool = False, display_id: Optional[str] = None) -> None:
        """
        發文。

        Args:
            board (str): 看板名稱。
            title_index (int): 文章標題編號。
            title (str): 文章標題。
            content (str): 文章內容。
            sign_file  (str | int): 編號或隨機簽名檔 (x)，預設為 0 (不選)。
            anonymous (bool): 是否匿名發文，預設為 False。僅在該看板本身具有匿名 (BRD_ANONYMOUS)
                屬性時才會生效，一般看板無法透過此參數強制匿名；PyPtt 只能在該提示出現時回覆它。
            display_id (str): 匿名發文時欲顯示的自訂名稱；預設為 None，代表使用 pttbbs 預設值
                (預設匿名板為 "Anonymous."，否則為原 ID)。pttbbs 會在暱名 (含預設的 "Anonymous")
                後方加上一個 "."（例如 display_id='Fox' 會顯示為 "Fox."），此為 pttbbs 固定行為，
                無法調整。僅能在 anonymous=True 時使用。

        Returns:
            None

        Raises:
            UnregisteredUser: 未註冊使用者。
            RequireLogin: 需要登入。
            NoSuchBoard: 看板不存在。
            NoPermission: 沒有發佈權限。
            ParameterError: display_id 於 anonymous=False 時提供。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.post(board='Test', title_index=1, title='PyPtt 程式貼文測試', content='測試內容', sign_file=0)
                # 匿名發文 (需看板本身具有匿名屬性)
                ptt_bot.post(board='AnonBoard', title_index=1, title='匿名貼文測試', content='測試內容',
                             sign_file=0, anonymous=True)
                # 匿名發文並自訂顯示名稱
                ptt_bot.post(board='AnonBoard', title_index=1, title='匿名貼文測試', content='測試內容',
                             sign_file=0, anonymous=True, display_id='Fox')
                # .. do something ..
            finally:
                ptt_bot.logout()

        """

        _api_post.post(self, board, title, content, title_index, sign_file, anonymous, display_id)

    def comment(self, board: str, comment_type: data_type.CommentType, content: str, aid: Optional[str] = None,
                index: int = 0) -> None:
        """
        推文。

        PTT 的新留言系統（PTT2 2026/11/28 上線，PTT1 預定 2027/01/09）把推文拆成留言與評分：
        按 X 只會留言，沒有推、噓、→ 之分，``comment_type`` 不會有作用；
        只有選了「傳統推文模式」的帳號在開放評分的看板上，才會照 ``comment_type`` 先評分再留言。
        新系統一則留言最多 15 行、每行 64 字元（中文字算 2 字元），超過的部分會再送一則。

        Args:
            board (str): 看板名稱。
            comment_type (:ref:`comment-type`): 推文類型。
            content (str): 推文內容，可以用 ``\\n`` 換行，不能有其他控制字元。
            aid (str): 文章編號。
            index (int): 文章編號。

        Returns:
            None

        Raises:
            UnregisteredUser: 未註冊使用者。
            RequireLogin: 需要登入。
            NoSuchBoard: 看板不存在。
            NoSuchPost: 文章不存在。
            ParameterError: 推文內容有換行以外的控制字元。
            NoPermission: 沒有推文權限。
            NoFastComment: 推文間隔太短，等待後重試仍然太短。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.comment(board='Test', comment_type=PyPtt.CommentType.PUSH, content='Comment by index', index=123)
                ptt_bot.comment(board='Test', comment_type=PyPtt.CommentType.PUSH, content='Comment by index', aid='17MrayxF')
                # .. do something ..
            finally:
                ptt_bot.logout()

        參考 :ref:`推文類型 <comment-type>`、:ref:`取得最新文章編號 <api-get-newest-index>`
        """

        _api_comment.comment(self, board, comment_type, content, aid, index)

    def get_user(self, user_id: str) -> Dict:

        """
        取得使用者資訊。

        Args:
            user_id (str): 使用者 ID。

        Returns:
            Dict，使用者資訊。詳見 :ref:`使用者資料欄位 <user-field>`

        Raises:
            RequireLogin: 需要登入。
            NoSuchUser: 使用者不存在。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                user_info = ptt_bot.get_user('CodingMan')
                # .. do something ..
            finally:
                ptt_bot.logout()

        參考 :ref:`使用者資料欄位 <user-field>`

        """

        return _api_get_user.get_user(self, user_id)

    def give_money(self, ptt_id: str, money: int, red_bag_title: Optional[str] = None,
                   red_bag_content: Optional[str] = None) -> None:

        """
        轉帳，詳見 `P 幣`_。

        .. _`P 幣`: https://pttpedia.fandom.com/zh/wiki/P%E5%B9%A3

        Args:
            ptt_id (str): PTT ID。
            money (int): 轉帳金額。
            red_bag_title (str): 紅包標題。
            red_bag_content (str): 紅包內容。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。
            UnregisteredUser: 未註冊使用者。
            NoSuchUser: 使用者不存在。
            NoMoney: 餘額不足。
            ParameterError: 金額過少，交易取消。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.give_money(ptt_id='CodingMan', money=100)
                # or
                ptt_bot.give_money('CodingMan', 100, red_bag_title='紅包袋標題', red_bag_content='紅包袋內文')
                # .. do something ..
            finally:
                ptt_bot.logout()

        """

        _api_give_money.give_money(self, ptt_id, money, red_bag_title, red_bag_content)

    def mail(self, ptt_id: str, title: str, content: str, sign_file: [int | str] = 0,
             backup: bool = True) -> None:

        """
        寄信。

        Args:
            ptt_id (str): PTT ID。
            title (str): 信件標題。
            content (str): 信件內容。
            sign_file (str | int): 編號或隨機簽名檔 (x)，預設為 0 (不選)。
            backup (bool): 如果是 True 寄信時將會備份信件，預設為 True。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。
            UnregisteredUser: 未註冊使用者。
            NoSuchUser: 使用者不存在。
            UnknownError: 沒有等到寄出成功的畫面，信件不一定有寄出。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.mail(ptt_id='CodingMan', title='信件標題', content='信件內容')
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        _api_mail.mail(self, ptt_id, title, content, sign_file, backup)

    def get_all_boards(self) -> List[str]:

        """
        取得全站看板清單。

        Returns:
            List[str]，看板清單。

        Raises:
            RequireLogin: 需要登入。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                board_list = ptt_bot.get_all_boards()
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        return _api_get_board_list.get_board_list(self)

    def reply_post(self, reply_to: data_type.ReplyTo, board: str, content: str, sign_file: [str | int] = 0,
                   aid: Optional[str] = None, index: int = 0, backup: bool = True) -> None:

        """
        回覆文章。

        Args:
            reply_to (:ref:`reply-to`): 回覆類型。
            board (str): 看板名稱。
            content (str): 回覆內容。
            sign_file (str | int): 編號或隨機簽名檔 (x)，預設為 **0** (不選)。
            aid: 文章編號。
            index: 文章編號。
            backup (bool): 回信給作者時是否自存底稿，預設為 True。僅在 reply_to 為 MAIL 時有作用；
                BOARD_MAIL 實測不會出現自存底稿提示，該路徑下此參數無效。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。
            NoSuchBoard: 看板不存在。
            NoSuchPost: 文章不存在。
            NoPermission: 沒有回覆權限。
            CantResponse: 已結案並標記, 不得回應。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.reply_post(reply_to=PyPtt.ReplyTo.BOARD, board='Test', content='PyPtt 程式回覆測試', index=123)
                # .. do something ..
            finally:
                ptt_bot.logout()

        參考 :ref:`回覆類型 <reply-to>`、:ref:`取得最新文章編號 <api-get-newest-index>`
        """

        _api_reply_post.reply_post(self, reply_to, board, content, sign_file, aid, index, backup)

    def set_board_title(self, board: str, new_title: str) -> None:
        """
        設定看板標題。

        Args:
            board (str): 看板名稱。
            new_title (str): 新標題。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。
            UnregisteredUser: 未註冊使用者。
            NoSuchBoard: 看板不存在。
            NeedModeratorPermission: 需要看板管理員權限。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.set_board_title(board='Test', new_title='現在時間 %s' % datetime.datetime.now())
                # .. do something ..
            finally:
                ptt_bot.logout()

        """

        _api_set_board_title.set_board_title(self, board, new_title)

    def set_post_template(self, board: str, post_type: str, content: str) -> None:
        """
        設定看板某個文章類別的發文範本（板主功能）。

        對應看板設定 →【[管理] 文章類別設定】→「要編輯現有類別的範本嗎」。
        只更換指定類別的範本，不會修改類別清單本身。
        目前只支援 PTT1 2026-10 起的新版看板設定選單。

        Args:
            board (str): 看板名稱。
            post_type (str): 文章類別名稱，例如「贈送」（不含中括號），必須是看板上已存在的類別。
            content (str): 新範本內容，會整份取代原本的範本。不可含換行以外的控制字元，
                且必須能以 Big5 編碼。每行建議不超過 78 bytes（中文 2 bytes），超過會被編輯器折行。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。
            UnregisteredUser: 未註冊使用者。
            NoSuchBoard: 看板不存在。
            NeedModeratorPermission: 需要看板管理員權限。
            ParameterError: 看板沒有這個文章類別，或 content 含控制字元、無法以 Big5 編碼。
            UnknownError: 畫面與預期不符；PyPtt 會先放棄編輯、退回文章列表再丟出。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.set_post_template(board='Test', post_type='問題', content='物品：\n地點：\n')
                # .. do something ..
            finally:
                ptt_bot.logout()

        """

        _api_set_post_template.set_post_template(self, board, post_type, content)

    def set_signature_file(self, content: str) -> None:

        """
        更新登入帳號的名片檔（PTT 的 plan），對應【個人設定】->【個人檔案】
        ->(Q)ueryEdit 編輯名片檔的功能。`get_user()` 回傳的 `signature_file`
        欄位讀的就是這份內容。

        Args:
            content (str): 新的名片檔內容，會整份取代原本的內容。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.set_signature_file(content='你好，我是 PyPtt')
                # .. do something ..
            finally:
                ptt_bot.logout()

        """

        _api_set_signature_file.set_signature_file(self, content)

    def mark_post(self, mark_type: int, board: str, aid: Optional[str] = None, index: int = 0, search_type: int = 0,
                  search_condition: Optional[str] = None) -> None:
        """
        標記文章。

        Args:
            mark_type (:ref:`mark-type`): 標記類型。
            board (str): 看板名稱。
            aid (str): 文章編號。
            index (int): 文章編號。
            search_type (:ref:`search-type`): 搜尋類型。
            search_condition (str): 搜尋條件。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。
            UnregisteredUser: 未註冊使用者。
            NoSuchBoard: 看板不存在。
            NoSuchPost: 文章不存在。
            NeedModeratorPermission: 需要看板管理員權限。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.mark_post(mark_type=PyPtt.MarkType.M, board='Test', index=123)
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        _api_mark_post.mark_post(self, mark_type, board, aid, index, search_type, search_condition)

    def get_favourite_boards(self) -> List[dict]:
        """
        取得我的最愛清單。

        Returns:
            List[dict]，收藏看板清單，詳見 :ref:`favorite-board-field`。

        Raises:
            RequireLogin: 需要登入。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()

            try:
                # .. login ..
                favourite_boards = ptt_bot.get_favourite_boards()
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        return _api_get_favourite_board.get_favourite_board(self)

    def bucket(self, board: str, bucket_days: int, reason: str, ptt_id: str) -> None:
        """
        水桶。

        Args:
            board (str): 看板名稱。
            bucket_days (int): 水桶天數。
            reason (str): 水桶原因。
            ptt_id (str): PTT ID。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。
            UnregisteredUser: 未註冊使用者。
            NoSuchBoard: 看板不存在。
            NoSuchUser: 使用者不存在。
            NeedModeratorPermission: 需要看板管理員權限。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.bucket(board='Test', bucket_days=7, reason='PyPtt 程式水桶測試', ptt_id='test')
                # .. do something ..
            finally:
                ptt_bot.logout()

        """

        _api_bucket.bucket(self, board, bucket_days, reason, ptt_id)

    def search_user(self, ptt_id: str, min_page: Optional[int] = None, max_page: Optional[int] = None) -> List[str]:
        """
        搜尋使用者。

        Args:
            ptt_id (str): PTT ID。
            min_page (int): 最小頁數。
            max_page (int): 最大頁數。

        Returns:
            List[str]，搜尋結果。

        Raises:
            RequireLogin: 需要登入。
            UnregisteredUser: 未註冊使用者。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                search_result = ptt_bot.search_user(ptt_id='Coding')
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        return _api_search_user.search_user(self, ptt_id, min_page, max_page)

    def get_board_info(self, board: str, get_post_types: bool = False) -> Dict:
        """
        取得看板資訊。

        Args:
            board (str): 看板名稱。
            get_post_types (bool): 是否取得文章類型，例如：八卦板的「問卦」。

        Returns:
            Dict，看板資訊，詳見 :ref:`board-field`。

        Raises:
            RequireLogin: 需要登入。
            NoSuchBoard: 看板不存在。
            NoPermission: 沒有權限。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                board_info = ptt_bot.get_board_info(board='Test')
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        return _api_get_board_info.get_board_info(self, board, get_post_types, call_by_others=False)

    def get_mail(self, index: int, search_type: Optional[data_type.SearchType] = None,
                 search_condition: Optional[str] = None,
                 search_list: Optional[list] = None) -> Dict:
        """
        取得信件。

        Args:
            index (int): 信件編號。
            search_type (:ref:`search-type`): 搜尋類型。
            search_condition: 搜尋條件。
            search_list: 搜尋清單。

        Returns:
            Dict，信件資訊，詳見 :ref:`mail-field`。

        Raises:
            RequireLogin: 需要登入。
            NoSuchMail: 信件不存在。
            NoPermission: 沒有權限。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                mail = ptt_bot.get_mail(index=1)
                # .. do something ..
            finally:
                ptt_bot.logout()

        以作者搜尋信件（先用 get_newest_index 取得該作者的信件數，再逐封取得）::

            import PyPtt

            ptt_bot = PyPtt.API()

            search_list = [(PyPtt.SearchType.AUTHOR, 'CodingMan')]

            try:
                # .. login ..
                count = ptt_bot.get_newest_index(PyPtt.NewIndex.MAIL, search_list=search_list)
                mail = ptt_bot.get_mail(index=count, search_list=search_list)
                # .. do something ..
            finally:
                ptt_bot.logout()

        參考 :doc:`get_newest_index`
        """

        return _api_mail.get_mail(self, index, search_type, search_condition, search_list)

    def del_mail(self, index: int) -> None:
        """
        刪除信件。

        Args:
            index (int): 信件編號。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。
            UnregisteredUser: 未註冊使用者。
            MailboxFull: 信箱已滿。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.del_mail(index=1)
                # .. do something ..
            finally:
                ptt_bot.logout()

        參考 :doc:`get_newest_index`
        """

        _api_mail.del_mail(self, index)

    def get_waterball(self, post_action: data_type.WaterballPostAction = data_type.WaterballPostAction.KEEP) -> List[Dict]:
        """
        取得水球紀錄。

        Args:
            post_action (:ref:`waterball-post-action`): 取得水球後的處理方式，預設為 KEEP。

        Returns:
            List[Dict]，水球紀錄清單，詳見 :ref:`waterball-field`。

        Raises:
            RequireLogin: 需要登入。
            UnregisteredUser: 未註冊使用者。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                waterball_list = ptt_bot.get_waterball(post_action=PyPtt.WaterballPostAction.KEEP)
                for waterball in waterball_list:
                    print(waterball[PyPtt.WaterballField.type])
                    print(waterball[PyPtt.WaterballField.target])
                    print(waterball[PyPtt.WaterballField.content])
                    print(waterball[PyPtt.WaterballField.date])
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        return _api_get_waterball.get_waterball(self, post_action)

    def change_pw(self, new_password: str) -> None:
        """
        更改密碼。
        備註：因批踢踢系統限制，最長密碼為 8 碼。

        Args:
            new_password (str): 新密碼。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。
            SetContactMailFirst: 需要先設定聯絡信箱。
            WrongPassword: 密碼錯誤。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.change_pw(new_password='123456')
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        _api_change_pw.change_pw(self, new_password)

    @functools.lru_cache(maxsize=64)
    def get_aid_from_url(self, url: str) -> Tuple[str, str]:
        """
        從網址取得看板名稱與文章編號。

        Args:
            url: 網址。

        Returns:
            Tuple[str, str]，看板名稱與文章編號。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            url = 'https://www.ptt.cc/bbs/Python/M.1565335521.A.880.html'
            board, aid = ptt_bot.get_aid_from_url(url)
        """

        return lib_util.get_aid_from_url(url)

    def get_bottom_post_list(self, board: str) -> List[str]:
        """
        取得看板置底文章清單。

        Args:
            board (str): 看板名稱。

        Returns:
            List[post]，置底文章清單，詳見 :ref:`post-field`。

        Raises:
            RequireLogin: 需要登入。
            NoSuchBoard: 看板不存在。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()

            try:
                # .. login ..
                bottom_post_list = ptt_bot.get_bottom_post_list(board='Python')
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        return _api_get_bottom_post_list.get_bottom_post_list(self, board)

    def del_post(self, board: str, aid: Optional[str] = None, index: int = 0, reason: Optional[str] = None,
                 bad_post_type: Optional[data_type.BadPostType] = None,
                 bad_post_reason: Optional[str] = None) -> None:
        """
        刪除文章。

        Args:
            board (str): 看板名稱。
            aid (str): 文章編號。
            index (int): 文章編號。
            reason (str): 板主刪除他人文章時的理由（僅板主刪除他板友文章時有效）。
                PTT1 2026-11 起的「移除文章」流程會把理由公開記入看板管理紀錄，並顯示在
                移除後的標題「(本文已被移除) <作者>: 理由」；未傳入時，依 ``bad_post_type``
                帶入「廣告」「不當用辭」「人身攻擊」或 ``bad_post_reason``，都沒有則為「違反板規」。
            bad_post_type (data_type.BadPostType): 板主刪除他人文章時，對作者記的惡退（劣文）分類，
                僅板主刪除他板友文章時有效。
            bad_post_reason (str): 惡退理由，僅 ``bad_post_type`` 為 ``BadPostType.OTHER`` 時可傳入且必須傳入，
                長度上限 50 字。

        Returns:
            None

        Raises:
            RequireLogin: 需要登入。
            UnregisteredUser: 未註冊使用者。
            NoSuchBoard: 看板不存在。
            NoSuchPost: 文章不存在。
            NoPermission: 沒有權限。
            ParameterError: 對自己的文章傳入 reason 或 bad_post_type（僅適用於版主刪除他人文章），
                或 bad_post_type 為 BadPostType.OTHER 卻未傳入 bad_post_reason（或超過 50 bytes，
                或含有控制字元）。
            PostInDigest: 文章已收入看板文摘，PTT 拒絕刪除；請先在文章列表按 g 解除文摘。
            BadPostNotRecorded: 傳入 bad_post_type 時，文章已成功刪除，但 PTT 端沒有完成惡退
                （劣文）記錄流程（例如文章太舊而跳過惡退選單、或逾時）。代表刪除本身已經成功，
                只是這支惡退沒有記上。
            UnknownError: 刪文流程停在 PyPtt 認不得的畫面（通常是 PTT 改版），或等不到 PTT 回應。PyPtt 會直接斷線、
                不再送任何按鍵，文章不會被刪除；之後要重新登入才能繼續使用。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                ptt_bot.del_post(board='Python', aid='1TJH_XY0')
                # 板主刪除他人文章，並記一支「廣告」惡退
                ptt_bot.del_post(board='Python', aid='1TJH_XY0',
                                  bad_post_type=PyPtt.BadPostType.AD)
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        _api_del_post.del_post(self, board, aid, index, reason, bad_post_type, bad_post_reason)

    def get_post_list(self, board: str, limit: int = 20, offset: int = 0) -> list[dict]:
        """
        取得文章列表。

        Args:
            board (str): 看板名稱。
            limit (int): 取得文章數量，預設為 20。
            offset (int): 偏移量，預設為 0。
        Returns:
            list[dict]，文章列表，詳見 :ref:`post-field`。

        Raises:
            RequireLogin: 需要登入。
            NoSuchBoard: 看板不存在。

        範例::

            import PyPtt

            ptt_bot = PyPtt.API()
            try:
                # .. login ..
                post_list = ptt_bot.get_post_list(board='Python', limit=10, offset=0)
                # .. do something ..
            finally:
                ptt_bot.logout()
        """

        return _api_get_post_list.get_post_list(self, board, limit, offset)

    def fast_post_step0(self, board: str, title: str, content: str, post_type: int) -> None:
        _api_post.fast_post_step0(self, board, title, content, post_type)

    def fast_post_step1(self, sign_file):
        _api_post.fast_post_step1(self, sign_file)
