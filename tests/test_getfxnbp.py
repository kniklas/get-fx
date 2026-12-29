import requests
from unittest.mock import patch

import pytest
from getfx.getfxnbp import GetFxNBP
from getfx import getfxnbp


STANDARD_RESPONSE_LIST = ["CHF", "203/A/NBP/2020", "2020-10-16", 4.2571]


class ResponseGetMockBase(object):
    def __init__(self, code):
        self.status_code = code


class ResponseGetMockNoConnection(ResponseGetMockBase):
    def __init__(self, code):
        super().__init__(code)

    @staticmethod
    def json():
        raise requests.exceptions.ConnectionError


class ResponseGetMock(ResponseGetMockBase):
    def __init__(self, code):
        super().__init__(code)

    @staticmethod
    def json():
        json_response = {
            "table": "A",
            "currency": "frank szwajcarski",
            "code": "CHF",
            "rates": [
                {
                    "no": "203/A/NBP/2020",
                    "effectiveDate": "2020-10-16",
                    "mid": 4.2571,
                }
            ],
        }
        return json_response


@pytest.fixture(name="getfx")
def fixture_getfx():
    # patch.object must be a context manager here, not a decorator:
    # the decorator wrapper is not a generator function, so pytest
    # would hand tests the generator object itself and the mock
    # would be restored before GetFxNBP() ever runs (issue #2).
    # The yield stays outside the `with` block so the mock covers
    # only construction, as with the previous addfinalizer version.
    with patch.object(requests, "get", return_value=ResponseGetMock(200)):
        getfx = GetFxNBP()
    yield getfx
    getfx._delete()


def test_getfx_initialization(getfx):
    assert getfx


@pytest.mark.parametrize(
    "currency, date, expected_url",
    (
        ("CHF", None, "http://api.nbp.pl/api/exchangerates/rates/A/CHF"),
        (
            "CHF",
            "2020-10-16",
            "http://api.nbp.pl/api/exchangerates/rates/A/CHF/2020-10-16",
        ),
        ("EUR", None, "http://api.nbp.pl/api/exchangerates/rates/A/EUR"),
        ("USD", None, "http://api.nbp.pl/api/exchangerates/rates/A/USD"),
    ),
)
def test_URL_for_date_and_currency(getfx, currency, date, expected_url):
    assert getfx._get_request_url(currency, date) == expected_url


@patch.object(requests, "get", return_value=ResponseGetMock(404))
def test_mocked_URL_exception(mock_object):
    with pytest.raises(ValueError):
        getfx = GetFxNBP("R")
        getfx._delete()
    assert mock_object


@patch.object(requests, "get", return_value=ResponseGetMockNoConnection(200))
def test_no_connection(mock_object):
    with pytest.raises(SystemExit) as wrapped_exit:
        getfx = GetFxNBP()
        getfx._delete()
    assert wrapped_exit.typename == "SystemExit"
    assert wrapped_exit.value.code == 1


def test_mocked_json(getfx):
    assert getfx._rate == 4.2571


@pytest.mark.parametrize(
    "currency, date, expected_result",
    (
        ("CHF", None, STANDARD_RESPONSE_LIST),
        ("CHF", "2020-10-16", STANDARD_RESPONSE_LIST),
    ),
)
@patch.object(requests, "get", return_value=ResponseGetMock(200))
def test_mocked_store_response(mock_object, currency, date, expected_result):
    getfx = GetFxNBP(currency, date)
    assert getfx._currency_code == expected_result[0]
    assert getfx._table_number == expected_result[1]
    assert getfx._effective_date == expected_result[2]
    assert getfx._rate == expected_result[3]
    getfx._delete()


@patch.object(requests, "get", return_value=ResponseGetMock(200))
def test_main(mock_object, capsys):
    with pytest.raises(SystemExit) as exit_info:
        getfxnbp.init_cmd([])
    mock_object.assert_called_once_with(getfxnbp.NBP_API_URL + "/CHF")
    assert exit_info.value.code == 0
    output = capsys.readouterr()
    assert "FX rate\t\t: 4.2571" in output.out
    assert output.err == ""


@patch.object(requests, "get", return_value=ResponseGetMock(200))
def test_request_timing(mock_get, capsys):
    args = ["CHF", "-d", "2020-10-16"]
    with pytest.raises(SystemExit):
        getfxnbp.init_cmd(args)
    normal = capsys.readouterr()
    mock_get.reset_mock()

    with patch.object(getfxnbp, "perf_counter", side_effect=[10, 10.125]):
        with pytest.raises(SystemExit) as exit_info:
            getfxnbp.init_cmd(args + ["--timing"])

    url = getfxnbp.NBP_API_URL + "/CHF/2020-10-16"
    mock_get.assert_called_once_with(url)
    assert exit_info.value.code == 0
    timed = capsys.readouterr()
    assert timed.out == normal.out
    assert timed.err == f"GET {url} took 0.125 s\n"


@pytest.mark.parametrize("flags", [[], ["--timing"]])
@pytest.mark.parametrize(
    "response, code",
    [(ResponseGetMock(404), 2), (ResponseGetMockNoConnection(200), 1)],
)
def test_cmd_errors(response, code, flags, capsys):
    with patch.object(requests, "get", return_value=response) as mock_get:
        with pytest.raises(SystemExit) as exit_info:
            getfxnbp.init_cmd(["US"] + flags)
    mock_get.assert_called_once()
    assert exit_info.value.code == code
    assert capsys.readouterr().err == ""
