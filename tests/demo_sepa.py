# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"""
SEPA-Zahlläufe eines Monats für die Demodaten (Block Q10 S4).

Zweck:
    Überweisungslauf (pain.001) für die offenen Verbindlichkeiten der
    Kreditoren bzw. Lastschriftlauf (pain.008) für die Mietforderungen der
    Verträge mit SEPA-Mandat, so wie ein Benutzer im Client: Zahlungen
    anlegen, bestätigen (und genehmigen), mit dem Assistenten
    "Zahlungen verarbeiten" zur Zahlungsgruppe verarbeiten; die
    SEPA-Nachricht der Gruppe wird als Datei geschrieben
    (specs/spezifikation-zahlungsverkehr.md Kap. 6).

Voraussetzungen:
    demo_setup.py (E8 Zahlungsjournale), demo_bank.py (Bankverbindungen,
    Mandate); für payable gebuchte Eingangsrechnungen (demo_invoices.py),
    für receivable gebuchte Mietrechnungen (demo_contract_moves.py).

Ablauf:
    --kind payable     offene Verbindlichkeiten (Konto Verbindlichkeiten,
                       Haben) aus Buchungen bis Monatsende, auch noch nicht
                       fällige, noch nicht in Zahlung → Journal
                       "SEPA-Überweisung Berliner
                       Sparkasse", Bankkonto des Kreditors; Zahlungen
                       bestätigen und genehmigen.
    --kind receivable  offene Forderungen (Soll) der gebuchten
                       Ausgangsrechnungen der Verträge mit gültigem Mandat
                       (Kennung = Vertragsnummer) mit Fälligkeit bis
                       Monatsende, noch nicht in Zahlung → Journal
                       "SEPA-Lastschrift Berliner Sparkasse" mit dem Mandat
                       des Vertrags; Zahlungen bestätigen.
    Alle Zahlungen eines Laufs erhalten dasselbe Datum (Überweisungen:
    Monatsende; Lastschriften: späteste Fälligkeit der Posten), damit die
    Gruppe genau einen Zahlungsblock (PmtInf) und die Bank eine
    Sammelbuchung bildet (Mandate immer RCUR, demo_bank.py). Danach verarbeitet der Assistent
    die Zahlungen zur Zahlungsgruppe; deren SEPA-Nachricht wird nach
    <out>/<Datenbank>/<JJJJ-MM>/pain.001_<Gruppe>.xml bzw.
    pain.008_<Gruppe>.xml geschrieben (Vorgabe für <out>: tests/sepa).
    Dateien früherer Fassungen direkt unter <out>/<JJJJ-MM>/ bleiben
    liegen, demo_camt.py liest sie nicht mehr.

    Wiederholbar: nur Posten mit offenem Zahlbetrag (payment_amount > 0);
    ohne solche Posten keine Gruppe und keine Datei. Posten ohne
    Bankverbindung bzw. Mandat werden übersprungen (Hinweis).

Verwendung:
    python tests/demo_sepa.py --database <Datenbankname> [--config <trytond.conf>] --kind payable|receivable --month <1-12> [--year <Jahr>] [--out <Ordner>]

Exit-Codes:
    0 = ausgeführt (auch ohne Zahlungen), 1 = Fehler, 2 = falscher Aufruf.
"""

import argparse
import calendar
import datetime
import os
import sys
from decimal import Decimal

# shared with the simulated bank: folder of the files (demo_camt.py lies in
# the same folder, which is the first entry of sys.path when the script is
# started)
from demo_camt import DEFAULT_OUT, month_folder
from proteus import Model, Wizard, config

# payment journals of demo_setup.py E8
JOURNALS = {
    'payable': 'SEPA-Überweisung Berliner Sparkasse',
    'receivable': 'SEPA-Lastschrift Berliner Sparkasse',
    }
FLAVORS = {'payable': 'pain.001', 'receivable': 'pain.008'}


def connect(database, cfg_file):
    if cfg_file:
        return config.set_trytond(database=database, config_file=cfg_file)
    return config.set_trytond(database=database)


def fail(message):
    print(f'ERROR: {message}', file=sys.stderr)
    sys.exit(1)


def hint(text):
    print(f'  Hinweis    {text}', flush=True)


def run_date(kind, lines, until):
    """Date of all payments of a run: the transfers at the end of the
    month, the direct debits at the latest maturity of the lines."""
    if kind == 'payable':
        return until
    return max(line.maturity_date for line in lines)


def open_lines(company, kind, until):
    """Open posted lines with an amount still to pay: payable (credit)
    lines of moves dated until the end of the month - also not yet due -,
    receivable (debit) lines due until the end of the month."""
    MoveLine = Model.get('account.move.line')
    domain = [
        ('move.company', '=', company.id),
        ('move_state', '=', 'posted'),
        ('reconciliation', '=', None),
        ('maturity_date', '!=', None),
        ('party', '!=', None),
        ]
    if kind == 'payable':
        domain += [('account.type.payable', '=', True), ('credit', '>', 0),
            ('move.date', '<=', until)]
    else:
        domain += [('account.type.receivable', '=', True), ('debit', '>', 0),
            ('maturity_date', '<=', until)]
    lines = MoveLine.find(domain, order=[('maturity_date', 'ASC'),
            ('id', 'ASC')])
    return [l for l in lines if l.payment_amount and l.payment_amount > 0]


def new_payment(company, journal, kind, line, **values):
    """Payment of the line in the order of the client: on_change_party of
    account_payment_clearing sets the account of the party (direct debit)
    and clears the line, but with a line the account must stay empty."""
    Payment = Model.get('account.payment')
    payment = Payment()
    payment.company = company
    payment.journal = journal
    payment.kind = kind
    payment.party = line.party
    payment.account = None
    payment.line = line
    payment.amount = line.payment_amount
    for field, value in values.items():
        setattr(payment, field, value)
    return payment


def payable_payments(company, journal, lines):
    "Payments of the creditors with an IBAN; the others only a hint"
    payments = []
    for line in lines:
        party = line.party
        numbers = [n for a in party.bank_accounts_used for n in a.numbers
            if n.type == 'iban']
        if not numbers:
            hint(f'{party.rec_name}: ohne IBAN, {line.payment_amount} '
                'nicht überwiesen')
            continue
        payments.append((line, new_payment(company, journal, 'payable', line)))
    return payments


def receivable_payments(company, journal, lines):
    """Payments of the lines of invoices whose contract has a valid mandate
    (identification = contract number); the mandate of the contract is set
    on the payment (a tenant may have several contracts)."""
    Mandate = Model.get('account.payment.sepa.mandate')
    Invoice = Model.get('account.invoice')
    mandates = {m.identification: m for m in Mandate.find([
                ('company', '=', company.id),
                ('state', '=', 'validated'),
                ])}
    payments = []
    for line in lines:
        origin = line.move.origin
        if not isinstance(origin, Invoice) or not origin.contract:
            continue
        mandate = mandates.get(origin.contract.contract_number)
        if not mandate:
            continue
        if mandate.party.id != line.party.id:
            hint(f'{origin.contract.contract_number}: Mandat von '
                f'{mandate.party.rec_name}, Posten von {line.party.rec_name} '
                '- übersprungen')
            continue
        payments.append((line, new_payment(company, journal, 'receivable',
                    line, sepa_mandate=mandate)))
    return payments


def run(company, kind, year, month, out, database):
    PaymentJournal = Model.get('account.payment.journal')
    Payment = Model.get('account.payment')
    until = datetime.date(year, month, calendar.monthrange(year, month)[1])
    journals = PaymentJournal.find([
            ('company', '=', company.id),
            ('name', '=', JOURNALS[kind]),
            ])
    if not journals:
        fail(f'Zahlungsjournal "{JOURNALS[kind]}" fehlt (demo_setup.py E8).')
    journal = journals[0]

    lines = open_lines(company, kind, until)
    if kind == 'payable':
        pairs = payable_payments(company, journal, lines)
    else:
        pairs = receivable_payments(company, journal, lines)
    if not pairs:
        print(f'  keine offenen Posten bis {until:%d.%m.%Y} - kein Lauf')
        return None
    date = run_date(kind, [line for line, _ in pairs], until)
    payments = []
    for _, payment in pairs:
        payment.date = date
        payment.save()
        payments.append(payment)
    Payment.click(payments, 'submit')
    if kind == 'payable':
        Payment.click(payments, 'approve')
    Wizard('account.payment.process', payments)

    payments = [Payment(p.id) for p in payments]
    groups = {p.group.id: p.group for p in payments if p.group}
    total = sum((p.amount for p in payments), Decimal(0))
    print(f'  {len(payments)} Zahlungen, Summe {total:.2f} EUR, Datum '
        f'{date:%d.%m.%Y}')
    folder = month_folder(out, database, year, month)
    os.makedirs(folder, exist_ok=True)
    files = []
    for group in groups.values():
        for message in group.sepa_messages:
            name = f'{FLAVORS[kind]}_{group.number}.xml'
            path = os.path.join(folder, name)
            with open(path, 'wb') as file:
                file.write(message.message)
            files.append(path)
        print(f'  Zahlungsgruppe {group.number} (SEPA-ID {group.sepa_id}): '
            f'{len(group.payments)} Zahlungen')
    for path in files:
        print(f'  Datei      {path}')
    return files


def main():
    default_year = datetime.date.today().year - 1
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--database', required=True,
        help='Tryton-Datenbankname')
    parser.add_argument('--config', default=None,
        help='Pfad zur trytond.conf')
    parser.add_argument('--kind', required=True,
        choices=['payable', 'receivable'],
        help='payable = Überweisungen (pain.001), receivable = '
        'Lastschriften (pain.008)')
    parser.add_argument('--year', type=int, default=default_year,
        help=f'Jahr (Default: {default_year})')
    parser.add_argument('--month', type=int, required=True,
        choices=range(1, 13), metavar='1-12', help='Monat')
    parser.add_argument('--out', default=DEFAULT_OUT,
        help=f'Ausgabeordner (Default: {DEFAULT_OUT}); darunter je '
        'Datenbank und Monat ein Ordner <Datenbank>/<JJJJ-MM>')
    args = parser.parse_args()

    title = ('Überweisungslauf (pain.001)' if args.kind == 'payable'
        else 'Lastschriftlauf (pain.008)')
    print(f'Datenbank:  {args.database}')
    print(f'Lauf:       {title}, {args.month:02d}/{args.year}')
    cfg = connect(args.database, args.config)
    Company = Model.get('company.company')
    companies = Company.find([])
    if not companies:
        fail('Keine Company in der Datenbank gefunden.')
    company = companies[0]
    cfg._context['company'] = company.id
    print()
    try:
        run(company, args.kind, args.year, args.month, args.out,
            args.database)
    except SystemExit:
        raise
    except Exception as exc:
        print(f'ERROR: {exc.__class__.__name__}: {exc}', file=sys.stderr)
        sys.exit(1)
    print('Fertig.')


if __name__ == '__main__':
    main()
