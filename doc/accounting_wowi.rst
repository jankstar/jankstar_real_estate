*****************
Accounting / WoWi
*****************

The ``wowi/`` directory contains a German "Kontenrahmen der
Wohnungswirtschaft" (WoWi, housing-industry chart of accounts) as XML
templates loaded at module installation:

- Account types and accounts
- Tax groups, tax templates, tax code templates, tax code line templates
- Tax rule templates

Additions to the standard chart in group 27 *Flüssige Mittel* (generic, no
bank names):

- 2741 *Bank – Transferkonto Ausgang (Zahlungsausgang)*, reconcilable:
  counterpart of payment runs
- 2742 *Bank – Transferkonto Eingang (Lastschrift)*, reconcilable:
  counterpart of direct debit runs
- 2750 *Festgeld / Termingeld*: fixed-term deposits
- sub-group 279 with 2790 *Geldtransit*, reconcilable (account type
  *Geldtransit*): transfers between current and deposit account

2740 *Guthaben bei Kreditinstituten* stays the current account, 2700
*Schecks* and 2710 *Kassenbestand* are unchanged. An existing company gets
the new accounts with *Update Chart of Accounts* after
``trytond-admin -u real_estate``. ``tests/demo_setup.py`` (E7) names the
accounts of the demo company after its house bank and sets *Override
Template* so that the update keeps the names.

https://www.intex-publishing.de/pdf/Kontenrahmen_Wohnungswirtschaft.pdf
https://www.intex-publishing.de/pdf/Kontenrahmen_Immobilienwirtschaft.pdf
