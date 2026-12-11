# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"""
Offene Forderungen der Testmieter/Gewerbemieter als Zahlungseingang und offene
Verbindlichkeiten der Testkreditoren als Zahlungsausgang buchen und
ausgleichen.

Buchungssatz Forderungen (Zahlungseingang) je Vertragspartner:
    Soll 2740 Bank  an  Haben <Forderungskonto> + Partner

Buchungssatz Verbindlichkeiten (Zahlungsausgang) je Kreditor:
    Soll <Verbindlichkeitenkonto> + Partner  an  Haben 2740 Bank

Beide Konten werden automatisch aus den offenen Buchungszeilen ermittelt
(account.type.receivable bzw. account.type.payable = True). Nach dem Buchen
werden jeweils alle offenen Posten auf dem Partnerkonto ausgeglichen
(Standard-Assistent "Buchungszeilen abstimmen").

Das Skript ist idempotent: Parteien ohne offene Forderungs-/
Verbindlichkeitszeilen werden übersprungen.

Voraussetzung Forderungen: demo_contracts.py muss ausgeführt worden sein und
die Verträge müssen mit demo_contract_moves.py (Assistent "Buchungen
erzeugen", Rechnungsstatus gebucht) für die betreffenden Monate gebucht sein,
sodass gebuchte (posted) Ausgangsrechnungen für die Testpartner vorhanden
sind.

Voraussetzung Verbindlichkeiten: demo_kreditor.py und demo_invoices.py müssen
ausgeführt worden sein (demo_invoices.py bucht die Lieferantenrechnungen).

Mit --year <Jahr> [--month <1-12>] werden nur offene Posten mit Buchungsdatum
in diesem Jahr bzw. Monat bezahlt und ausgeglichen (Zahlungsdatum = spätestes
Datum dieser Posten) - für einen monatlichen Ablauf zusammen mit der
periodischen Buchung der Verträge (demo_contract_moves.py) und
demo_invoices.py --month. Ohne
Parameter alle offenen Posten.

Verwendung:
    python tests/demo_payment.py --database <Datenbankname> [--config <trytond.conf>] [--year <Jahr> [--month <Monat>]]
"""

import argparse
import calendar
import datetime
import sys
from decimal import Decimal

from proteus import Model, Wizard, config


# ---------------------------------------------------------------------------
# Verbindung
# ---------------------------------------------------------------------------

def connect(database: str, cfg_file: str | None):
    if cfg_file:
        return config.set_trytond(database=database, config_file=cfg_file)
    else:
        return config.set_trytond(database=database)


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def get_company():
    Company = Model.get('company.company')
    companies = Company.find([])
    if not companies:
        print('ERROR: Keine Company in der Datenbank gefunden.', file=sys.stderr)
        sys.exit(1)
    if len(companies) > 1:
        print(f'Mehrere Companies gefunden, verwende: {companies[0].rec_name}')
    return companies[0]


def get_account(code: str):
    Account = Model.get('account.account')
    results = Account.find([('code', '=', code)])
    if not results:
        print(f'ERROR: Konto mit Code "{code}" nicht gefunden.', file=sys.stderr)
        sys.exit(1)
    return results[0]


def get_journal():
    Journal = Model.get('account.journal')
    for jtype in ('cash', 'statement', 'general'):
        results = Journal.find([('type', '=', jtype)])
        if results:
            return results[0]
    print('ERROR: Kein verwendbares Journal gefunden (cash/statement/general).',
          file=sys.stderr)
    sys.exit(1)


def get_period(date, company):
    Period = Model.get('account.period')
    periods = Period.find([
        ('start_date', '<=', date),
        ('end_date', '>=', date),
        ('fiscalyear.company', '=', company.id),
        ('type', '=', 'standard'),
    ])
    if not periods:
        print(f'ERROR: Keine Buchungsperiode für {date} gefunden.', file=sys.stderr)
        sys.exit(1)
    return periods[0]


def get_test_parties():
    Party = Model.get('party.party')
    parties = Party.find(
        ['OR',
            [('name', 'ilike', 'Mieter %')],
            [('name', 'ilike', 'Gewerbemieter %')],
        ],
        order=[('name', 'ASC')])
    if not parties:
        print('ERROR: Keine Testpartner ("Mieter N" / "Gewerbemieter N") gefunden. '
              'Bitte zuerst demo_contracts.py ausführen.', file=sys.stderr)
        sys.exit(1)
    return parties


def date_range(year, month):
    """(first day, last day) of the month resp. year, (None, None) without
    year - all dates"""
    if not year:
        return None, None
    if not month:
        return datetime.date(year, 1, 1), datetime.date(year, 12, 31)
    last = calendar.monthrange(year, month)[1]
    return datetime.date(year, month, 1), datetime.date(year, month, last)


def date_domain(period):
    """Domain on the move line date for the (from, to) period"""
    from_date, to_date = period
    if not from_date:
        return []
    return [('date', '>=', from_date), ('date', '<=', to_date)]


def get_open_receivable_lines(party, period=(None, None)):
    """Find all unreconciled posted receivable lines for a party (dated in
    the period, if given)."""
    MoveLine = Model.get('account.move.line')
    return MoveLine.find([
        ('party', '=', party.id),
        ('account.type.receivable', '=', True),
        ('reconciliation', '=', None),
        ('move.state', '=', 'posted'),
    ] + date_domain(period))


def get_open_payable_lines(party, period=(None, None)):
    """Find all unreconciled posted payable lines for a party (dated in the
    period, if given)."""
    MoveLine = Model.get('account.move.line')
    return MoveLine.find([
        ('party', '=', party.id),
        ('account.type.payable', '=', True),
        ('reconciliation', '=', None),
        ('move.state', '=', 'posted'),
    ] + date_domain(period))


def get_creditor_parties(period=(None, None)):
    """All parties that currently have at least one open (unreconciled,
    posted) payable move line (dated in the period, if given)."""
    MoveLine = Model.get('account.move.line')
    Party = Model.get('party.party')
    lines = MoveLine.find([
        ('account.type.payable', '=', True),
        ('reconciliation', '=', None),
        ('move.state', '=', 'posted'),
        ('party', '!=', None),
    ] + date_domain(period))
    party_ids = sorted({line.party.id for line in lines})
    if not party_ids:
        return []
    return Party.find([('id', 'in', party_ids)], order=[('name', 'ASC')])


# ---------------------------------------------------------------------------
# Buchung und Ausgleich
# ---------------------------------------------------------------------------

def book_payment(company, party, open_lines, acc_bank, journal):
    """
    Erstellt einen Buchungssatz Bank an Forderungen für den Mieter.
    Das Forderungskonto wird aus den offenen Zeilen ermittelt.
    Gibt die Haben-Zeile auf dem Forderungskonto zurück (für den Ausgleich).
    """
    Move = Model.get('account.move')
    MoveLine = Model.get('account.move.line')

    total = sum((line.debit - line.credit) for line in open_lines)
    if total <= Decimal('0'):
        print(f'  {party.name}: Saldo nicht positiv ({total:.2f}) — übersprungen.')
        return None, None

    # Receivable account from the open lines (all lines should share the same account)
    recv_account = open_lines[0].account

    payment_date = max(line.date for line in open_lines)
    period = get_period(payment_date, company)
    description = f'Zahlungseingang {party.name}'

    move = Move()
    move.company = company
    move.journal = journal
    move.date = payment_date
    move.period = period
    move.description = description
    move.save()

    bank_line = MoveLine()
    bank_line.move = move
    bank_line.account = acc_bank
    bank_line.debit = total
    bank_line.credit = Decimal('0')
    bank_line.description = description
    bank_line.save()

    recv_line = MoveLine()
    recv_line.move = move
    recv_line.account = recv_account
    recv_line.party = party
    recv_line.debit = Decimal('0')
    recv_line.credit = total
    recv_line.description = description
    recv_line.save()

    Move(move.id).click('post')

    posted_recv_lines = MoveLine.find([
        ('move', '=', move.id),
        ('account', '=', recv_account.id),
    ])
    if not posted_recv_lines:
        print(f'  ERROR: Haben-Zeile auf {recv_account.code} nach Buchung nicht gefunden '
              f'(Move id={move.id}).', file=sys.stderr)
        return None, None

    print(f'  Konto: {recv_account.code} {recv_account.name}')
    print(f'  Gebucht: {total:.2f} EUR am {payment_date} '
          f'(Move id={move.id}, Journal: {journal.name})')
    return posted_recv_lines[0], payment_date


def book_payable_payment(company, party, open_lines, acc_bank, journal):
    """
    Erstellt einen Buchungssatz Verbindlichkeiten an Bank für den Kreditor.
    Das Verbindlichkeitenkonto wird aus den offenen Zeilen ermittelt.
    Gibt die Soll-Zeile auf dem Verbindlichkeitenkonto zurück (für den
    Ausgleich).
    """
    Move = Model.get('account.move')
    MoveLine = Model.get('account.move.line')

    # A liability is a credit balance, opposite sign of a receivable.
    total = sum((line.credit - line.debit) for line in open_lines)
    if total <= Decimal('0'):
        print(f'  {party.name}: Saldo nicht positiv ({total:.2f}) — übersprungen.')
        return None, None

    # Payable account from the open lines (all lines should share the same account)
    payable_account = open_lines[0].account

    payment_date = max(line.date for line in open_lines)
    period = get_period(payment_date, company)
    description = f'Zahlungsausgang {party.name}'

    move = Move()
    move.company = company
    move.journal = journal
    move.date = payment_date
    move.period = period
    move.description = description
    move.save()

    payable_line = MoveLine()
    payable_line.move = move
    payable_line.account = payable_account
    payable_line.party = party
    payable_line.debit = total
    payable_line.credit = Decimal('0')
    payable_line.description = description
    payable_line.save()

    bank_line = MoveLine()
    bank_line.move = move
    bank_line.account = acc_bank
    bank_line.debit = Decimal('0')
    bank_line.credit = total
    bank_line.description = description
    bank_line.save()

    Move(move.id).click('post')

    posted_payable_lines = MoveLine.find([
        ('move', '=', move.id),
        ('account', '=', payable_account.id),
    ])
    if not posted_payable_lines:
        print(f'  ERROR: Soll-Zeile auf {payable_account.code} nach Buchung nicht gefunden '
              f'(Move id={move.id}).', file=sys.stderr)
        return None, None

    print(f'  Konto: {payable_account.code} {payable_account.name}')
    print(f'  Gebucht: {total:.2f} EUR am {payment_date} '
          f'(Move id={move.id}, Journal: {journal.name})')
    return posted_payable_lines[0], payment_date


def reconcile(open_lines, payment_line):
    """Reconcile the lines like a user in the client, with the standard wizard
    "Reconcile Lines": account.move.line.reconciliation is read-only, the
    lines cannot be written via the reconciliation. The payment equals the
    balance of the open lines, so the wizard asks for no write-off. The
    date of the reconciliation is the latest date of the lines."""
    MoveLine = Model.get('account.move.line')
    all_lines = [MoveLine(l.id) for l in open_lines] + [MoveLine(payment_line.id)]
    Wizard('account.move.reconcile_lines', all_lines)
    if not all(MoveLine(l.id).reconciliation for l in all_lines):
        raise RuntimeError(
            f'Posten nicht ausgeglichen: {payment_line.rec_name}')


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, help='Tryton-Datenbankname')
    parser.add_argument('--config', default=None, help='Pfad zur trytond.conf')
    parser.add_argument('--year', type=int, default=None,
        help='nur offene Posten dieses Jahres (Default: alle)')
    parser.add_argument('--month', type=int, default=None,
        choices=range(1, 13), metavar='1-12',
        help='nur offene Posten dieses Monats (setzt --year voraus)')
    args = parser.parse_args()
    if args.month and not args.year:
        parser.error('--month setzt --year voraus')
    period = date_range(args.year, args.month)

    cfg = connect(args.database, args.config)

    company = get_company()
    cfg._context['company'] = company.id

    acc_bank = get_account('2740')
    journal = get_journal()

    tenants = get_test_parties()
    print(f'{len(tenants)} Testpartner gefunden (Mieter + Gewerbemieter). '
          f'Journal: {journal.name} ({journal.type})')
    if period[0]:
        print(f'Zeitraum: {period[0]} bis {period[1]}')
    print()

    booked = 0
    skipped = 0

    for party in tenants:
        open_lines = get_open_receivable_lines(party, period)
        if not open_lines:
            print(f'  {party.name}: keine offenen Forderungen — übersprungen.')
            skipped += 1
            continue

        total = sum((line.debit - line.credit) for line in open_lines)
        print(f'{party.name}: {len(open_lines)} offene Posten, Summe {total:.2f} EUR')

        payment_line, payment_date = book_payment(
            company, party, open_lines, acc_bank, journal,
        )
        if payment_line:
            reconcile(open_lines, payment_line)
            print(f'  → Offene Posten ausgeglichen.')
            booked += 1
        else:
            skipped += 1

    print(f'\nForderungen fertig. Gebucht: {booked}, übersprungen: {skipped}.\n')

    creditors = get_creditor_parties(period)
    print(f'{len(creditors)} Kreditoren mit offenen Verbindlichkeiten gefunden.\n')

    booked_payable = 0
    skipped_payable = 0

    for party in creditors:
        open_lines = get_open_payable_lines(party, period)
        if not open_lines:
            print(f'  {party.name}: keine offenen Verbindlichkeiten — übersprungen.')
            skipped_payable += 1
            continue

        total = sum((line.credit - line.debit) for line in open_lines)
        print(f'{party.name}: {len(open_lines)} offene Posten, Summe {total:.2f} EUR')

        payment_line, payment_date = book_payable_payment(
            company, party, open_lines, acc_bank, journal,
        )
        if payment_line:
            reconcile(open_lines, payment_line)
            print(f'  → Offene Posten ausgeglichen.')
            booked_payable += 1
        else:
            skipped_payable += 1

    print(f'\nVerbindlichkeiten fertig. Gebucht: {booked_payable}, '
          f'übersprungen: {skipped_payable}.')


if __name__ == '__main__':
    main()
