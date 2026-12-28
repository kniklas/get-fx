Examples
========

Typical use cases
-----------------

You can use the package from command line (example using Linux or MacOS):

* ``getfx`` - will return today FX from default currency (CHF)
* ``getfx USD`` - will return today FX for USD
* ``getfx USD -d 2020-10-03`` - will return USD FX on 3rd October 2020
* ``getfx -h`` - display help

Eventually you can run package using ``python3`` command:

* ``python3 -m getfx`` - same as first example above
* ``python3 -m getfx USD`` - same as second example above


Timing a request
----------------

Use ``--timing`` to see the request URL and the time spent fetching the
response, including the download. The timer stops before JSON parsing.

.. code-block:: console

   $ getfx CHF -d 2020-10-16 --timing > rate.txt
   GET http://api.nbp.pl/api/exchangerates/rates/A/CHF/2020-10-16 took 0.125 s

The timing line goes to standard error only after a successful lookup.
The file ``rate.txt`` contains the usual rate output.


Using GetFX behind proxy
------------------------

It is preferred to follow the same instructions as for `How to use pip behind a proxy <https://leifengblog.net/blog/how-to-use-pip-behind-a-proxy/>`_. GetFX uses ``http_proxy`` system variable.
