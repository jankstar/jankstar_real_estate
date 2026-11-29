# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"""
Bankverbindungen und SEPA-Mandate für die Demodaten anlegen (Block Q10 S3).

Zweck:
    Voraussetzung der Zahlläufe (pain.001 / pain.008) und der Zuordnung
    der Kontoauszüge (camt.053), specs/spezifikation-zahlungsverkehr.md.

Voraussetzungen:
    demo_setup.py (E7 Hausbank, E8 Zahlungsverkehr), demo_kreditor.py,
    demo_contracts.py.

Ablauf:
    B1  Banken der Gegenseite (Partei mit Partei-Rolle "Banks", BIC):
        Berliner Sparkasse (10050000, aus demo_setup.py E7), Postbank
        (10010010), Deutsche Kreditbank (12030000), Deutsche Bank
        (10070000).
    B2  Kreditoren (Partei-Rolle "Suppliers"): alle erhalten ein Bankkonto
        (Inhaber = Partei, EUR, IBAN) - für die SEPA-Überweisung ihrer
        offenen Verbindlichkeiten.
    B3  Lastschriftzahler: jeder zweite Mieter, die Parteien "Mieter N"
        und "Gewerbemieter N" mit ungeradem N. Sie erhalten ein Bankkonto
        und je Vertrag, in dem sie Vertragspartner sind (nicht Entwurf,
        nicht storniert), ein SEPA-Mandat: Kennung = Vertragsnummer, Typ
        wiederkehrend, immer RCUR (ein Zahlungsblock je Lastschriftlauf),
        Schema CORE, Unterschrift = Vertragsbeginn, Konto = IBAN des
        Mieters, Adresse = erste Adresse der Partei, Zustand gültig
        (Standard: beantragen, bestätigen).
    Die übrigen Mieter (gerades N) bleiben ohne Bankverbindung; sie
    überweisen die Miete mit der Vertragsnummer im Verwendungszweck
    (simulierte Bank, demo_sepa.py).

    IBAN: fiktive Kontonummer mit gültiger Prüfziffer (ISO 7064 Mod 97),
    fest aus der Partei gebildet und damit wiederholbar: Kreditor i (in
    der Reihenfolge des Namens) 9000000000 + i, Mieter N 9000100000 + N,
    Gewerbemieter N 9000200000 + N; BLZ reihum aus BANKS.

    Vorhanden: Bank über die BIC, Bankkonto über die IBAN, Mandat über
    die Kennung in der Gesellschaft. Ein vorhandenes Bankkonto einer
    Partei mit anderer IBAN bleibt (Hinweis), das Mandat nutzt dann das
    vorhandene Konto.

Verwendung:
    python tests/demo_bank.py --database <Datenbankname> [--config <trytond.conf>]

Exit-Codes:
    0 = etwas angelegt oder gesetzt, 1 = Fehler, 2 = falscher Aufruf (argparse),
    3 = alles vorhanden, nichts angelegt (EXIT_EXISTS; demo_run.py zeigt
    den Schritt als "übersprungen").
"""

import argparse
import re
import sys

from proteus import Model, config

# Exit code "everything exists, nothing created" (demo_run.py shows the
# step as skipped); 0 = done, 1 = error, 2 = wrong call (argparse)
EXIT_EXISTS = 3

# (bank code, BIC, name) - the first is the house bank of demo_setup.py E7
BANKS = [
    ('10050000', 'BELADEBEXXX', 'Berliner Sparkasse'),
    ('10010010', 'PBNKDEFFXXX', 'Postbank'),
    ('12030000', 'BYLADEM1001', 'Deutsche Kreditbank'),
    ('10070000', 'DEUTDEBBXXX', 'Deutsche Bank'),
    ]
# party roles (core/party.xml) by XML id
BANK_ROLE = 'real_estate.party_role_number_bank'
SUPPLIER_ROLE = 'real_estate.party_role_number_supplier'
CURRENCY = 'EUR'
LANG = 'de'
COUNTRY = 'DE'

# account numbers per party kind
CREDITOR_BASE = 9000000000
TENANT_BASES = {'Mieter': 9000100000, 'Gewerbemieter': 9000200000}
TENANT_NAME = re.compile(r'^(Mieter|Gewerbemieter) (\d+)$')

MANDATE_TYPE = 'recurrent'
MANDATE_SCHEME = 'CORE'


def german_iban(bank_code, account_number):
    """IBAN of a German bank code (8 digits) and account number (up to 10
    digits) with the check digits of ISO 7064 Mod 97-10."""
    bban = f'{bank_code:0>8}{account_number:0>10}'
    # 'DE' = 13 14, check digits 00 for the computation
    check = 98 - int(bban + '131400') % 97
    return f'DE{check:02d}{bban}'


def is_debit_payer(number):
    "Every second tenant (odd number) pays by direct debit"
    return number % 2 == 1


# ---------------------------------------------------------------------------
# Verbindung und Ausgabe
# ---------------------------------------------------------------------------

def connect(database, cfg_file):
    if cfg_file:
        return config.set_trytond(database=database, config_file=cfg_file)
    return config.set_trytond(database=database)


class Report:
    """Collects the result of every record."""

    def __init__(self):
        self.counts = {'angelegt': 0, 'gesetzt': 0, 'vorhanden': 0,
            'Hinweis': 0}

    def __call__(self, status, text):
        self.counts[status] += 1
        print(f'  {status:<10} {text}', flush=True)


report = Report()


def fail(message):
    print(f'ERROR: {message}', file=sys.stderr)
    sys.exit(1)


def xml_record(model, xml_id):
    ModelData = Model.get('ir.model.data')
    try:
        db_id = ModelData.get_id(xml_id, config.get_config().context)
    except Exception:
        fail(f'Datensatz {xml_id} ({model}) nicht gefunden - Modul '
            'aktuell? (trytond-admin -u real_estate)')
    return Model.get(model)(db_id)


# ---------------------------------------------------------------------------
# B1 - B3
# ---------------------------------------------------------------------------

def setup_banks():
    print('B1 Banken')
    Bank = Model.get('bank')
    Party = Model.get('party.party')
    Address = Model.get('party.address')
    Country = Model.get('country.country')
    Lang = Model.get('ir.lang')
    RoleNumber = Model.get('real_estate.party.role_number')
    role = xml_record('real_estate.party.role_number', BANK_ROLE)
    country, = Country.find([('code', '=', COUNTRY)])
    lang, = Lang.find([('code', '=', LANG)])
    banks = {}
    for code, bic, name in BANKS:
        found = Bank.find([('bic', '=', bic)])
        if found:
            banks[code] = found[0]
            report('vorhanden', f'Bank {found[0].party.rec_name} ({bic})')
            continue
        parties = Party.find([('name', '=', name)])
        if parties:
            party = parties[0]
        else:
            party = Party(name=name)
            party.lang = lang
            party.role_number = RoleNumber(role.id)
            party.save()
            if party.addresses:
                address = Address(party.addresses[0].id)
                address.country = country
            else:
                address = Address(party=Party(party.id), country=country)
            address.save()
        bank = Bank(party=Party(party.id), bic=bic)
        bank.save()
        banks[code] = Bank(bank.id)
        report('angelegt', f'Bank {name} (BIC {bic}, BLZ {code})')
    return banks


def ensure_bank_account(party, iban, bank, currency):
    """IBAN number of the party: the existing account with this IBAN, else
    an existing IBAN of the party (hint), else a new account."""
    BankAccount = Model.get('bank.account')
    Number = Model.get('bank.account.number')
    Party = Model.get('party.party')
    found = Number.find([
            ('type', '=', 'iban'),
            ('number_compact', '=', iban),
            ])
    if found:
        number = found[0]
        if party.id not in [o.id for o in number.account.owners]:
            report('Hinweis', f'{party.rec_name}: IBAN {iban} gehört '
                'einer anderen Partei (unverändert)')
        else:
            report('vorhanden', f'{party.rec_name}: Bankkonto {iban}')
        return number
    own = Number.find([
            ('type', '=', 'iban'),
            ('account.owners', '=', party.id),
            ])
    if own:
        report('Hinweis', f'{party.rec_name}: vorhandenes Bankkonto '
            f'{own[0].number} (Vorgabe {iban}, unverändert)')
        return own[0]
    account = BankAccount()
    account.bank = Model.get('bank')(bank.id)
    account.currency = currency
    account.owners.append(Party(party.id))
    account.save()
    number = Number(account=BankAccount(account.id), type='iban',
        number=iban, sequence=10)
    number.save()
    report('angelegt', f'{party.rec_name}: Bankkonto {iban} '
        f'({bank.party.rec_name})')
    return Number(number.id)


def setup_creditors(banks, currency):
    print('B2 Kreditoren')
    Party = Model.get('party.party')
    role = xml_record('real_estate.party.role_number', SUPPLIER_ROLE)
    creditors = Party.find([('role_number', '=', role.id)],
        order=[('name', 'ASC'), ('id', 'ASC')])
    if not creditors:
        report('Hinweis', 'keine Kreditoren mit der Partei-Rolle '
            '"Suppliers" (demo_kreditor.py)')
    for index, party in enumerate(creditors, 1):
        code, _, _ = BANKS[(index - 1) % len(BANKS)]
        iban = german_iban(code, CREDITOR_BASE + index)
        ensure_bank_account(party, iban, banks[code], currency)


def setup_debit_payers(company, banks, currency):
    print('B3 Lastschriftzahler (jeder zweite Mieter) und Mandate')
    Party = Model.get('party.party')
    Contract = Model.get('real_estate.contract')
    Mandate = Model.get('account.payment.sepa.mandate')
    Company = Model.get('company.company')
    Address = Model.get('party.address')
    Number = Model.get('bank.account.number')
    tenants = []
    for party in Party.find([('name', 'ilike', '%mieter %')]):
        match = TENANT_NAME.match(party.name)
        if match:
            tenants.append((match.group(1), int(match.group(2)), party))
    if not tenants:
        report('Hinweis', 'keine Mieter "Mieter N" / "Gewerbemieter N" '
            '(demo_contracts.py)')
    payers = transferers = 0
    for kind, number, party in sorted(tenants, key=lambda t: t[:2]):
        if not is_debit_payer(number):
            transferers += 1
            continue
        payers += 1
        code, _, _ = BANKS[(number - 1) % len(BANKS)]
        iban = german_iban(code, TENANT_BASES[kind] + number)
        account_number = ensure_bank_account(
            party, iban, banks[code], currency)
        if not party.addresses:
            report('Hinweis', f'{party.rec_name}: ohne Adresse, kein '
                'Mandat')
            continue
        contracts = Contract.find([
                ('company', '=', company.id),
                ('contractual_partner', '=', party.id),
                ('state', 'not in', ['draft', 'cancelled']),
                ], order=[('start_date', 'ASC'), ('id', 'ASC')])
        for contract in contracts:
            identification = contract.contract_number
            mandates = Mandate.find([
                    ('company', '=', company.id),
                    ('identification', '=', identification),
                    ])
            if mandates:
                if not mandates[0].sequence_type_rcur:
                    mandate = mandates[0]
                    mandate.sequence_type_rcur = True
                    mandate.save()
                    report('gesetzt', f'{party.rec_name}: Mandat '
                        f'{identification} immer RCUR')
                else:
                    report('vorhanden', f'{party.rec_name}: Mandat '
                        f'{identification}')
                continue
            mandate = Mandate()
            mandate.company = Company(company.id)
            mandate.party = Party(party.id)
            mandate.address = Address(party.addresses[0].id)
            mandate.account_number = Number(account_number.id)
            mandate.identification = identification
            mandate.type = MANDATE_TYPE
            mandate.scheme = MANDATE_SCHEME
            mandate.signature_date = contract.start_date
            # always RCUR: one payment block per direct debit run
            mandate.sequence_type_rcur = True
            mandate.save()
            mandate.click('request')
            mandate.click('validate_mandate')
            report('angelegt', f'{party.rec_name}: Mandat {identification} '
                f'({contract.start_date:%d.%m.%Y}, {account_number.number})')
    print(f'  {"":<10} {payers} Lastschriftzahler, {transferers} '
        'Überweiser (ohne Bankverbindung)')


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--database', required=True,
        help='Tryton-Datenbankname')
    parser.add_argument('--config', default=None,
        help='Pfad zur trytond.conf')
    args = parser.parse_args()

    print(f'Datenbank:  {args.database}')
    cfg = connect(args.database, args.config)
    Company = Model.get('company.company')
    companies = Company.find([])
    if not companies:
        fail('Keine Company in der Datenbank gefunden.')
    company = companies[0]
    cfg._context['company'] = company.id
    print()

    try:
        Currency = Model.get('currency.currency')
        currency, = Currency.find([('code', '=', CURRENCY)])
        banks = setup_banks()
        setup_creditors(banks, currency)
        setup_debit_payers(company, banks, currency)
    except SystemExit:
        raise
    except Exception as exc:
        print(f'ERROR: {exc.__class__.__name__}: {exc}', file=sys.stderr)
        sys.exit(1)

    counts = report.counts
    print('\nErgebnis: ' + ', '.join(f'{v} {k}' for k, v in counts.items()))
    if not counts['angelegt'] and not counts['gesetzt']:
        print('Alles vorhanden, nichts angelegt '
            f'(Exit-Code {EXIT_EXISTS}).')
        sys.exit(EXIT_EXISTS)
    print('Fertig.')


if __name__ == '__main__':
    main()
