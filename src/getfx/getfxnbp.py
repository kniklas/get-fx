"""

GetFX NBP API module
====================

Module implements NBP specific API to retrieve FX rates.

Provides :py:func:`init_cmd()` function to parse command line attributes,
:py:class:`GetFxNBP` class which implements specific methods to
retrieve FX rates and :py:class:`GetFxNBPCross` class which calculates FX rate
between any two currencies from the rates retrieved by :py:class:`GetFxNBP`.

It depends on :py:mod:`~getfx.cmdparser` module which provides
:py:const:`~getfx.cmdparser.DEFAULT_CURRENCY` and
:py:func:`~getfx.cmdparser.parse_getfx()` method to parse command line
arguments. It uses :py:const:`NBP_API_URL` which contains URL for NBP API.

"""

import requests
import sys
from time import perf_counter

from getfx.cmdparser import DEFAULT_CURRENCY, parse_getfx
from getfx.getfx import GetFX

#: Defines NBP API URL used for requests
NBP_API_URL = "http://api.nbp.pl/api/exchangerates/rates/A"
#: Currency in which NBP quotes all FX rates
NBP_BASE_CURRENCY = "PLN"
#: Number of significant digits of FX rate calculated from two NBP FX rates
CROSS_RATE_DIGITS = 6


def init_cmd(test_args=None):
    """Parse command line attributes and create :py:class:`GetFxNBP` instance.

    It uses :py:func:`~getfx.cmdparser.parse_getfx` to parse command line
    attributes. It creates instance of :py:class:`GetFxNBP` to
    handle request and response from NBP API. When second currency is given,
    instance of :py:class:`GetFxNBPCross` is created instead, to get FX rate
    of the first currency expressed in the second one.
    With ``--timing``, successful requests also report their URL and
    elapsed time in seconds on standard error.

    :raises SystemExit: for incorrect command line attributes, with following
        exit codes:

        - `0` - no errors
        - `1` - no connection (see :py:meth:`~.GetFxNBP._get_response` method)
        - `2` - incorrect date or currency parameter

    """

    args = parse_getfx(test_args)
    try:
        if args.quote is None:
            getfx = GetFxNBP(args.currency, date=args.date)
            lookups = [getfx]
        else:
            getfx = GetFxNBPCross(args.currency, args.quote, date=args.date)
            lookups = getfx._lookups
        print(getfx)
        if args.timing:
            for lookup in lookups:
                print(
                    f"GET {lookup._request_url} took {lookup._elapsed:.3f} s",
                    file=sys.stderr,
                )
        sys.exit(0)
    except ValueError:
        print("Wrong currency or date. Use '-h' option to display help.")
        raise SystemExit(2)


class GetFxNBP(GetFX):
    """Subclass of :py:class:`~getfx.getfx.GetFX` class to implement NBP
    specific FX retrieval logic.

    It does not provide public methods, instead it is assumed when instance is
    created, NBP API is invoked and FX rate retrieved. Access to retrieved rate
    is achieved via printing the instance using overridden: :py:meth:`.__str__`
    method.
    """

    def __init__(self, currency=DEFAULT_CURRENCY, date=None):
        """Set-up instance attributes and invoke FX request."""
        super().__init__()
        self._get_response(currency, date)

    def _delete(self):
        """Print object teardown message for debugging only."""
        print("--Teardown--")

    def _get_request_url(self, currency, date):
        """Return request URL for NBP API."""
        if date:
            url = "/".join([NBP_API_URL, currency, date])
        else:
            url = "/".join([NBP_API_URL, currency])
        return url

    def _store_response(self, resp):
        """Store response in instance attributes from received JSON."""
        api_resp = resp.json()["rates"][0]
        self._table_number = api_resp["no"]
        self._effective_date = api_resp["effectiveDate"]
        self._rate = api_resp["mid"]
        self._currency_code = resp.json()["code"]

    def _get_response(self, currency, date=None):
        """Receive JSON response from FX provider.

        :raises ValueError:  incorrect request parameters
        :raises ConnectionError: with exit code(1) when lack of internet
            connection

        """
        self._request_url = self._get_request_url(currency, date)
        try:
            start = perf_counter()
            resp = requests.get(self._request_url)
            self._elapsed = perf_counter() - start
            self._store_response(resp)
        except requests.exceptions.ConnectionError:
            print("No connection to NBP API!")
            sys.exit(1)
        else:
            if resp.status_code == 404:
                raise ValueError(
                    "Incorrect currency code: {} or date: {}".format(
                        currency, date
                    )
                )


class GetFxNBPCross(GetFX):
    """Subclass of :py:class:`~getfx.getfx.GetFX` class to calculate FX rate
    between any two currencies from NBP FX rates.

    NBP quotes all currencies to PLN only, so FX rate of ``currency``
    expressed in ``quote`` currency is calculated as::

        currency/quote = (currency/PLN) / (quote/PLN)

    Rate of each currency is retrieved by its own :py:class:`GetFxNBP`
    instance, kept in ``_lookups``. PLN is accepted as any of two currencies
    and does not need a request, as its rate to PLN is always 1.

    Like :py:class:`GetFxNBP` it does not provide public methods: FX rates are
    retrieved when instance is created and the result is available via
    inherited :py:meth:`~getfx.getfx.GetFX.__str__` method.
    """

    def __init__(
        self, currency=DEFAULT_CURRENCY, quote=NBP_BASE_CURRENCY, date=None
    ):
        """Retrieve FX rates of both currencies and store the cross rate.

        Second currency is always requested for effective date of the first
        one, so both FX rates come from the same NBP table also when ``date``
        is not given.

        :raises ValueError: incorrect request parameters or both currencies
            are PLN, because then there is no NBP table to refer to

        """
        super().__init__()
        self._lookups = []
        base = self._lookup(currency, date)
        if base:
            date = base._effective_date
        quoted = self._lookup(quote, date)
        source = base or quoted
        if source is None:
            raise ValueError(
                "No NBP FX rate for: {0}/{0}".format(NBP_BASE_CURRENCY)
            )
        self._currency_code = "/".join(
            fx._currency_code if fx else NBP_BASE_CURRENCY
            for fx in (base, quoted)
        )
        self._table_number = source._table_number
        self._effective_date = source._effective_date
        self._rate = base._rate if base else 1
        if quoted:
            self._rate = float(
                "{:.{}g}".format(self._rate / quoted._rate, CROSS_RATE_DIGITS)
            )

    def _lookup(self, currency, date):
        """Return :py:class:`GetFxNBP` instance with FX rate of currency.

        Return ``None`` for PLN, as NBP does not publish FX rate for it.
        """
        if currency.upper() == NBP_BASE_CURRENCY:
            return None
        lookup = GetFxNBP(currency, date=date)
        self._lookups.append(lookup)
        return lookup
