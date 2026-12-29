Examples
========

Typical use cases
-----------------

You can use the package from command line (example using Linux or MacOS):

* ``getfx`` - will return today FX from default currency (CHF)
* ``getfx USD`` - will return today FX for USD
* ``getfx USD -d 2020-10-03`` - will return USD FX on 3rd October 2020
* ``getfx USD EUR`` - will return today FX for USD expressed in EUR
* ``getfx -h`` - display help

Eventually you can run package using ``python3`` command:

* ``python3 -m getfx`` - same as first example above
* ``python3 -m getfx USD`` - same as second example above


FX rate between any two currencies
----------------------------------

NBP publishes FX rates to PLN only. When you give second currency, GetFX
retrieves NBP rates of both currencies from the same NBP table and divides
them, so the result is FX rate of the first currency expressed in the second
one (rounded to 6 significant digits):

.. code-block:: console

   $ getfx USD EUR -d 2020-10-16
   Currency        : USD/EUR
   Table number    : 203/A/NBP/2020
   Date            : 2020-10-16
   FX rate         : 0.854343

PLN can be used as any of two currencies: ``getfx PLN EUR`` returns how many
EUR you get for 1 PLN and ``getfx USD PLN`` returns the same rate as
``getfx USD``.

Please note this is rate calculated from average NBP rates, so it can differ
from the rate quoted for the same pair by other FX providers.


Timing a request
----------------

Use ``--timing`` to see the request URL and the time spent fetching the
response, including the download. The timer stops before JSON parsing.

.. code-block:: console

   $ getfx CHF -d 2020-10-16 --timing > rate.txt
   GET http://api.nbp.pl/api/exchangerates/rates/A/CHF/2020-10-16 took 0.125 s

The timing line goes to standard error only after a successful lookup.
For FX rate between two currencies there is one line for each request.
The file ``rate.txt`` contains the usual rate output.


Using GetFX behind proxy
------------------------

It is preferred to follow the same instructions as for `How to use pip behind a proxy <https://leifengblog.net/blog/how-to-use-pip-behind-a-proxy/>`_. GetFX uses ``http_proxy`` system variable.
