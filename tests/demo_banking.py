# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"""
Zahlungsverkehr eines Monats über account_banking_folder, Tryton-Seite
(Block Q14 S4).

Zweck:
    Im Modus folder von demo_run.py arbeitet Tryton wie mit einer echten
    Banking-Software über das Austauschverzeichnis "Demo Banking-Software":
    die Zahlungsdateien exportieren (--step export), die Auszüge abrufen,
    importieren, buchen, die Abholung prüfen und archivieren (--step fetch).
    Die Banking-Software mit Bank spielt demo_camt.py --exchange. Benutzt
    werden die Assistenten und Knöpfe des Clients, nicht "Banking-Austausch
    ausführen" (wirkt auf alle Austauschverzeichnisse, F13). Namen in
    Anführungszeichen wie im deutschen Client; Zustände in der Ausgabe
    ebenso, sofern die deutschen Übersetzungen geladen sind.

Voraussetzungen:
    Modul account_banking_folder aktiviert, Austauschverzeichnis "Demo
    Banking-Software" mit Ordnern (demo_setup.py E9), in der trytond.conf
    roots und exchange gesetzt; für export der Zahllauf des Monats
    (demo_sepa.py), für fetch der Auszug in IN_CAMT (demo_camt.py
    --exchange). Fehlt Modul, Einstellung oder Verzeichnis: Exit-Code 1.

Ablauf:
    --step export (Kap. 4.4, 2a und 2b)
        "Zahlungsdateien bereitstellen (OUT)" für das Verzeichnis; danach
        werden nur die Einträge der Zahlungsgruppen des Monats exportiert,
        deren Zahlungen noch in Bearbeitung sind (Datum im Monat, --kind in
        = Lastschriften pain.008, out = Überweisungen pain.001; F9). Andere
        Einträge im Zustand "Bereit zum Export" (z. B. Gruppen aus Monaten
        im Modus sepa) bleiben liegen (Hinweis). Export mit "Exportieren";
        weicht die Datei vom XSD-Schema ab (xsd_dir gesetzt), mit
        "Exportieren trotz XSD-Abweichung" und Hinweis (F10).
    --step fetch (Kap. 4.4, 4a bis 6b)
        "Auszugsdateien abrufen (IN)" (nur wenn der Eintrag des Auszugs
        <JJJJ>-<MM>-E bzw. -A noch fehlt), "Importieren" des Eintrags der
        Datei camt.053_<JJJJ-MM>_<in|out>.xml (die Auszugsregeln wendet der
        Import an), Prüfen und Buchen des Auszugs und Buchen der
        Verrechnungsbuchungen (wie demo_camt.py), "Abholung prüfen" der
        exportierten Einträge der Zahlungsgruppen des Monats, zum Schluss
        "Archivieren" des Auszugseintrags und dieser Zahlungseinträge.

    Fehler (F8): Nach jedem Schritt werden der Zustand des Eintrags und die
    neuen Läufe (Banking-Läufe: Zustand, Ergebnis) geprüft; weicht etwas ab,
    Meldung des Eintrags und Ergebnis des Laufs, Exit-Code 1. Es wird nichts
    verworfen oder neu verarbeitet; ein erneuter Aufruf setzt beim
    vorhandenen Zustand fort. Bleibt eine Herkunft des Auszugs ohne Zeile,
    bleibt er im Entwurf (Exit-Code 1, Zuordnung von Hand im Client).

Verwendung:
    python tests/demo_banking.py --database <Datenbankname> [--config <trytond.conf>] --step export|fetch|check --kind in|out --month <1-12> [--year <Jahr>]

    --step check prüft nur die Voraussetzungen (Modul, Einstellung,
    Verzeichnis, Ordner) ohne Lauf; demo_run.py ruft ihn vor dem ersten Monat
    im Modus folder auf (--kind und --month sind dann nicht nötig).

Exit-Codes:
    0 = ausgeführt (auch ohne Zahlungsgruppe im Monat), 1 = Fehler oder
    nicht der erwartete Zustand, 2 = falscher Aufruf, 3 = alles schon
    erledigt (EXIT_EXISTS).
"""

import argparse
import datetime
import sys

# shared with the simulated bank: exchange folder, payment groups of the
# month, posting of the statement (demo_camt.py lies in the same folder,
# which is the first entry of sys.path when the script is started)
import demo_camt
from demo_camt import EXIT_EXISTS, PAYMENT_KIND, SUFFIX, fail
from proteus import Model, Wizard, config

# states of the entries after the export (banking.payment.file)
PAIN_DONE = ['submitted', 'collected', 'archived']
# expected state of the new runs (banking.run)
RUN_DONE = 'done'


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def wizard_action(name):
    "Menu action of a wizard of the list (ir.action.wizard without model)"
    Action = Model.get('ir.action.wizard')
    actions = Action.find([('wiz_name', '=', name), ('model', '=', None)])
    if not actions:
        fail(f'Aktion des Assistenten {name} fehlt.')
    return {'id': actions[0].id}


def last_run_id():
    Run = Model.get('banking.run')
    runs = Run.find([], order=[('id', 'DESC')], limit=1)
    return runs[0].id if runs else 0


def check_runs(directory, since, text):
    """The runs of the directory created after the run id since must be
    done (F8); otherwise their result and exit code 1"""
    Run = Model.get('banking.run')
    runs = Run.find([
            ('id', '>', since),
            ('directory', '=', directory.id),
            ], order=[('id', 'ASC')])
    failed = [r for r in runs if r.state != RUN_DONE]
    for run in failed:
        print(f'  Banking-Lauf {run.id} '
            f'"{demo_camt.client_label(run, "function", run.function)}": '
            f'{demo_camt.client_label(run, "state", run.state)} - '
            f'{run.summary or ""}', file=sys.stderr)
    if failed:
        fail(f'{text}: Lauf nicht "Erledigt" (Banking-Läufe im Client).')
    return runs


def expect(entry, states, text, message_field):
    "The entry must be in one of the states (F8)"
    entry.reload()
    if entry.state not in states:
        message = getattr(entry, message_field, None) or ''
        state, *expected = [demo_camt.client_label(entry, 'state', s)
            for s in [entry.state, *states]]
        fail(f'{text}: {entry.filename or entry.rec_name} im Zustand '
            f'"{state}", erwartet "{"/".join(expected)}". '
            f'{message}'.strip())


def click(entry, button, text, message_field, states, directory):
    "Button of an entry, then check the entry and the new runs"
    since = last_run_id()
    entry.click(button)
    check_runs(directory, since, text)
    expect(entry, states, text, message_field)


def entry_of_group(entries, group):
    "Latest entry of the payment group that is not discarded"
    found = [e for e in entries
        if e.group and e.group.id == group.id and e.state != 'discarded']
    found.sort(key=lambda e: e.id, reverse=True)
    return found[0] if found else None


# ---------------------------------------------------------------------------
# --step export
# ---------------------------------------------------------------------------

def export(company, kind, year, month, database):
    PainFile = Model.get('banking.payment.file')
    folders = demo_camt.exchange_folders(company, database)
    directory = folders['directory']
    groups = demo_camt.month_groups(company, kind, year, month)
    if not groups:
        if demo_camt.month_groups(company, kind, year, month,
                processing=False):
            print('  keine Zahlungsgruppe des Monats mehr in Bearbeitung - '
                f'nichts zu exportieren (Exit-Code {EXIT_EXISTS}).')
            sys.exit(EXIT_EXISTS)
        print('  keine Zahlungsgruppe des Monats - nichts zu exportieren')
        return

    def entries():
        return PainFile.find([('directory', '=', directory.id)])

    todo = [g for g in groups.values()
        if (entry_of_group(entries(), g) is None
            or entry_of_group(entries(), g).state not in PAIN_DONE)]
    if not todo:
        for group in groups.values():
            entry = entry_of_group(entries(), group)
            state = demo_camt.client_label(entry, 'state', entry.state)
            print(f'  vorhanden  Zahlungsgruppe {group.rec_name}: '
                f'{entry.filename} ({state})')
        print(f'  alles exportiert (Exit-Code {EXIT_EXISTS}).')
        sys.exit(EXIT_EXISTS)

    # 2a: prepare and check (all waiting messages of the directory)
    since = last_run_id()
    wizard = Wizard('banking.payment.file.collect',
        action=wizard_action('banking.payment.file.collect'))
    wizard.form.directory = directory
    wizard.execute('collect')
    check_runs(directory, since, 'Zahlungsdateien bereitstellen (OUT)')

    all_entries = entries()
    group_ids = {g.id for g in groups.values()}
    for entry in all_entries:
        if (entry.state == 'ready' and entry.group
                and entry.group.kind == PAYMENT_KIND[kind]
                and entry.group.id not in group_ids):
            print(f'  Hinweis    Zahlungsgruppe {entry.group.rec_name} '
                '(nicht dieser Monat oder schon gebucht) bleibt "Bereit '
                'zum Export", nicht exportiert')
    for group in todo:
        entry = entry_of_group(all_entries, group)
        if entry is None:
            fail(f'Zahlungsgruppe {group.rec_name}: kein Eintrag nach '
                '"Zahlungsdateien bereitstellen (OUT)" (SEPA-Nachricht '
                'nicht wartend oder vor "Export ab" des '
                'Austauschverzeichnisses erstellt).')
        if entry.state in PAIN_DONE:
            continue
        expect(entry, ['ready'], f'Zahlungsgruppe {group.rec_name}',
            'message_text')
        # 2b: export; a deviation from the XSD schema only with confirmation
        if entry.xsd_state == 'deviation':
            print(f'  Hinweis    Zahlungsgruppe {group.rec_name}: Abweichung '
                'vom XSD-Schema, exportiert mit "Exportieren trotz '
                'XSD-Abweichung"')
            button = 'submit_xsd'
        else:
            button = 'submit'
        click(entry, button, f'Exportieren {group.rec_name}', 'message_text',
            ['submitted'], directory)
        print(f'  exportiert Zahlungsgruppe {group.rec_name}: '
            f'{entry.payment_count} Zahlungen, {entry.total_amount:.2f} EUR, '
            f'Datei {entry.filename}')


# ---------------------------------------------------------------------------
# --step fetch
# ---------------------------------------------------------------------------

def fetch(company, kind, year, month, database):
    CamtFile = Model.get('banking.statement.file')
    PainFile = Model.get('banking.payment.file')
    Statement = Model.get('account.statement')
    folders = demo_camt.exchange_folders(company, database)
    directory = folders['directory']
    statement_id = f'{year}-{month:02d}-{SUFFIX[kind]}'
    name = f'camt.053_{year}-{month:02d}_{kind}.xml'
    groups = demo_camt.month_groups(company, kind, year, month,
        processing=False)
    changed = False

    def camt_entry():
        found = CamtFile.find([
                ('directory', '=', directory.id),
                ('filename', '=', name),
                ('state', '!=', 'discarded'),
                ], order=[('id', 'DESC')], limit=1)
        return found[0] if found else None

    # 4a: fetch, check and assign
    entry = camt_entry()
    if entry is None:
        since = last_run_id()
        wizard = Wizard('banking.statement.file.collect',
            action=wizard_action('banking.statement.file.collect'))
        wizard.form.directory = directory
        wizard.execute('collect')
        check_runs(directory, since, 'Auszugsdateien abrufen (IN)')
        entry = camt_entry()
        if entry is None:
            if groups:
                fail(f'Auszug {name} fehlt in IN_CAMT (demo_camt.py '
                    '--exchange gelaufen?).')
            print(f'  kein Auszug {statement_id} und keine Zahlungsgruppe '
                'des Monats - nichts abzurufen')
            return
        changed = True
        print(f'  abgerufen  {name}: '
            f'{demo_camt.client_label(entry, "state", entry.state)}')
    # 4b: import (the statement rules are applied by the import)
    if entry.state not in ('imported', 'archived'):
        expect(entry, ['ready'], f'Auszugsdatei {name}', 'message')
        click(entry, 'import_', f'Importieren {name}', 'message',
            ['imported'], directory)
        changed = True
        print(f'  importiert {name}')
    # 5: validate and post, post the clearing moves
    statements = [Statement(s.id) for s in entry.statements]
    if not statements:
        fail(f'Auszugsdatei {name}: kein Auszug zum Eintrag.')
    for statement in statements:
        if statement.state == 'draft':
            if not demo_camt.post_statement(statement):
                fail(f'Auszug {statement.name} bleibt im Entwurf.')
            changed = True
        elif statement.state != 'posted':
            fail(f'Auszug {statement.name} im Zustand {statement.state}.')
        else:
            print(f'  vorhanden  Auszug {statement.name} gebucht')
    # 6a: pickup of the exported files of the month
    pain_entries = PainFile.find([('directory', '=', directory.id)])
    own = [e for g in groups.values()
        for e in [entry_of_group(pain_entries, g)] if e is not None]
    for pain in own:
        if pain.state == 'submitted':
            click(pain, 'check_pickup', f'Abholung prüfen {pain.filename}',
                'message_text', ['collected'], directory)
            changed = True
            print(f'  abgeholt   {pain.filename}')
    # 6b: archive the own entries
    for record, field, text in [(entry, 'message', 'Auszugsdatei')] + [
            (p, 'message_text', 'Zahlungsdatei') for p in own]:
        if record.state == 'archived':
            continue
        click(record, 'archive', f'Archivieren {record.filename}', field,
            ['archived'], directory)
        changed = True
        print(f'  archiviert {text} {record.filename}')
    if not changed:
        print(f'  Auszug {statement_id} abgerufen, gebucht und archiviert - '
            f'nichts zu tun (Exit-Code {EXIT_EXISTS}).')
        sys.exit(EXIT_EXISTS)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    default_year = datetime.date.today().year - 1
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--database', required=True,
        help='Tryton-Datenbankname')
    parser.add_argument('--config', default=None,
        help='Pfad zur trytond.conf')
    parser.add_argument('--step', required=True,
        choices=['export', 'fetch', 'check'],
        help='export = Zahlungsdateien exportieren, fetch = Auszug abrufen, '
        'importieren, buchen, archivieren, check = nur Voraussetzungen')
    parser.add_argument('--kind', choices=['in', 'out'],
        help='in = Lastschriften / Auszug der Eingänge, out = Überweisungen '
        '/ Auszug der Ausgänge')
    parser.add_argument('--year', type=int, default=default_year,
        help=f'Jahr (Default: {default_year})')
    parser.add_argument('--month', type=int, choices=range(1, 13),
        metavar='1-12', help='Monat')
    args = parser.parse_args()
    if args.step != 'check' and (args.kind is None or args.month is None):
        parser.error(f'--step {args.step} braucht --kind und --month')

    print(f'Datenbank:  {args.database}')
    if args.step == 'check':
        print('Schritt:    Voraussetzungen account_banking_folder')
    else:
        title = {'export': 'Zahlungsdateien exportieren',
            'fetch': 'Auszug abrufen, importieren, buchen, archivieren'}
        print(f'Schritt:    {title[args.step]} ({args.kind}), '
            f'{args.month:02d}/{args.year}')
    cfg = config.set_trytond(database=args.database,
        **({'config_file': args.config} if args.config else {}))
    Company = Model.get('company.company')
    companies = Company.find([])
    if not companies:
        fail('Keine Company in der Datenbank gefunden.')
    company = companies[0]
    cfg._context['company'] = company.id
    print()
    try:
        if args.step == 'check':
            demo_camt.exchange_folders(company, args.database)
        elif args.step == 'export':
            export(company, args.kind, args.year, args.month, args.database)
        else:
            fetch(company, args.kind, args.year, args.month, args.database)
    except SystemExit:
        raise
    except Exception as exc:
        print(f'ERROR: {exc.__class__.__name__}: {exc}', file=sys.stderr)
        sys.exit(1)
    print('Fertig.')


if __name__ == '__main__':
    main()
