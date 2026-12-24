例外
========
| 這裡介紹 PyPtt 的例外。
| 可以用 try...except... 來處理。

| 例外的種類

.. py:exception:: PyPtt.exceptions.UnknownError
    :module: PyPtt

    未知的錯誤，例如 PTT 停在 PyPtt 認不得的畫面。例外訊息多半會附上當時的畫面。

.. py:exception:: PyPtt.exceptions.RequireLogin
    :module: PyPtt

    需要登入。

.. py:exception:: PyPtt.exceptions.NoPermission
    :module: PyPtt

    沒有權限。

.. py:exception:: PyPtt.exceptions.LoginError
    :module: PyPtt

    登入失敗。

.. py:exception:: PyPtt.exceptions.TwoFactorAuthRequired
    :module: PyPtt

    此帳號需要兩階段驗證(2FA)，或送出的驗證碼錯誤。連線會停在 PTT 的驗證碼輸入畫面，請由 app 取得驗證碼後呼叫
    :doc:`api/login_logout` 的 ``submit_otp`` 繼續登入。繼承自 :py:exc:`PyPtt.exceptions.LoginError`。

.. py:exception:: PyPtt.exceptions.NoFastComment
    :module: PyPtt

    無法快速推文。

.. py:exception:: PyPtt.exceptions.NoSuchUser
    :module: PyPtt

    查無此使用者。

.. py:exception:: PyPtt.exceptions.NoSuchMail
    :module: PyPtt

    查無此信件。

.. py:exception:: PyPtt.exceptions.NoMoney
    :module: PyPtt

    餘額不足。

.. py:exception:: PyPtt.exceptions.NoSuchBoard
    :module: PyPtt

    查無此看板。

.. py:exception:: PyPtt.exceptions.ConnectionClosed
    :module: PyPtt

    連線已關閉。

.. py:exception:: PyPtt.exceptions.UnregisteredUser
    :module: PyPtt

    未註冊使用者。

.. py:exception:: PyPtt.exceptions.MultiThreadOperated
    :module: PyPtt

    同時使用多個 thread 呼叫 PyPtt 。

.. py:exception:: PyPtt.exceptions.WrongIDorPassword
    :module: PyPtt

    帳號或密碼錯誤。

.. py:exception:: PyPtt.exceptions.WrongPassword
    :module: PyPtt

    密碼錯誤。

.. py:exception:: PyPtt.exceptions.LoginTooOften
    :module: PyPtt

    登入太頻繁。

.. py:exception:: PyPtt.exceptions.UseTooManyResources
    :module: PyPtt

    使用過多資源。

.. py:exception:: PyPtt.exceptions.HostNotSupport
    :module: PyPtt

    主機不支援。詳見 :ref:`host`。

.. py:exception:: PyPtt.exceptions.CantComment
    :module: PyPtt

    禁止推文。

.. py:exception:: PyPtt.exceptions.CantResponse
    :module: PyPtt

    已結案並標記, 不得回應。

.. py:exception:: PyPtt.exceptions.NeedModeratorPermission
    :module: PyPtt

    需要版主權限。

.. py:exception:: PyPtt.exceptions.ConnectError
    :module: PyPtt

    連線失敗。

.. py:exception:: PyPtt.exceptions.NoSuchPost
    :module: PyPtt

    文章不存在。

.. py:exception:: PyPtt.exceptions.CanNotUseSearchPostCode
    :module: PyPtt

    無法使用搜尋文章代碼。

.. py:exception:: PyPtt.exceptions.UserHasPreviouslyBeenBanned
    :module: PyPtt

    `水桶`_ 使用者，但已經被 `水桶`_。

.. py:exception:: PyPtt.exceptions.MailboxFull
    :module: PyPtt

    信箱已滿。

.. py:exception:: PyPtt.exceptions.NoSearchResult
    :module: PyPtt

    搜尋結果為空。

.. py:exception:: PyPtt.exceptions.OnlySecureConnection
    :module: PyPtt

    只能使用安全連線。

.. py:exception:: PyPtt.exceptions.SetContactMailFirst
    :module: PyPtt

    請先設定聯絡信箱。

.. py:exception:: PyPtt.exceptions.ResetYourContactEmail
    :module: PyPtt

    請重新設定聯絡信箱。

.. py:exception:: PyPtt.exceptions.ParameterError
    :module: PyPtt

    參數錯誤，呼叫時傳入的參數值或組合不合法（例如 :doc:`api/post` 於 ``anonymous=False``
    時仍傳入 ``display_id``）。

.. py:exception:: PyPtt.exceptions.PostInDigest
    :module: PyPtt

    文章已收入看板文摘，PTT 拒絕刪除。請先在文章列表按 g 解除文摘。

.. py:exception:: PyPtt.exceptions.BadPostNotRecorded
    :module: PyPtt

    板主刪除他人文章並指定 :ref:`bad-post-type` 時，文章已成功刪除，但 PTT 端沒有完成惡退（劣文）
    記錄流程（例如文章太舊而跳過惡退選單）。呼叫端應理解「刪除成功，但惡退未記錄」。

.. _水桶: https://pttpedia.fandom.com/zh/wiki/%E6%B0%B4%E6%A1%B6