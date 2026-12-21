# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"""
Simulierte Bank: Kontoauszug camt.053 eines Monats für das Girokonto
schreiben und einspielen (Block Q10 S5); mit --exchange simulierte
Banking-Software für account_banking_folder (Block Q14 S3).

Zweck:
    Die Bank liest die pain-Dateien des Monats (tests/demo_sepa.py) wie
    eine echte Bank und bucht sie auf dem Girokonto; dazu kommen die
    Mietüberweisungen der Mieter ohne Mandat. Daraus entsteht ein camt.053,
    der wie im Client eingespielt wird: Import-Assistent, Regeln anwenden,
    prüfen, buchen (specs/spezifikation-zahlungsverkehr.md Kap. 7).

Voraussetzungen:
    demo_setup.py (E7/E8), demo_bank.py, demo_sepa.py für den Monat;
    für --kind in die gebuchten Mietrechnungen (demo_contract_moves.py).
    Mit --exchange zusätzlich: Modul account_banking_folder aktiviert,
    Austauschverzeichnis "Demo Banking-Software" (demo_setup.py E9), in der
    trytond.conf roots und exchange gesetzt, die pain-Dateien des Monats
    mit account_banking_folder exportiert (Zahlungsdateien (OUT) im
    Zustand "Exportiert").

Ablauf:
    --kind in   Auszug der Eingänge <JJJJ>-<MM>-E:
                - je pain.008-Zahlungsblock eine Gutschrift (Sammelbuchung,
                  MsgId und PmtInfId, Summe, Buchungsdatum = Einzugsdatum);
                - je offene Mietforderung (Fälligkeit bis Monatsende) einer
                  Ausgangsrechnung, deren Vertrag kein gültiges Mandat hat,
                  eine Gutschrift über den offenen Betrag: Name des Mieters,
                  fiktive IBAN (nicht in Tryton), Verwendungszweck
                  "Miete <MM/JJJJ> <Vertragsnummer>", Buchungsdatum =
                  Fälligkeit.
    --kind out  Auszug der Ausgänge <JJJJ>-<MM>-A: je pain.001-Zahlungsblock
                eine Belastung (Sammelbuchung, MsgId und PmtInfId, Summe,
                Buchungsdatum = Ausführungsdatum).
    Auswahl der pain-Dateien (Block Q14, F9): nur die Dateien der
    Zahlungsgruppen des Monats, deren Zahlungen noch in Bearbeitung sind
    (Datum der Zahlung im Monat, Richtung wie --kind); erkannt über die
    MsgId = SEPA-ID der Zahlungsgruppe. Andere Dateien im Ordner, z. B.
    aus einem früheren Lauf, werden übergangen und als Hinweis ausgegeben.
    Die pain-Dateien werden in beiden Generationen gelesen (pain.001.001.03
    / .09, pain.008.001.02 / .08): Datum direkt in ReqdExctnDt /
    ReqdColltnDt oder im Unterelement Dt bzw. DtTm; fehlt es, Abbruch mit
    Datei und PmtInfId.
    Anfangssaldo = Endsaldo des letzten Auszugs des Journals (sonst 0),
    Endsaldo = Anfangssaldo + Summe der Buchungen. Merkmale des Auszugs
    für die Duplikatprüfung von account_banking_folder (F11): Auszugs-ID
    und Name <JJJJ>-<MM>-E/A, elektronische Auszugsnummer ElctrncSeqNb je
    Jahr fortlaufend (E = 2 x Monat - 1, A = 2 x Monat), Zeitraum FrToDt
    vom Monatsanfang 00:00:00 bis zum Monatsende 23:59:59. Datei:
    <out>/<Datenbank>/<JJJJ-MM>/camt.053_<JJJJ-MM>_<in|out>.xml, im selben
    Ordner wie die pain-Dateien (demo_sepa.py; Vorgabe für <out>:
    tests/sepa). Fehlt dort die Datei einer Zahlungsgruppe des Monats,
    Hinweis; der Auszug entsteht ohne sie. Dateien früherer Fassungen direkt
    unter <out>/<JJJJ-MM>/ bleiben liegen und werden nicht mehr gelesen.

    Einspielen (Vorgabe, abschaltbar mit --no-import): Assistent
    "Kontoauszüge importieren" (camt_053_001), "Regeln anwenden",
    "Prüfen" und "Buchen"; danach die Verrechnungsbuchungen der Zahlungen
    buchen (wie der Cron von account_payment_clearing nach der
    Buchungsverzögerung 0). Bleibt eine Herkunft ohne Zeile, bleibt der
    Auszug im Entwurf (Hinweis, Zuordnung von Hand im Client).

    Wiederholbar: Gibt es den Auszug mit dieser Nummer im Journal schon,
    wird nichts geschrieben und nichts eingespielt (Exit-Code 3).

    --exchange (Modus folder von demo_run.py): Die Bank arbeitet mit den
    Ordnern des Austauschverzeichnisses "Demo Banking-Software" der
    Gesellschaft unter der Wurzel aus der trytond.conf (ausgegeben wird nur
    die Wurzel); fehlt eines davon, Fehler (Exit-Code 1).
    - Auswahl: die Einträge der Zahlungsdateien (banking.payment.file) des
      Verzeichnisses im Zustand "Exportiert", deren Zahlungsgruppe wie oben
      zum Monat gehört; gelesen wird deren Datei in OUT_PAIN. Andere
      Einträge und Dateien bleiben liegen (Hinweis).
    - Abholung: die gelesenen Dateien werden nach demo/<Datenbank>/BANK
      verschoben ("Abholung prüfen" erkennt daran die Abholung). Liegt
      die Datei eines ausgewählten Eintrags schon in BANK (abgebrochener
      Lauf), wird sie von dort gelesen.
    - Der camt.053 wird in IN_CAMT zuerst als .<Name>.tmp geschrieben
      ("Auszugsdateien abrufen (IN)" übergeht Namen mit Punkt am Anfang) und
      dann umbenannt; Name camt.053_<JJJJ-MM>_<in|out>.xml.
    - Kein Einspielen: "Auszugsdateien abrufen (IN)", "Importieren" und das
      Buchen übernimmt Tryton (demo_banking.py --step fetch). --exchange
      schließt den Import aus; --no-import ist damit ohne Wirkung, --out ist
      mit --exchange nicht zulässig (Exit-Code 2).
    - Wiederholbar: Auszug mit dieser Nummer im Journal, Datei mit diesem
      Namen in IN_CAMT oder IN_ARCHIVE oder ein nicht verworfener Eintrag
      (banking.statement.file) mit diesem Namen: nichts geschrieben und
      nichts verschoben (Exit-Code 3).
    - Liegen in IN_CAMT noch andere, nicht abgerufene Auszüge, Hinweis:
      der Anfangssaldo stammt vom letzten Auszug im Journal.

Verwendung:
    python tests/demo_camt.py --database <Datenbankname> [--config <trytond.conf>] --kind in|out --month <1-12> [--year <Jahr>] [--no-import] [--out <Ordner>]
    python tests/demo_camt.py --database <Datenbankname> [--config <trytond.conf>] --kind in|out --month <1-12> [--year <Jahr>] --exchange

Exit-Codes:
    0 = ausgeführt (auch ohne Buchungen), 1 = Fehler, 2 = falscher Aufruf,
    3 = Auszug vorhanden, nichts geschrieben (EXIT_EXISTS).
"""

import argparse
import calendar
import datetime
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
from decimal import Decimal

from proteus import Model, Wizard, config

# Exit code "statement exists, nothing written" (demo_run.py shows the step
# as skipped); 0 = done, 1 = error, 2 = wrong call (argparse)
EXIT_EXISTS = 3

STATEMENT_JOURNAL = 'Berliner Sparkasse – Girokonto'
BANK_BIC = 'BELADEBEXXX'
CAMT_NS = 'urn:iso:std:iso:20022:tech:xsd:camt.053.001.02'
DEFAULT_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sepa')
PAIN = {'in': 'pain.008', 'out': 'pain.001'}
SUFFIX = {'in': 'E', 'out': 'A'}
# kind of the payments and payment groups of the statement
PAYMENT_KIND = {'in': 'receivable', 'out': 'payable'}

# --exchange (block Q14): exchange folder of demo_setup.py E9, prefix of the
# file names written by account_banking_folder, folder of the simulated
# banking software below the root
EXCHANGE_NAME = 'Demo Banking-Software'
EXCHANGE_PREFIX = {'in': 'CDD_', 'out': 'CCT_'}
EXCHANGE_BANK_FOLDER = 'demo/{database}/BANK'

# fictitious account numbers of the tenants paying by transfer (not stored
# in Tryton); the bank code of the payer
TRANSFER_BANK_CODE = '10050000'
TRANSFER_BASES = {'Mieter': 9100100000, 'Gewerbemieter': 9100200000}
TENANT_NAME = re.compile(r'^(Mieter|Gewerbemieter) (\d+)$')


def german_iban(bank_code, account_number):
    "IBAN with the check digits of ISO 7064 Mod 97-10 (as demo_bank.py)"
    bban = f'{bank_code:0>8}{account_number:0>10}'
    check = 98 - int(bban + '131400') % 97
    return f'DE{check:02d}{bban}'


# ---------------------------------------------------------------------------
# pure functions: read pain, write camt
# ---------------------------------------------------------------------------

def _local(tag):
    return tag.rsplit('}', 1)[-1]


def _find(element, path):
    "Find by local names (the namespace of the pain flavor is ignored)"
    for name in path.split('/'):
        if element is None:
            return None
        element = next(
            (c for c in element if _local(c.tag) == name), None)
    return element


def _findall(element, name):
    return [c for c in element if _local(c.tag) == name]


def _text(element, path):
    found = _find(element, path)
    return found.text.strip() if found is not None and found.text else None


def _requested_date(info, source):
    """Execution / collection date of a payment block: the date is the text
    of ReqdColltnDt / ReqdExctnDt, since pain.001.001.08 ReqdExctnDt holds
    a choice of Dt or DtTm (the date part is used)."""
    for tag in ['ReqdColltnDt', 'ReqdExctnDt']:
        value = (_text(info, tag) or _text(info, f'{tag}/Dt')
            or _text(info, f'{tag}/DtTm'))
        if value:
            return datetime.date.fromisoformat(value[:10])
    raise ValueError(f'{source}: Zahlungsblock (PmtInfId) '
        f'{_text(info, "PmtInfId")} ohne Ausführungs- bzw. Einzugsdatum '
        '(ReqdExctnDt / ReqdColltnDt)')


def parse_pain(data, source='pain'):
    """Payment blocks of a pain.001 / pain.008 message of any version: list
    of dicts with msg_id, pmt_inf_id, date, amount (sum of the
    transactions), count. source: file name for the error message."""
    root = ET.fromstring(data)
    message = root[0]
    msg_id = _text(message, 'GrpHdr/MsgId')
    blocks = []
    for info in _findall(message, 'PmtInf'):
        transactions = (_findall(info, 'CdtTrfTxInf')
            + _findall(info, 'DrctDbtTxInf'))
        amount = Decimal(0)
        for transaction in transactions:
            value = (_text(transaction, 'Amt/InstdAmt')
                or _text(transaction, 'InstdAmt'))
            amount += Decimal(value)
        blocks.append({
                'msg_id': msg_id,
                'pmt_inf_id': _text(info, 'PmtInfId'),
                'date': _requested_date(info, source),
                'amount': amount,
                'count': len(transactions),
                })
    return blocks


def pain_message_id(data):
    "MsgId of the group header of a pain message"
    return _text(ET.fromstring(data)[0], 'GrpHdr/MsgId')


def select_pain_files(files, message_ids):
    """Split files [(name, data)] into those whose MsgId is one of
    message_ids and the others. Returns (selected, skipped); skipped is a
    list of (name, MsgId)."""
    selected, skipped = [], []
    for name, data in files:
        message_id = pain_message_id(data)
        if message_id in message_ids:
            selected.append((name, data))
        else:
            skipped.append((name, message_id))
    return selected, skipped


def statement_sequence(kind, month):
    """Electronic sequence number of the statement, per year: incoming
    statement 2 x month - 1, outgoing 2 x month (F11)"""
    return 2 * month - (1 if kind == 'in' else 0)


def statement_period(year, month):
    "From and to date time of the statement: the whole month"
    last = calendar.monthrange(year, month)[1]
    return (datetime.datetime(year, month, 1, 0, 0, 0),
        datetime.datetime(year, month, last, 23, 59, 59))


def _sub(parent, tag, text=None, **attrib):
    element = ET.SubElement(parent, tag, attrib)
    if text is not None:
        element.text = str(text)
    return element


def _amount(parent, tag, value, currency):
    _sub(parent, tag, f'{abs(value):.2f}', Ccy=currency)
    _sub(parent, 'CdtDbtInd', 'CRDT' if value >= 0 else 'DBIT')


def _balance(statement, code, value, date, currency):
    balance = _sub(statement, 'Bal')
    _sub(_sub(_sub(balance, 'Tp'), 'CdOrPrtry'), 'Cd', code)
    _amount(balance, 'Amt', value, currency)
    _sub(_sub(balance, 'Dt'), 'Dt', date.isoformat())


def build_camt053(statement_id, created, iban, bic, currency, opening,
        entries, sequence=None, period=None):
    """camt.053.001.02 of one statement. entries: list of dicts with amount
    (positive = credit), date, reference and optional msg_id, pmt_inf_id,
    count (batch), name, iban (counterpart), remittance. sequence: the
    electronic sequence number (ElctrncSeqNb), period: (from, to) date
    times (FrToDt). Returns bytes."""
    ET.register_namespace('', CAMT_NS)
    document = ET.Element('Document', xmlns=CAMT_NS)
    message = _sub(document, 'BkToCstmrStmt')
    header = _sub(message, 'GrpHdr')
    _sub(header, 'MsgId', f'CAMT-{statement_id}')
    _sub(header, 'CreDtTm', created.isoformat(timespec='seconds'))
    statement = _sub(message, 'Stmt')
    _sub(statement, 'Id', statement_id)
    if sequence is not None:
        _sub(statement, 'ElctrncSeqNb', sequence)
    _sub(statement, 'CreDtTm', created.isoformat(timespec='seconds'))
    if period is not None:
        dates = _sub(statement, 'FrToDt')
        _sub(dates, 'FrDtTm', period[0].isoformat(timespec='seconds'))
        _sub(dates, 'ToDtTm', period[1].isoformat(timespec='seconds'))
    account = _sub(statement, 'Acct')
    _sub(_sub(account, 'Id'), 'IBAN', iban)
    _sub(account, 'Ccy', currency)
    _sub(_sub(_sub(account, 'Svcr'), 'FinInstnId'), 'BIC', bic)
    total = sum((e['amount'] for e in entries), Decimal(0))
    first = min((e['date'] for e in entries), default=created.date())
    last = max((e['date'] for e in entries), default=created.date())
    _balance(statement, 'PRCD', opening, first, currency)
    _balance(statement, 'CLBD', opening + total, last, currency)
    summary = _sub(_sub(statement, 'TxsSummry'), 'TtlNtries')
    _sub(summary, 'NbOfNtries', len(entries))
    net = _sub(summary, 'TtlNetNtry')
    _sub(net, 'Amt', f'{abs(total):.2f}')
    _sub(net, 'CdtDbtInd', 'CRDT' if total >= 0 else 'DBIT')
    for entry in entries:
        credit = entry['amount'] >= 0
        node = _sub(statement, 'Ntry')
        _sub(node, 'NtryRef', entry['reference'])
        _amount(node, 'Amt', entry['amount'], currency)
        _sub(node, 'Sts', 'BOOK')
        _sub(_sub(node, 'BookgDt'), 'Dt', entry['date'].isoformat())
        _sub(_sub(node, 'ValDt'), 'Dt', entry['date'].isoformat())
        _sub(node, 'AcctSvcrRef', entry['reference'])
        details = _sub(node, 'NtryDtls')
        if entry.get('count'):
            _sub(_sub(details, 'Btch'), 'NbOfTxs', entry['count'])
        transaction = _sub(details, 'TxDtls')
        refs = _sub(transaction, 'Refs')
        if entry.get('msg_id'):
            _sub(refs, 'MsgId', entry['msg_id'])
        if entry.get('pmt_inf_id'):
            _sub(refs, 'PmtInfId', entry['pmt_inf_id'])
        _sub(refs, 'EndToEndId', 'NOTPROVIDED')
        if entry.get('iban'):
            parties = _sub(transaction, 'RltdPties')
            role = 'Dbtr' if credit else 'Cdtr'
            _sub(_sub(parties, role), 'Nm', entry.get('name') or '')
            _sub(_sub(_sub(parties, role + 'Acct'), 'Id'), 'IBAN',
                entry['iban'])
        if entry.get('remittance'):
            _sub(_sub(transaction, 'RmtInf'), 'Ustrd', entry['remittance'])
        _sub(node, 'AddtlNtryInf', entry.get('info') or (
                'SEPA-Sammelbuchung' if entry.get('count')
                else 'SEPA-Gutschrift' if credit else 'SEPA-Belastung'))
    return ET.tostring(document, encoding='utf-8', xml_declaration=True)


def month_folder(out, database, year, month):
    "Folder of the pain and camt files of a month, per database"
    return os.path.join(out, database, f'{year}-{month:02d}')


# ---------------------------------------------------------------------------
# entries of the month
# ---------------------------------------------------------------------------

def month_groups(company, kind, year, month, processing=True):
    """Payment groups of the month whose payments are still processing
    (date of the payment in the month): {SEPA id (MsgId): group}. With
    processing=False the groups of the month in any state (demo_banking.py,
    after the statement the payments have succeeded)."""
    Payment = Model.get('account.payment')
    first = datetime.date(year, month, 1)
    until = datetime.date(year, month, calendar.monthrange(year, month)[1])
    domain = [
        ('company', '=', company.id),
        ('kind', '=', PAYMENT_KIND[kind]),
        ('date', '>=', first),
        ('date', '<=', until),
        ('group', '!=', None),
        ]
    if processing:
        domain.append(('state', '=', 'processing'))
    payments = Payment.find(domain)
    return {p.group.sepa_id: p.group for p in payments if p.group.sepa_id}


def folder_pain_files(folder, kind, groups):
    """pain files [(name, data)] of the month folder (mode sepa) that
    belong to the payment groups of the month; the others are reported"""
    files = []
    for path in sorted(glob.glob(os.path.join(folder, f'{PAIN[kind]}_*.xml'))):
        with open(path, 'rb') as file:
            files.append((os.path.basename(path), file.read()))
    selected, skipped = select_pain_files(files, set(groups))
    for name, message_id in skipped:
        print(f'  Hinweis    {name} übergangen: MsgId {message_id} gehört zu '
            'keiner Zahlungsgruppe des Monats mit Zahlungen in Bearbeitung')
    found = {pain_message_id(data) for _, data in selected}
    for message_id, group in groups.items():
        if message_id not in found:
            print(f'  Hinweis    Zahlungsgruppe {group.rec_name}: keine '
                f'pain-Datei in {folder}, nicht im Auszug')
    return selected


def pain_entries(files, kind):
    "Batch entries of the pain files [(name, data)]"
    entries = []
    sign = 1 if kind == 'in' else -1
    for name, data in files:
        for block in parse_pain(data, name):
            entries.append({
                    'amount': sign * block['amount'],
                    'date': block['date'],
                    'msg_id': block['msg_id'],
                    'pmt_inf_id': block['pmt_inf_id'],
                    'count': block['count'],
                    'info': ('SEPA-Lastschrift Sammelbuchung'
                        if kind == 'in'
                        else 'SEPA-Überweisung Sammelbuchung'),
                    })
            print(f'  {name}: {block["count"]} '
                f'Zahlungen, {block["amount"]:.2f} EUR, '
                f'{block["date"]:%d.%m.%Y}')
    return entries


def payer_iban(party):
    match = TENANT_NAME.match(party.name or '')
    if match:
        number = TRANSFER_BASES[match.group(1)] + int(match.group(2))
    else:
        number = 9109000000 + party.id
    return german_iban(TRANSFER_BANK_CODE, number)


def transfer_entries(company, year, month, until):
    """Credits of the tenants paying by transfer: open receivable lines of
    customer invoices with a contract without a valid mandate."""
    MoveLine = Model.get('account.move.line')
    Mandate = Model.get('account.payment.sepa.mandate')
    Invoice = Model.get('account.invoice')
    mandated = {m.identification for m in Mandate.find([
                ('company', '=', company.id),
                ('state', '=', 'validated'),
                ])}
    lines = MoveLine.find([
            ('move.company', '=', company.id),
            ('move_state', '=', 'posted'),
            ('reconciliation', '=', None),
            ('account.type.receivable', '=', True),
            ('debit', '>', 0),
            ('maturity_date', '!=', None),
            ('maturity_date', '<=', until),
            ('party', '!=', None),
            ], order=[('maturity_date', 'ASC'), ('id', 'ASC')])
    entries = []
    for line in lines:
        origin = line.move.origin
        if not isinstance(origin, Invoice) or not origin.contract:
            continue
        number = origin.contract.contract_number
        if number in mandated:
            continue
        amount = line.payment_amount
        if not amount or amount <= 0:
            continue
        entries.append({
                'amount': amount,
                'date': line.maturity_date,
                'name': line.party.name,
                'iban': payer_iban(line.party),
                'remittance': f'Miete {month:02d}/{year} {number}',
                })
    total = sum((e['amount'] for e in entries), Decimal(0))
    print(f'  Mietüberweisungen: {len(entries)} Buchungen, {total:.2f} EUR')
    return entries


def last_balance(journal):
    Statement = Model.get('account.statement')
    statements = Statement.find([
            ('journal', '=', journal.id),
            ('state', '!=', 'cancelled'),
            ], order=[('date', 'DESC'), ('id', 'DESC')], limit=1)
    return statements[0].end_balance if statements else Decimal(0)


# ---------------------------------------------------------------------------
# import
# ---------------------------------------------------------------------------

def import_statement(company, data, statement_id):
    Statement = Model.get('account.statement')
    wizard = Wizard('account.statement.import')
    wizard.form.company = company
    wizard.form.file_format = 'camt_053_001'
    wizard.form.file_ = data
    wizard.execute('import_')
    statement, = Statement.find([('name', '=', statement_id)],
        order=[('id', 'DESC')], limit=1)
    print(f'  eingespielt Auszug {statement.name}: '
        f'{len(statement.origins)} Herkünfte')
    statement.click('apply_rules')
    post_statement(Statement(statement.id))
    return Statement(statement.id)


def post_statement(statement):
    """Validate and post a draft statement whose rules are applied, then
    post the clearing moves of its payments; also used by demo_banking.py.
    Returns False when an origin has no line (the statement stays draft,
    hint), otherwise True."""
    Statement = Model.get('account.statement')
    open_origins = [o for o in statement.origins if not o.lines]
    if open_origins:
        for origin in open_origins:
            print(f'  Hinweis    ohne Zeile: {origin.date:%d.%m.%Y} '
                f'{origin.amount:.2f} {origin.description or ""}')
        print('  Hinweis    Auszug bleibt im Entwurf - Zuordnung von Hand '
            'im Client')
        return False
    statement.click('validate_statement')
    statement.click('post')
    statement = Statement(statement.id)
    print(f'  gebucht    Auszug {statement.name}: {len(statement.lines)} '
        f'Zeilen, Endsaldo {statement.end_balance:.2f} EUR')
    post_clearing_moves(statement)
    return True


def post_clearing_moves(statement):
    """Post the draft clearing moves of the payments of the statement, as
    the cron cron_post_clearing_moves of account_payment_clearing does
    after the posting delay (0 in demo_setup.py E8) - the demo has no
    running cron."""
    Move = Model.get('account.move')
    PaymentGroup = Model.get('account.payment.group')
    Payment = Model.get('account.payment')
    moves = []
    for line in statement.lines:
        related = line.related_to
        if isinstance(related, PaymentGroup):
            payments = related.payments
        elif isinstance(related, Payment):
            payments = [related]
        else:
            continue
        moves += [p.clearing_move for p in payments
            if p.clearing_move and p.clearing_move.state == 'draft']
    if moves:
        Move.click(moves, 'post')
        print(f'  gebucht    {len(moves)} Verrechnungsbuchungen der '
            'Zahlungen')


def fail(message):
    print(f'ERROR: {message}', file=sys.stderr)
    sys.exit(1)


def exists(statement_id):
    print(f'  Auszug {statement_id} ist vorhanden - nichts geschrieben '
        f'(Exit-Code {EXIT_EXISTS}).')
    sys.exit(EXIT_EXISTS)


# ---------------------------------------------------------------------------
# --exchange: simulated banking software (block Q14)
# ---------------------------------------------------------------------------

def client_label(record, field, value):
    """German label of a selection value as shown by the client (English
    without the translations of the language de)"""
    Record = type(record)
    context = dict(Record._config.context, language='de')
    definition = Record._proxy.fields_get([field], context)[field]
    return dict(definition['selection']).get(value, value)


def exchange_folders(company, database):
    """Exchange folder "Demo Banking-Software" of the company and its
    folders as absolute paths; error when something is missing (F12, F13).
    Of the server configuration only the root is shown. Also used by
    demo_banking.py."""
    try:
        Directory = Model.get('banking.folder')
    except KeyError:
        fail('Modul account_banking_folder nicht aktiviert.')
    from trytond.exceptions import UserError
    from trytond.modules.account_banking_folder.core import \
        config as server_config
    from trytond.modules.account_banking_folder.core import paths

    try:
        root = server_config.check_access()
    except UserError:
        fail('trytond.conf [account_banking_folder]: roots oder exchange '
            'nicht gesetzt oder ungültig (demo_setup.py E9).')
    directories = Directory.find([
            ('name', '=', EXCHANGE_NAME),
            ('companies', '=', company.id),
            ])
    if not directories:
        fail(f'Austauschverzeichnis "{EXCHANGE_NAME}" der Gesellschaft fehlt '
            'oder ist archiviert (demo_setup.py E9).')
    directory = directories[0]
    folders = {'directory': directory, 'root': root}
    for key, path in [
            ('pain', directory.pain_path),
            ('camt', directory.camt_path),
            ('archive', directory.camt_archive_path),
            ('bank', EXCHANGE_BANK_FOLDER.format(database=database)),
            ]:
        target = paths.resolve(root, path) if path else None
        if not target or not os.path.isdir(target):
            fail(f'Ordner {path or "-"} des Austauschverzeichnisses '
                f'"{EXCHANGE_NAME}" fehlt unter der Wurzel {root} '
                '(demo_setup.py E9).')
        folders[key] = target
    print(f'  Austauschverzeichnis {EXCHANGE_NAME}, Wurzel {root}')
    return folders


def exchange_exists(folders, name):
    "The statement file was written already (IN_CAMT, IN_ARCHIVE, entries)"
    StatementFile = Model.get('banking.statement.file')
    for key in ['camt', 'archive']:
        if os.path.exists(os.path.join(folders[key], name)):
            print(f'  Datei {name} liegt schon in '
                f'{os.path.basename(folders[key])}')
            return True
    entries = StatementFile.find([
            ('directory', '=', folders['directory'].id),
            ('filename', '=', name),
            ('state', '!=', 'discarded'),
            ])
    if entries:
        state = client_label(entries[0], 'state', entries[0].state)
        print(f'  Auszugsdatei {name} schon abgerufen (Zustand "{state}")')
        return True
    return False


def exchange_pain_files(folders, kind, groups):
    """pain files [(name, data, path)] of the exported entries of the
    payment groups of the month; other entries and files are reported"""
    PainFile = Model.get('banking.payment.file')
    entries = PainFile.find([
            ('directory', '=', folders['directory'].id),
            ('state', '=', 'submitted'),
            ])
    files = []
    # file names of the selected and of the reported entries
    known = set()
    for entry in entries:
        group = entry.group
        if group is None or group.kind != PAYMENT_KIND[kind]:
            continue
        known.add(entry.filename)
        if group.sepa_id not in groups:
            print(f'  Hinweis    Zahlungsdatei {entry.filename} bleibt '
                f'liegen: Zahlungsgruppe {group.rec_name} gehört nicht zum '
                'Monat')
            continue
        path = os.path.join(folders['pain'], entry.filename)
        if not os.path.exists(path):
            path = os.path.join(folders['bank'], entry.filename)
            if not os.path.exists(path):
                fail(f'Zahlungsdatei {entry.filename} weder in OUT_PAIN noch '
                    'in BANK.')
            print(f'  Hinweis    {entry.filename} liegt schon in BANK '
                '(abgebrochener Lauf), von dort gelesen')
        with open(path, 'rb') as file:
            files.append((entry.filename, file.read(), path))
    for name in sorted(os.listdir(folders['pain'])):
        if name.startswith(EXCHANGE_PREFIX[kind]) and name not in known:
            print(f'  Hinweis    {name} in OUT_PAIN bleibt liegen: kein '
                'exportierter Eintrag einer Zahlungsgruppe des Monats')
    return files


def exchange_pickup(folders, files):
    "The banking software picks the files up: OUT_PAIN -> BANK"
    for name, _, path in files:
        target = os.path.join(folders['bank'], name)
        if path != target:
            os.replace(path, target)
            print(f'  abgeholt   {name} -> BANK')


def exchange_write(folders, name, data):
    """Write the statement into IN_CAMT under a hidden temporary name first,
    then rename it (the fetch of account_banking_folder skips hidden
    names)"""
    temp = os.path.join(folders['camt'], f'.{name}.tmp')
    target = os.path.join(folders['camt'], name)
    with open(temp, 'wb') as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temp, target)
    return target


# ---------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------

def run(company, kind, year, month, out, do_import, exchange=False,
        database=None):
    StatementJournal = Model.get('account.statement.journal')
    Statement = Model.get('account.statement')
    until = datetime.date(year, month, calendar.monthrange(year, month)[1])
    journals = StatementJournal.find([
            ('company', '=', company.id),
            ('name', '=', STATEMENT_JOURNAL),
            ])
    if not journals:
        fail(f'Kontoauszugsjournal "{STATEMENT_JOURNAL}" fehlt '
            '(demo_setup.py E8).')
    journal = journals[0]
    statement_id = f'{year}-{month:02d}-{SUFFIX[kind]}'
    name = f'camt.053_{year}-{month:02d}_{kind}.xml'
    if Statement.find([('journal', '=', journal.id),
                ('name', '=', statement_id)]):
        exists(statement_id)
    if exchange:
        folders = exchange_folders(company, database)
        if exchange_exists(folders, name):
            exists(statement_id)

    groups = month_groups(company, kind, year, month)
    if exchange:
        files = exchange_pain_files(folders, kind, groups)
    else:
        folder = month_folder(out, database, year, month)
        files = folder_pain_files(folder, kind, groups)
    entries = pain_entries([(n, d) for n, d, *_ in files], kind)
    if kind == 'in':
        entries += transfer_entries(company, year, month, until)
    if not entries:
        print('  keine Buchungen - kein Auszug')
        return None
    entries.sort(key=lambda e: (e['date'], -e['amount']))
    for number, entry in enumerate(entries, 1):
        entry['reference'] = f'{statement_id}-{number:04d}'
    opening = last_balance(journal)
    # 'iban' is a Python property of bank.account, not a field (proteus)
    iban, = [n.number_compact for n in journal.bank_account.numbers
        if n.type == 'iban'][:1]
    created = datetime.datetime.combine(
        max(e['date'] for e in entries), datetime.time(18, 0))
    sequence = statement_sequence(kind, month)
    data = build_camt053(statement_id, created, iban, BANK_BIC,
        journal.currency.code, opening, entries, sequence=sequence,
        period=statement_period(year, month))
    total = sum((e['amount'] for e in entries), Decimal(0))
    print(f'  Auszug {statement_id} (Auszugsnummer {sequence}): '
        f'{len(entries)} Buchungen, Saldo {opening:.2f} + {total:.2f} = '
        f'{opening + total:.2f} EUR')
    if exchange:
        others = [n for n in sorted(os.listdir(folders['camt']))
            if not n.startswith('.') and n != name]
        if others:
            print('  Hinweis    in IN_CAMT liegen noch nicht abgerufene '
                f'Dateien ({", ".join(others)}); der Anfangssaldo stammt vom '
                'letzten Auszug im Journal')
        exchange_pickup(folders, files)
        path = exchange_write(folders, name, data)
        print(f'  Datei      {path} (nicht eingespielt: '
            '"Auszugsdateien abrufen (IN)" und "Importieren" in Tryton)')
        return path
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path, 'wb') as file:
        file.write(data)
    print(f'  Datei      {path}')
    if do_import:
        import_statement(company, data, statement_id)
    return path


def main():
    default_year = datetime.date.today().year - 1
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--database', required=True,
        help='Tryton-Datenbankname')
    parser.add_argument('--config', default=None,
        help='Pfad zur trytond.conf')
    parser.add_argument('--kind', required=True, choices=['in', 'out'],
        help='in = Eingänge (Lastschriften, Mietüberweisungen), out = '
        'Ausgänge (Überweisungen)')
    parser.add_argument('--year', type=int, default=default_year,
        help=f'Jahr (Default: {default_year})')
    parser.add_argument('--month', type=int, required=True,
        choices=range(1, 13), metavar='1-12', help='Monat')
    parser.add_argument('--no-import', action='store_true',
        help='nur die Datei schreiben, nicht einspielen')
    parser.add_argument('--out', default=None,
        help=f'Ordner der pain- und camt-Dateien (Default: {DEFAULT_OUT}), '
        'darunter je Datenbank und Monat ein Ordner <Datenbank>/<JJJJ-MM>; '
        'nicht mit --exchange')
    parser.add_argument('--exchange', action='store_true',
        help='simulierte Banking-Software: pain-Dateien aus OUT_PAIN des '
        'Austauschverzeichnisses, Auszug nach IN_CAMT, ohne Import')
    args = parser.parse_args()
    if args.exchange and args.out is not None:
        parser.error('--out ist mit --exchange nicht zulässig (die Ordner '
            'kommen aus dem Austauschverzeichnis)')
    out = args.out or DEFAULT_OUT

    title = 'Eingänge' if args.kind == 'in' else 'Ausgänge'
    print(f'Datenbank:  {args.database}')
    print(f'Auszug:     camt.053 {title}, {args.month:02d}/{args.year}'
        + (' (Austauschverzeichnis, ohne Import)' if args.exchange
            else ' (ohne Import)' if args.no_import else ''))
    cfg = config.set_trytond(database=args.database,
        **({'config_file': args.config} if args.config else {}))
    Company = Model.get('company.company')
    companies = Company.find([])
    if not companies:
        print('ERROR: Keine Company in der Datenbank gefunden.',
            file=sys.stderr)
        sys.exit(1)
    company = companies[0]
    cfg._context['company'] = company.id
    print()
    try:
        run(company, args.kind, args.year, args.month, out,
            not args.no_import and not args.exchange,
            exchange=args.exchange, database=args.database)
    except SystemExit:
        raise
    except Exception as exc:
        print(f'ERROR: {exc.__class__.__name__}: {exc}', file=sys.stderr)
        sys.exit(1)
    print('Fertig.')


if __name__ == '__main__':
    main()
