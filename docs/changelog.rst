更新日誌
====================
| 這裡寫著 PyPtt 的故事。

| 2026.12.24 ``del_post`` 停在認不得的畫面或等不到 PTT 回應時，改為直接斷線並丟出 ``UnknownError``，之後要重新登入。以前會丟 ``NoPermission`` 並留在原畫面，下一個 API 的按鍵可能誤觸刪文。
| 2026.12.24 支援 PTT 的新留言與評分系統（PTT2 已上線，PTT1 預定 2027.01.09）：``comment`` 一則留言最多 15 行，``get_post``、``get_board_info`` 與文章列表也認得新畫面。
| 2026.12.24 ``comment`` 遇到推文間隔太短，等待後重試仍失敗時，改為丟出 ``NoFastComment``，不再當成推文成功。
| 2026.12.22 修正 PTT 更改寄信結尾提示後 ``mail`` 每封多等 60 秒的問題；沒有等到寄出成功的畫面時改為丟出 ``UnknownError``，不再當成寄出成功。
| 2026.12.12 ``api_server`` 必須設定 ``PYPTT_API_TOKEN`` 才能啟動，``/api`` 要帶 ``Authorization: Bearer <token>``，見 :doc:`Docker Image <docker>`。
| 2026.12.12 ``api_server`` 呼叫失敗時，log 和錯誤回應都不再帶 ``args``，log 也只記例外型別與 stack、不記例外訊息，避免 ``ptt_pw`` 這類密碼以明文留在 log 裡。
| 2026.12.12 ``Service.call`` 只接受 ``PyPtt.API`` 的公開方法，``__init__`` 這類 dunder 或私有成員一律丟出 ``ParameterError``。
| 2026.12.12 文字參數含控制字元時丟出 ``ParameterError``：看板名稱、使用者 ID、搜尋條件、標題、推文（換行除外）。文章、信件、紅包袋、名片檔內文允許換行、Tab、``ctrl_c`` 與方向鍵，見 :doc:`examples`。
| 2026.12.12 修正 VT100 解析器把其他使用者文字裡的 ``=ESC=`` 當成控制序列，以及游標座標沒有限制在畫面範圍內的問題。
| 2026.12.09 新增 ``submit_otp`` API，支援兩階段驗證(2FA)登入：``login`` 遇到 2FA 時丟出 ``TwoFactorAuthRequired`` 並保留連線，app 取得驗證碼後呼叫 ``submit_otp`` 繼續登入。
| 2026.10.09 相容 PTT 新版主選單狀態列（登入判定、``get_time``），修正登入時丟出 ``LoginError``。(#227)
| 2026.10.09 ``VT100Parser`` 依 ECMA-48 略過未知 CSI 與孤立 ESC，修正登入時丟出 ``LoginError``。(#227)
| 2026.09.27 ``VT100Parser`` 忽略 DSR 查詢 ``ESC[6n``，修正登入時丟出 ``LoginError``。(#226)
| 2026.09.21 ``VT100Parser`` 忽略 DEC 私有模式 ``ESC[?2026h/l``，修正登入時丟出 ``LoginError``。(#224)
| 2026.09.21 CI 測試矩陣加入 Python 3.15 / 3.15t。(#225)
| 2026.08.19 相容 PTT 主選單狀態列的短格式（登入判定、``get_time``、呼叫器狀態）。(#223)
| 2026.08.08 新增兩階段驗證(2FA)畫面偵測，登入時遇到 2FA 會拋出 ``TwoFactorAuthRequired``（繼承自 ``LoginError``）。
| 2026.07.26 移除樂透 API（``get_lottery`` / ``bet_lottery``）與相關的 ``LotteryField`` / ``LotteryOptionField`` / ``LotteryBetField`` / ``NoSuchLottery``。這是 breaking change：樂透畫面同時違反 ``TargetUnit`` 螢幕比對的三個前提（畫面字串唯一標識狀態、送出後必有回應、按鍵不會被中間層吃掉），維護成本高於價值。
| 2026.07.21 新增 :doc:`api/set_signature_file` API（``set_signature_file``），可更新使用者名片檔（plan）。
| 2026.07.19 內嵌 pyUAO Big5-UAO 編碼器，移除對外部 ``uao`` 套件的依賴。
| 2026.07.19 新增 ``lottery`` API（``get_lottery`` / ``bet_lottery``），支援看板樂透查詢與下注功能。（已於 2026.07.26 移除）
| 2026.07.19 ``post`` 新增 ``anonymous`` / ``display_id`` 參數，支援匿名看板發文（可自訂顯示名稱）。

| 2026.07.13 ``del_post`` 新增 ``bad_post_type`` / ``bad_post_reason`` 參數，支援版主刪除他人文章時的惡退（劣文）功能；同時修正板主刪文未回答「惡退文章?(y/N)」提示導致的 3 秒逾時問題。
| 2026.04.05 修正 ``connect_core`` 編碼回退機制僅支援單向（big5uao → utf-8），導致 ``UseTooManyResources`` 偵測失敗的問題。
| 2026.04.05 修正 ``_decode_screen`` 中 ``UseTooManyResources`` 匹配後未設定 ``find_target``，導致編碼回退覆蓋偵測結果的問題。
| 2026.04.05 偵測到 ``UseTooManyResources`` 時直接拋出例外，由上層處理重新連線。

| 2026.03.26 重構 ``parse_query_post`` 為 ``PostQueryResult`` dataclass，改善內部結構。

| 2025.10.18 PyPtt 支援 Python 3.14 Free Threaded。
| 2025.10.18 重構測試全面採用 pytest，終於可以一次測完所有功能了！
| 重構 CI/CD 流程。重構底層與批踢踢連線模組。

| 2025.09.26 支援 Python 3.13。
| 2025.09.07 新增 :doc:`api/get_post_list` API，可以批次取得文章列表。
| 2025.04.21 修正 get_newest_index 錯誤。
| 2024.12.24 修正推文解析錯誤。
| 2024.09.09 支援 websockets 13。

| 2022.12.20 PyPtt 1.0.3，logger 改採用以 logging_ 為基底。

.. _logging: https://docs.python.org/3/howto/logging.html

| 2022.12.19 發佈 :doc:`Docker Image <docker>`。

| 2022.12.18 PyPtt 新增 :doc:`service` 功能。

| 2022.12.08 PyPtt 1.0.1, 1.0.2，修正一些小錯誤

| 2022.12.08 PyPtt 1.0.0 正式發布。

| 2022.12.01 開發 頁面改名為 Roadmap。

| 2022.09.19 更換主題為 furo_。

.. _furo: https://sphinx-themes.org/sample-sites/furo/

| 2022.09.14 太棒了！我們終於有更新日誌了。