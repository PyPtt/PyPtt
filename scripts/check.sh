#!/usr/bin/env bash
# CI 與 Plyline 合併前共用這支，測試清單只維護這一份
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [ -z "${CI:-}" ]; then
  [ -x .venv/bin/python ] || uv venv -q
  uv pip install -q -p .venv -e '.[dev]'
  PATH="$PWD/.venv/bin:$PATH"
fi

# 有帳號設定時 tests/conftest.py 會登入真正的 PTT，踢掉同帳號的其他連線
unset PTT1_ID PTT1_PW PTT2_ID PTT2_PW TEST_USER MOD_BOARD PTT_HOST
export PYTHON_DOTENV_DISABLED=1

flake8 PyPtt/ --count --select=E9,F63,F7,F82 --show-source --statistics
# 風格問題只列出，不擋合併
flake8 PyPtt/ --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics

python -m pytest -q \
  tests/test_init.py \
  tests/test_data_type.py \
  tests/test_i18n.py \
  tests/test_exceptions.py \
  tests/test_logger.py \
  tests/test_vt100_parser.py \
  tests/test_get_post_list_parser.py \
  tests/test_pyte_parity.py \
  tests/test_del_post_unit.py \
  tests/test_del_post_remove_flow.py \
  tests/test_set_post_template.py \
  tests/test_backup_param.py \
  tests/test_mail_send_flow.py \
  tests/test_get_board_info_parser.py \
  tests/test_board_setting_flow.py \
  tests/test_connect_core_timeout.py \
  tests/test_incremental_parity.py \
  tests/test_parse_query_post.py \
  tests/test_get_post_parser.py \
  tests/test_get_content_formula.py \
  tests/test_uao_codec.py \
  tests/test_new_screen_fixes.py \
  tests/test_websocket_endpoint.py \
  tests/test_two_factor_auth.py \
  tests/test_keystroke_injection.py \
  tests/test_service_dispatch.py \
  tests/test_api_server_auth.py \
  tests/test_comment_rating_screens.py
