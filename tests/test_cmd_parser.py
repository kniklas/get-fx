import pytest
from getfx.cmdparser import parse_getfx


def test_empty_currency():
    assert parse_getfx([]).currency == "CHF"


def test_empty_quote_currency():
    assert parse_getfx([]).quote is None
    assert parse_getfx(["USD"]).quote is None


@pytest.mark.parametrize(
    "args, expected_date",
    (
        (["USD", "EUR"], None),
        (["USD", "EUR", "-d", "2020-01-20"], "2020-01-20"),
        (["-d", "2020-01-20", "USD", "EUR"], "2020-01-20"),
    ),
)
def test_with_quote_currency(args, expected_date):
    assert parse_getfx(args).currency == "USD"
    assert parse_getfx(args).quote == "EUR"
    assert parse_getfx(args).date == expected_date


def test_timing_is_opt_in():
    assert not parse_getfx([]).timing
    assert parse_getfx(["--timing"]).timing


@pytest.mark.parametrize(
    "args, expected_currency, expected_date",
    (
        (["USD", "-d", "2020-01-20"], "USD", "2020-01-20"),
        (["-d", "2020-01-20"], "CHF", "2020-01-20"),
        (["USD"], "USD", None),
    ),
)
def test_with_currency_and_date(args, expected_currency, expected_date):
    assert parse_getfx(args).currency == expected_currency
    assert parse_getfx(args).date == expected_date
