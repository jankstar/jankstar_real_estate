# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"""
Kreditoren (Lieferanten-Partner) für Demodaten im Tryton-Modul real_estate anlegen.

Das Skript legt folgende party.party-Datensätze als Kreditoren an:

  - Land Berlin               (Grundsteuer)
      Klosterstraße 47, 10179 Berlin
  - Allianz AG                (Gebäudeversicherung)
      Potsdamer Platz 1, 10785 Berlin
  - Berliner Wasserbetriebe   (Wasserrechnung)
      Neue Jüdenstraße 1, 10179 Berlin
  - Gas AG                    (Heizkosten Gas)
      Unter den Linden 10, 10117 Berlin
  - BSR                       (Straßenreinigung und Müll)
      Ringbahnstraße 96, 12103 Berlin
  - Reinigung Müller GmbH     (Hausreinigung)
      Berliner Straße 12, 13507 Berlin
  - B&O GmbH                  (Hausmeisterservice)
      Tempelhofer Damm 2, 12101 Berlin
  - Gartenpflege GaLa         (Gartenpflege)
      Gärtnerstraße 5, 12623 Berlin
  - Vattenfall GmbH           (Hausstrom)
      Chausseestraße 23, 10115 Berlin
  - Schornsteinfeger Krüger   (Schornsteinfegerleistungen)
      Rauchstraße 7, 10787 Berlin
  - Vailand GmbH              (Heizungswartung)
      Wärmestraße 2, 14109 Berlin

Jede Party erhält:
  - Telefon und E-Mail: lieferant_<n>@example.org (n = Reihenfolge oben,
    1-11) und 030 23125 501 ... 511 (Bereich für Film und Fernsehen,
    getrennt von den Mietern aus demo_contracts.py mit 001 ff.)
  - Kategorie 'Lieferant' (falls in der DB vorhanden)
  - Partei-Rolle 'Lieferanten' (real_estate.party.role_number, Nummer
    40000, Standarddaten core/party.xml); fehlt sie, nur eine Warnung
  - Eine Rechnungsadresse (invoice=True) und Lieferadresse (delivery=True)

Das Skript ist idempotent: es bricht ab, wenn "Land Berlin" als Party
bereits in der Datenbank existiert.

Exit-Codes: 0 = ausgeführt, 1 = Fehler, 2 = falscher Aufruf (argparse),
3 = Daten vorhanden, nichts angelegt (EXIT_EXISTS; demo_run.py zeigt den
Schritt als "übersprungen").

Verwendung:
    python tests/demo_kreditor.py --database <Datenbankname> [--config <trytond.conf>]
"""

import argparse
import sys

from proteus import Model, config

# Exit code "data exist, nothing created" (demo_run.py shows the step as
# skipped); 0 = done, 1 = error, 2 = wrong call (argparse)
EXIT_EXISTS = 3

# Party role 'Suppliers' (core/party.xml) - looked up by number
SUPPLIER_ROLE_NUMBER = 40000

KREDITOREN = [
    {
        'name': 'Land Berlin',
        'comment': 'Grundsteuer',
        'street_name': 'Klosterstraße',
        'building_number': '47',
        'postal_code': '10179',
        'city': 'Berlin',
    },
    {
        'name': 'Allianz AG',
        'comment': 'Gebäudeversicherung',
        'street_name': 'Potsdamer Platz',
        'building_number': '1',
        'postal_code': '10785',
        'city': 'Berlin',
    },
    {
        'name': 'Berliner Wasserbetriebe',
        'comment': 'Wasserrechnung',
        'street_name': 'Neue Jüdenstraße',
        'building_number': '1',
        'postal_code': '10179',
        'city': 'Berlin',
    },
    {
        'name': 'Gas AG',
        'comment': 'Heizkosten Gas',
        'street_name': 'Unter den Linden',
        'building_number': '10',
        'postal_code': '10117',
        'city': 'Berlin',
    },
    {
        'name': 'BSR',
        'comment': 'Straßenreinigung und Müll',
        'street_name': 'Ringbahnstraße',
        'building_number': '96',
        'postal_code': '12103',
        'city': 'Berlin',
    },
    {
        'name': 'Reinigung Müller GmbH',
        'comment': 'Hausreinigung',
        'street_name': 'Berliner Straße',
        'building_number': '12',
        'postal_code': '13507',
        'city': 'Berlin',
    },
    {
        'name': 'B&O GmbH',
        'comment': 'Hausmeisterservice',
        'street_name': 'Tempelhofer Damm',
        'building_number': '2',
        'postal_code': '12101',
        'city': 'Berlin',
    },
    {
        'name': 'Gartenpflege GaLa',
        'comment': 'Gartenpflege',
        'street_name': 'Gärtnerstraße',
        'building_number': '5',
        'postal_code': '12623',
        'city': 'Berlin',
    },
    {
        'name': 'Vattenfall GmbH',
        'comment': 'Hausstrom',
        'street_name': 'Chausseestraße',
        'building_number': '23',
        'postal_code': '10115',
        'city': 'Berlin',
    },
    {
        'name': 'Schornsteinfeger Krüger',
        'comment': 'Schornsteinfegerleistungen',
        'street_name': 'Rauchstraße',
        'building_number': '7',
        'postal_code': '10787',
        'city': 'Berlin',
    },
    {
        'name': 'Vailand GmbH',
        'comment': 'Heizungswartung',
        'street_name': 'Wärmestraße',
        'building_number': '2',
        'postal_code': '14109',
        'city': 'Berlin',
    },
]


def connect(database: str, cfg_file: str | None) -> None:
    if cfg_file:
        config.set_trytond(database=database, config_file=cfg_file)
    else:
        config.set_trytond(database=database)


def get_country_de():
    Country = Model.get('country.country')
    results = Country.find([('code', '=', 'DE')])
    return results[0] if results else None


def get_lang_de():
    Lang = Model.get('ir.lang')
    results = Lang.find([('code', '=', 'de')])
    return results[0] if results else None


def get_supplier_category():
    Category = Model.get('party.category')
    results = Category.find([('name', 'ilike', '%lieferant%')])
    return results[0] if results else None


def get_role_number(number: int, label: str):
    """Party role (real_estate.party.role_number) by its number -
    language independent; None with a warning when it is missing."""
    RoleNumber = Model.get('real_estate.party.role_number')
    results = RoleNumber.find([('number', '=', number)])
    if not results:
        print(f'  Warnung: Partei-Rolle {label} (Nummer {number}) nicht '
              'gefunden - Parteien bleiben ohne Partei-Rolle.')
        return None
    return results[0]


# Contact of the suppliers (V6): e-mail lieferant_<n>@example.org (reserved
# example domain), phone 030 23125 <nnn> from 501 on (range for film and
# TV; the tenants of demo_contracts.py use 001 and above)
SUPPLIER_PHONE_PREFIX = '030 23125'
SUPPLIER_PHONE_START = 501


def add_contact_mechanisms(party, number: int) -> str:
    """Phone and e-mail of the n-th supplier; returns the text for the
    output."""
    ContactMechanism = Model.get('party.contact_mechanism')
    email = f'lieferant_{number}@example.org'
    phone = f'{SUPPLIER_PHONE_PREFIX} {SUPPLIER_PHONE_START + number - 1:03d}'
    for type_, value in (('phone', phone), ('email', email)):
        ContactMechanism(party=party, type=type_, value=value).save()
    return f'{phone}, {email}'


def create_kreditor(data: dict, country, lang, category,
                    role_number=None, number: int = 1) -> None:
    Party = Model.get('party.party')
    Address = Model.get('party.address')

    party = Party()
    party.name = data['name']
    if lang:
        party.lang = lang
    if hasattr(party, 'supplier') :
        party.supplier = True
    if role_number:
        party.role_number = role_number
    party.save()

    if party.addresses:
        address = party.addresses[0]
    else:
        address = Address()
        address.party = party

    address.street_name = data['street_name']
    if data.get('building_number'):
        address.building_number = data['building_number']
    address.postal_code = data['postal_code']
    address.city = data['city']
    if country:
        address.country = country
    address.invoice = True
    address.delivery = True
    address.save()
    contact = add_contact_mechanisms(party, number)

    print(
        f'  Kreditor: {party.name} (id={party.id})'
        f' — {data["street_name"]} {data.get("building_number", "")},'
        f' {data["postal_code"]} {data["city"]}'
        f'  [{data["comment"]}]  {contact}'
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, help='Tryton-Datenbankname')
    parser.add_argument('--config', default=None, help='Pfad zur trytond.conf')
    args = parser.parse_args()

    connect(args.database, args.config)

    # Idempotenz: abbrechen, wenn "Land Berlin" bereits existiert
    Party = Model.get('party.party')
    if Party.find([('name', '=', 'Land Berlin')]):
        print('Party "Land Berlin" existiert bereits. Abbruch (Exit-Code 3).')
        sys.exit(EXIT_EXISTS)

    country = get_country_de()
    lang = get_lang_de()
    category = get_supplier_category()
    supplier_role = get_role_number(SUPPLIER_ROLE_NUMBER, 'Lieferanten')

    print('Lege Kreditoren an ...')
    for number, data in enumerate(KREDITOREN, 1):
        create_kreditor(data, country, lang, category, supplier_role,
            number)

    print('Fertig.')


if __name__ == '__main__':
    main()
