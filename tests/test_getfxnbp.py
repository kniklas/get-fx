import requests
from unittest.mock import call, patch

import pytest
from getfx.getfxnbp import GetFxNBP, GetFxNBPCross
from getfx import getfxnbp


STANDARD_RESPONSE_LIST = ["CHF", "203/A/NBP/2020", "2020-10-16", 4.2571]
CROSS_RATES = {"USD": 4.0, "EUR": 4.25, "JPY": 0.025931}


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


class ResponseGetMockRate(ResponseGetMockBase):
    def __init__(self, code, currency, rate):
        super().__init__(code)
        self._currency = currency
        self._rate = rate

    def json(self):
        json_response = {
            "table": "A",
            "code": self._currency,
            "rates": [
                {
                    "no": "203/A/NBP/2020",
                    "effectiveDate": "2020-10-16",
                    "mid": self._rate,
                }
            ],
        }
        return json_response


def get_cross_rates_mock(url):
    """Respond like NBP API with rate of the currency requested in URL."""
    currency = url.replace(getfxnbp.NBP_API_URL, "").split("/")[1].upper()
    if currency not in CROSS_RATES:
        return ResponseGetMock(404)
    return ResponseGetMockRate(200, currency, CROSS_RATES[currency])


def get_no_connection_mock(url):
    return ResponseGetMockNoConnection(200)


@pytest.fixture(name="getfx")
@patch.object(requests, "get", return_value=ResponseGetMock(200))
def fixture_getfx(mock_object, request):
    getfx = GetFxNBP()
    # Below is added as yield as teardown does not work

    def fin():
        getfx._delete()

    request.addfinalizer(fin)
    return getfx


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


@pytest.mark.parametrize(
    "currency, quote, expected_code, expected_rate",
    (
        ("USD", "EUR", "USD/EUR", 0.941176),
        ("EUR", "USD", "EUR/USD", 1.0625),
        ("JPY", "EUR", "JPY/EUR", 0.00610141),
        ("usd", "eur", "USD/EUR", 0.941176),
        ("USD", "USD", "USD/USD", 1),
        ("USD", "PLN", "USD/PLN", 4.0),
        ("PLN", "USD", "PLN/USD", 0.25),
        ("pln", "usd", "PLN/USD", 0.25),
    ),
)
@patch.object(requests, "get", side_effect=get_cross_rates_mock)
def test_cross_rate(mock_get, currency, quote, expected_code, expected_rate):
    getfx = GetFxNBPCross(currency, quote)
    assert getfx._currency_code == expected_code
    assert getfx._table_number == "203/A/NBP/2020"
    assert getfx._effective_date == "2020-10-16"
    assert getfx._rate == expected_rate


@pytest.mark.parametrize(
    "currency, quote, date, expected_paths",
    (
        ("USD", "EUR", None, ["/USD", "/EUR/2020-10-16"]),
        ("USD", "EUR", "2020-10-16", ["/USD/2020-10-16", "/EUR/2020-10-16"]),
        ("USD", "PLN", None, ["/USD"]),
        ("PLN", "USD", None, ["/USD"]),
        ("PLN", "USD", "2020-10-16", ["/USD/2020-10-16"]),
    ),
)
@patch.object(requests, "get", side_effect=get_cross_rates_mock)
def test_cross_rate_requests(mock_get, currency, quote, date, expected_paths):
    getfx = GetFxNBPCross(currency, quote, date)
    expected_urls = [getfxnbp.NBP_API_URL + path for path in expected_paths]
    assert mock_get.call_args_list == [call(url) for url in expected_urls]
    assert [fx._request_url for fx in getfx._lookups] == expected_urls


@patch.object(requests, "get", side_effect=get_cross_rates_mock)
def test_cross_rate_defaults(mock_get):
    with patch.dict(CROSS_RATES, {"CHF": 4.2571}):
        getfx = GetFxNBPCross()
    assert getfx._currency_code == "CHF/PLN"
    assert getfx._rate == 4.2571


@pytest.mark.parametrize(
    "currency, quote, expected_calls",
    (("USD", "XYZ", 2), ("XYZ", "USD", 1), ("PLN", "PLN", 0)),
)
@patch.object(requests, "get", side_effect=get_cross_rates_mock)
def test_cross_rate_exception(mock_get, currency, quote, expected_calls):
    with pytest.raises(ValueError):
        GetFxNBPCross(currency, quote)
    assert mock_get.call_count == expected_calls


@patch.object(requests, "get", side_effect=get_cross_rates_mock)
def test_main_cross_rate(mock_get, capsys):
    with pytest.raises(SystemExit) as exit_info:
        getfxnbp.init_cmd(["USD", "EUR", "-d", "2020-10-16"])
    assert mock_get.call_count == 2
    assert exit_info.value.code == 0
    output = capsys.readouterr()
    assert "Currency\t: USD/EUR\n" in output.out
    assert "Table number\t: 203/A/NBP/2020 " in output.out
    assert "Date\t\t: 2020-10-16\n" in output.out
    assert "FX rate\t\t: 0.941176\n" in output.out
    assert output.err == ""


@patch.object(requests, "get", side_effect=get_cross_rates_mock)
def test_cross_rate_request_timing(mock_get, capsys):
    timer = patch.object(
        getfxnbp, "perf_counter", side_effect=[10, 10.125, 20, 20.25]
    )
    with timer, pytest.raises(SystemExit) as exit_info:
        getfxnbp.init_cmd(["USD", "EUR", "--timing"])

    assert exit_info.value.code == 0
    assert capsys.readouterr().err == (
        f"GET {getfxnbp.NBP_API_URL}/USD took 0.125 s\n"
        f"GET {getfxnbp.NBP_API_URL}/EUR/2020-10-16 took 0.250 s\n"
    )


@pytest.mark.parametrize("flags", [[], ["--timing"]])
@pytest.mark.parametrize(
    "args, get_mock, code",
    [
        (["USD", "XYZ"], get_cross_rates_mock, 2),
        (["XYZ", "USD"], get_cross_rates_mock, 2),
        (["PLN", "PLN"], get_cross_rates_mock, 2),
        (["USD", "EUR"], get_no_connection_mock, 1),
    ],
)
def test_cross_rate_cmd_errors(args, get_mock, code, flags, capsys):
    with patch.object(requests, "get", side_effect=get_mock):
        with pytest.raises(SystemExit) as exit_info:
            getfxnbp.init_cmd(args + flags)
    assert exit_info.value.code == code
    assert capsys.readouterr().err == ""
