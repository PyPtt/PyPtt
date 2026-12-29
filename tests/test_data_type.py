import enum
import json

import pytest

import PyPtt
from PyPtt import check_value
from PyPtt import data_type

STR_ENUMS = [t for t in vars(data_type).values()
             if isinstance(t, enum.EnumMeta) and t.__module__ == data_type.__name__ and len(t)
             and not issubclass(t, int)]


@pytest.mark.parametrize('enum_type', STR_ENUMS)
def test_members_are_enum_members_whose_value_is_their_name(enum_type):
    for name, member in enum_type.__members__.items():
        assert type(getattr(enum_type, name)) is enum_type
        assert member.name == member.value == name
        assert enum_type(name) is member


def test_same_named_members_of_different_enums_are_distinguishable():
    assert not isinstance(data_type.PostField.title, data_type.MailField)


def test_result_dict_prints_and_serializes_like_plain_strings():
    result = {data_type.PostField.title: data_type.PostStatus.EXISTS}

    assert result['title'] == 'EXISTS'
    assert f'{result}' == "{'title': 'EXISTS'}"
    assert json.dumps(result) == '{"title": "EXISTS"}'


@pytest.mark.parametrize('value', ['AUTHOR', data_type.SearchType.AUTHOR])
def test_check_type_accepts_member_and_its_name(value):
    check_value.check_type(value, data_type.SearchType, 'search_type')


@pytest.mark.parametrize('value', ['author', 'BOARD', '', None, 1, ['AUTHOR']])
def test_check_type_rejects_anything_else(value):
    with pytest.raises(TypeError):
        check_value.check_type(value, data_type.SearchType, 'search_type')


def test_telnet_given_as_string_is_rejected_on_ptt1():
    # HTTP API 送來的字串是執行時才產生的，跟程式碼裡的字面值不是同一個物件
    connect_mode = ''.join(['TEL', 'NET'])

    with pytest.raises(PyPtt.ParameterError):
        PyPtt.API(host=PyPtt.HOST.PTT1, connect_mode=connect_mode, check_update=False)
