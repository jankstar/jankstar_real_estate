# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"""
Einstellungen einer neuen Datenbank für die Demodaten herstellen.

Zweck:
    Erster Schritt der Demodaten (demo_run.py, Schritt "setup"). Setzt die
    Einstellungen, die von der Gesellschaft abhängen und nicht mit den
    Daten-XML kommen, mit den Werten der Testdatenbank (Bestandsaufnahme
    S5a, specs/archiv/Q8-demo-daten.md Kap. 4.5). Setzt nur leere Felder
    und legt nur Fehlendes an; ein abweichender vorhandener Wert bleibt und
    wird als Hinweis ausgegeben.

Voraussetzungen (von Hand):
    Datenbank mit aktiviertem Modul real_estate, Gesellschaft (ID 1, Partei
    ID 1, z. B. ImmoBau GmbH), Kontenrahmen aus der Vorlage
    "Kontenrahmen der Wohnungswirtschaft (WoWi)" (real_estate.wowi_root)
    für die Gesellschaft angelegt.
    Nur für E9 (Austausch mit einer Banking-Software, freiwillig): Modul
    account_banking_folder in der Datenbank aktiviert; in der trytond.conf,
    Abschnitt [account_banking_folder], roots (genau eine absolute Wurzel,
    der Ordner besteht) und exchange = True. Das Skript ändert die
    trytond.conf nicht.

Prüfungen zu Beginn (Abbruch mit Exit-Code 1):
    P1  Gesellschaft ID 1 mit Partei ID 1.
    P2  Das Wurzelkonto der Gesellschaft hat die Vorlage real_estate.wowi_root.

Ablauf:
    E1  Partei der Gesellschaft: Konten Forderungen 2000 / Verbindlichkeiten
        4420, Steuerregeln Kunde/Lieferant "... Unternehmen in der EU (mit
        USt-ID)", Zahlungsbedingungen Kunde "03 Tage netto" / Lieferant
        "Net 15 days", Kunden- und Lieferantenwährung EUR, Sprache Deutsch,
        Anrede "Sehr geehrte Damen und Herren", Partei-Rolle "Companies"
        (party_role_number_company, Nummer 10000; die Folgenummer, z. B.
        10001, bildet das Modul aus Rolle und Code der Partei).
    E2  Gesellschaft: RE-Rechnungswesen = re_accounting_default.
    E3  Rechnungswesen / Einstellungen: Standardkonten Forderungen 2000,
        Verbindlichkeiten 4420, Ertrag 6000, Aufwand 8050.
    E4  Konto und Konto Abrechnungseinheit an den sechs Vertragsarten,
        Prozessvorlagen Einzug/Auszug/Mieterwechsel am Gewerbemietvertrag,
        Konto an den neun Konditionsarten, Konto je Kostenart (20),
        14 Aufgabenregeln aktiv, Gesellschaft an 16 Aufgabenregeln, sieben
        Cron-Aufträge an re_accounting_default, Gesellschaft am Cron
        "Immobilien: tägliche Aufgabe" (cron_real_estate_daily). Die Werte
        des Preisindex VPI-DE lädt demo_contracts.py (CSV-Datei und "Werte
        abrufen"); demo_setup.py braucht kein Netz.
    E4a Zuordnung Konditionsart <-> Vertragsart (15 Zuordnungen).
    E5  Strikte Nummernkreise, je Jahr fünf (Buchungssatz, Lieferantenrechnung,
        Kundenrechnung, Lieferantenrechnung Storno, Kundenrechnung Storno):
        Die fünf aus core/basic_de.xml (sequence_strict_10/20/30/29/39,
        Name "2025/<n> - ...", Präfix 25<n>) erhalten die Gesellschaft (nur
        wenn leer) und gelten für das Jahr in ihrem Namen. Für jedes übrige
        Jahr von Startjahr bis Startjahr + 2 legt das Skript fünf neue nach
        demselben Muster an: Name "<Jahr>/<n> - <Bezeichnung>", Präfix
        <JJ><n>, Polsterung 5, Schritt 1, gleicher Typ, Gesellschaft;
        vorhanden ist ein Nummernkreis, wenn einer mit diesem Namen und Typ
        für die Gesellschaft existiert.
    E6  Geschäftsjahre Startjahr bis Startjahr + 2: Name = Jahr,
        01.01.-31.12., Nummernkreis der Buchungen <Jahr>/1, eine Zeile
        Rechnungsnummernkreise ohne Periode (<Jahr>/2, /4, /3, /5), danach
        12 Monatsperioden (Standard create_period). Ein vorhandenes
        Geschäftsjahr bleibt; fehlen ihm Perioden oder Rechnungsnummernkreise,
        werden sie ergänzt.
    E7  Hausbank und Bankkonten der Gesellschaft (Standardmodul bank):
        Partei "Berliner Sparkasse" (Sprache Deutsch, Adresse mit Land DE,
        Partei-Rolle "Banks", party_role_number_bank, Nummer 50000), Bank
        mit BIC BELADEBEXXX (BLZ 10050000 steckt in der IBAN, bank hat kein
        Feld dafür) und zwei Bankkonten in EUR mit der Partei der
        Gesellschaft als Inhaber: Girokonto (IBAN DE46 1005 0000 1234 5678 90,
        Kontonummer 1234567890) und Festgeldkonto (IBAN
        DE19 1005 0000 1234 5678 91, Kontonummer 1234567891); die
        Kontonummer als zweite Nummer vom Typ "Sonstige". bank.account hat
        kein Feld für Bezeichnung und Kontoart, sie erscheinen nur in der
        Ausgabe. Vorhanden ist die Bank über die BIC, ein Konto über die
        IBAN; fehlt einem vorhandenen Konto der Inhaber oder die
        Kontonummer, wird sie ergänzt.
        Sachkonten der Bank in der Gesellschaft (Vorlage WoWi, Untergruppen
        274/279): 2740 "Berliner Sparkasse – Girokonto (Hauptkonto)", 2741
        "... – Transferkonto Ausgang (DTA / SEPA)", 2742 "... –
        Transferkonto Eingang (Lastschrift)", 2750 "... – Festgeldkonto",
        2790 "Geldtransit (allgemein)" - nur solange das Konto noch den
        Namen der Vorlage trägt, mit "Vorlage überschreiben"
        (template_override), damit "Kontenplan aktualisieren" den Namen
        behält. Fehlt ein Konto (Kontenplan vor der Erweiterung angelegt),
        nur ein Hinweis.
    E8  Zahlungsverkehr (specs/spezifikation-zahlungsverkehr.md, Block Q10):
        Buchungsjournale "Bank Berliner Sparkasse" (BSK, Kontoauszug) und
        "Zahlungsverkehr" (ZV, Allgemein); Kontoauszugsjournale
        "Berliner Sparkasse – Girokonto" (2740, Giro-IBAN) und
        "... – Festgeldkonto" (2750, Festgeld-IBAN), Prüfung Saldo;
        Zahlungsjournale "SEPA-Überweisung Berliner Sparkasse"
        (Verrechnungskonto 2741) und "SEPA-Lastschrift Berliner Sparkasse"
        (2742), beide mit pain.001.001.09 / pain.008.001.08 (der Standard
        verlangt bei SEPA beide Formate), Verfahren SEPA,
        Giro-IBAN, Sammelbuchung, Entgelt SLEV, Verrechnungsjournal ZV,
        Buchungsverzögerung 0; Gläubiger-ID DE98ZZZ09999999999
        (Test-Gläubiger-ID der Bundesbank) an der Partei der Gesellschaft;
        Auszugsregeln 10 Zahlungslauf (MsgId = SEPA-ID der Zahlungsgruppe),
        30 Miete Vertragsnummer (Verwendungszweck), 40/50 Partei über die
        IBAN (Gutschrift / Belastung). Vorhanden: Journale über Code bzw.
        Name, Regeln über den Namen; ein abweichender Wert bleibt (Hinweis),
        außer Regel 10 mit dem Schlüssel einer früheren Fassung (PmtInfId),
        die korrigiert wird; eine vorhandene Regel "Einzelzahlung" (frühere
        Fassung) nur als Hinweis.
    E9  Austauschverzeichnis für account_banking_folder (Block Q14); ist das
        Modul nicht aktiviert, eine Zeile "übersprungen". Ordner unter der
        Wurzel demo/<Datenbank>/ IN_CAMT, IN_ARCHIVE, ERROR, OUT_PAIN, TMP
        und BANK (nur für die simulierte Banking-Software), danach das
        Austauschverzeichnis "Demo Banking-Software" der Gesellschaft für das
        Girokonto: camt.053 mit Auszugsregeln, Mindestalter 0, Export der
        Zahlungen, die Banking-Software löscht abgeholte Dateien, Archivieren
        nach 0 Tagen, kein automatischer Import oder Export; zum Schluss
        "Verzeichnisse prüfen" (banking.folder.check). Nichts angelegt, nur ein
        Hinweis: roots/exchange fehlen oder sind ungültig, der Benutzer admin
        gehört nicht der Gesellschaft an, die Gesellschaft hat schon ein
        anderes aktives Austauschverzeichnis oder "Demo Banking-Software" ist
        archiviert. Ist es vorhanden, werden nur fehlende Ordner ergänzt;
        abweichende Werte bleiben (Hinweis). Die Cron-Aufträge von
        account_banking_folder bleiben inaktiv.
    Der Benutzer admin wird nicht geändert.

    Datensätze aus den Daten-XML werden über ihre XML-ID gesucht
    (ir.model.data), Konten über ihre Nummer (code) in der Gesellschaft,
    Steuerregeln über ihre Vorlage, die Währung über den Code EUR, die
    Sprache über den Code de, Cron-Aufträge über ihre Aufgabe (task), die
    Bank über die BIC, Bankkonten über die IBAN, Journale über Code bzw.
    Name, Auszugsregeln über den Namen.

Verwendung:
    python tests/demo_setup.py --database <Datenbankname> [--config <trytond.conf>] [--year <Startjahr>]

    --year  Startjahr der Demodaten (Vorgabe: aktuelles Jahr - 1); Geschäftsjahre
            und Nummernkreise für Startjahr bis Startjahr + 2

Ausgabe:
    je Einstellung eine Zeile "angelegt", "gesetzt", "vorhanden" oder
    "Hinweis" (vorhandener Wert weicht ab oder Feld fehlt, bleibt
    unverändert); E9 ohne account_banking_folder "übersprungen". Aus der
    trytond.conf erscheint nur die Wurzel der Austauschverzeichnisse.

Exit-Codes:
    0 = etwas angelegt oder gesetzt, 1 = Prüfung P1/P2 nicht erfüllt oder
    Fehler, 2 = falscher Aufruf (argparse), 3 = alles vorhanden, nichts
    angelegt oder gesetzt (EXIT_EXISTS; demo_run.py zeigt den Schritt als
    "übersprungen").
"""

import argparse
import datetime
import os
import sys
from decimal import Decimal

from proteus import Model, Wizard, config

# Exit code "everything exists, nothing created or set" (demo_run.py shows
# the step as skipped); 0 = done, 1 = error, 2 = wrong call (argparse)
EXIT_EXISTS = 3

COMPANY_ID = 1
MODULE = 'real_estate'

# E1: party of the company
PARTY_RECEIVABLE = '2000'
PARTY_PAYABLE = '4420'
PARTY_CUSTOMER_TAX_RULE = 'real_estate.wowi_tax_rule_sale_EU_USTID'
PARTY_SUPPLIER_TAX_RULE = 'real_estate.wowi_tax_rule_purchase_EU_USTID'
PARTY_CUSTOMER_PAYMENT_TERM = 'real_estate.payment_term_net3'
PARTY_SUPPLIER_PAYMENT_TERM = 'account_invoice.payment_term_net15'
PARTY_CURRENCY = 'EUR'
PARTY_LANG = 'de'
PARTY_SALUTATION = 'Sehr geehrte Damen und Herren'
PARTY_SALUTATION_DEFAULT_EN = 'Dear Sir or Madam'
# party role 'Companies' (core/party.xml, number 10000); the sequence of the
# party follows from role and code in the module (core/party.py)
PARTY_ROLE_NUMBER = 'party_role_number_company'

# E3: default accounts of the accounting configuration
CONFIG_ACCOUNTS = [
    ('default_account_receivable', '2000'),
    ('default_account_payable', '4420'),
    ('default_category_account_revenue', '6000'),
    ('default_category_account_expense', '8050'),
    ]

# E4: contract types (XML id, party account, settlement account)
CONTRACT_TYPE_ACCOUNTS = [
    ('contract_rental_agreement_type', '2000', '6010'),
    ('contract_parking_space_lease_agreement_type', '2000', '6010'),
    ('contract_debit_costs_agreement_type', '2300', '6010'),
    ('contract_credit_costs_agreement_type', '4420', '8290'),
    ('contract_commercial_lease_agreement_type', '2000', '6010'),
    ('contract_condominium_fee_agreement_type', '2000', '6010'),
    ]
# E4: process templates of the commercial lease agreement
COMMERCIAL_PROCESS_TEMPLATES = [
    ('start_process_template', 'process_template_move_in'),
    ('termination_process_template', 'process_template_move_out'),
    ('partner_change_process_template', 'process_template_partner_change'),
    ]
# E4: term types (XML id, account)
TERM_TYPE_ACCOUNTS = [
    ('contract_term_type_apartment_rent', '6000'),
    ('contract_term_type_rent_reduction', '6090'),
    ('contract_term_type_subletting_surcharge', '6020'),
    ('contract_term_type_parking_space_rent', '6004'),
    ('contract_term_type_rent_deposit', '4391'),
    ('contract_term_type_operating_costs', '4310'),
    ('contract_term_type_heating_costs', '4310'),
    ('contract_term_type_commercial_rent', '6002'),
    ('contract_term_type_service_charge', '6000'),
    ]
# E4a: term type -> contract types
TERM_TYPE_CONTRACT_TYPES = [
    ('contract_term_type_apartment_rent', [
            'contract_rental_agreement_type']),
    ('contract_term_type_rent_reduction', [
            'contract_rental_agreement_type',
            'contract_parking_space_lease_agreement_type',
            'contract_commercial_lease_agreement_type']),
    ('contract_term_type_subletting_surcharge', [
            'contract_rental_agreement_type']),
    ('contract_term_type_parking_space_rent', [
            'contract_rental_agreement_type',
            'contract_parking_space_lease_agreement_type',
            'contract_debit_costs_agreement_type']),
    ('contract_term_type_rent_deposit', [
            'contract_rental_agreement_type']),
    ('contract_term_type_operating_costs', [
            'contract_rental_agreement_type',
            'contract_commercial_lease_agreement_type']),
    ('contract_term_type_heating_costs', [
            'contract_rental_agreement_type',
            'contract_commercial_lease_agreement_type']),
    ('contract_term_type_commercial_rent', [
            'contract_commercial_lease_agreement_type']),
    ('contract_term_type_service_charge', [
            'contract_condominium_fee_agreement_type']),
    ]
# E4: account per cost type (XML id, account)
COST_TYPE_ACCOUNTS = [
    ('cost_type_Grundsteuer', '8910'),
    ('cost_type_Gebäudeversicherung', '8000'),
    ('cost_type_Wasserversorgung', '8000'),
    ('cost_type_Heizung', '8002'),
    ('cost_type_Heizung_Wartung', '8002'),
    ('cost_type_warmwasser', '8002'),
    ('cost_type_Heizung_Warmwasser_verbunden', '8002'),
    ('cost_type_Aufzug', '8000'),
    ('cost_type_Sraßenreinigung', '8000'),
    ('cost_type_Muellabfuhr', '8000'),
    ('cost_type_Hausreinigung', '8000'),
    ('cost_type_Gartenpflege', '8000'),
    ('cost_type_Hausstrom', '8000'),
    ('cost_type_Schornsteinfeger', '8000'),
    ('cost_type_Hausmeister', '8000'),
    ('cost_type_Antennenanlage', '8000'),
    ('cost_type_Waeschepflege', '8000'),
    ('cost_type_Sonstiges', '8000'),
    ('cost_type_Verwaltungskosten', '8500'),
    ('cost_type_Instandhaltungsruecklage', '8050'),
    ]
# E4: task rules activated by hand in the test system (XML: inactive)
TASK_RULES_ACTIVE = ['v03', 'v08', 'm01', 'm05', 'm06', 'm07', 'm08',
    'b01', 'b02', 'o01', 'o03', 'o04', 'p01', 'p02']
# E4: task rules with the company (all except s02 and m09)
TASK_RULES_COMPANY = ['v02', 'v03', 'v07', 'v08', 'm01', 'm05', 'm06',
    'm07', 'm08', 'b01', 'b02', 'o01', 'o03', 'o04', 'p01', 'p02']
# E4: cron tasks of re_accounting_default (values as in the test system)
CRON_TASKS = [
    {'task': 'update_contract_status', 'interval_days': 1},
    {'task': 'update_contract_cash_flow', 'interval_months': 1},
    {'task': 'book_contract_cash_flow', 'interval_months': 1,
        'schedule_day_of_month': 25, 'invoice_state': 'posted'},
    {'task': 'update_option_rate', 'interval_months': 1,
        'schedule_day_of_month': 1},
    {'task': 'task_notify', 'interval_days': 1},
    {'task': 'task_rules', 'interval_days': 1},
    {'task': 'inspection_plans', 'interval_days': 1},
    ]
CRON_TASK_DEFAULTS = {'horizon_months_ahead': 1,
    'future_contracts_horizon_days': 60, 'invoice_state': 'draft'}

# E5: strict sequences of core/basic_de.xml (XML id, number in the name)
BASIC_SEQUENCES = [
    ('sequence_strict_10', 1),
    ('sequence_strict_20', 2),
    ('sequence_strict_30', 3),
    ('sequence_strict_29', 4),
    ('sequence_strict_39', 5),
    ]
# E6: invoice sequence fields -> number of the strict sequence
INVOICE_SEQUENCE_FIELDS = [
    ('in_invoice_sequence', 2),
    ('out_invoice_sequence', 3),
    ('in_credit_note_sequence', 4),
    ('out_credit_note_sequence', 5),
    ]

# E7: house bank and bank accounts of the company (standard module bank)
BANK_NAME = 'Berliner Sparkasse'
BANK_COUNTRY = 'DE'
# the bank code (BLZ) is part of the IBAN; the model bank has no field
BANK_CODE = '10050000'
BANK_BIC = 'BELADEBEXXX'
BANK_CURRENCY = 'EUR'
BANK_ROLE_NUMBER = 'party_role_number_bank'
# (name, kind, account number, IBAN): bank.account has no field for name
# and kind, they are shown in the output only
BANK_ACCOUNTS = [
    ('Berliner Sparkasse - Girokonto', 'Girokonto (Kontokorrent)',
        '1234567890', 'DE46100500001234567890'),
    ('Berliner Sparkasse - Festgeldkonto', 'Festgeldkonto (Termingeld)',
        '1234567891', 'DE19100500001234567891'),
    ]

# E7: names of the company accounts of the bank (code, name of the template,
# name in the company); set only while the account still has the template
# name, with "Override Template" so that "Update Chart" keeps it
BANK_LEDGER_ACCOUNTS = [
    ('2740', 'Guthaben bei Kreditinstituten',
        'Berliner Sparkasse – Girokonto (Hauptkonto)'),
    ('2741', 'Bank – Transferkonto Ausgang (Zahlungsausgang)',
        'Berliner Sparkasse – Transferkonto Ausgang (DTA / SEPA)'),
    ('2742', 'Bank – Transferkonto Eingang (Lastschrift)',
        'Berliner Sparkasse – Transferkonto Eingang (Lastschrift)'),
    ('2750', 'Festgeld / Termingeld', 'Berliner Sparkasse – Festgeldkonto'),
    ('2790', 'Geldtransit', 'Geldtransit (allgemein)'),
    ]

# E8: payment and statement journals (specs/spezifikation-zahlungsverkehr.md)
STATEMENT_ACCOUNT_JOURNAL = ('BSK', 'Bank Berliner Sparkasse', 'statement')
CLEARING_ACCOUNT_JOURNAL = ('ZV', 'Zahlungsverkehr', 'general')
# (name, account, IBAN of the bank account)
STATEMENT_JOURNALS = [
    ('Berliner Sparkasse – Girokonto', '2740', 'DE46100500001234567890'),
    ('Berliner Sparkasse – Festgeldkonto', '2750', 'DE19100500001234567891'),
    ]
STATEMENT_VALIDATION = 'balance'
# (name, clearing account); the standard requires both flavors on every
# SEPA journal, the direction follows from the use and the clearing account
PAYMENT_JOURNALS = [
    ('SEPA-Überweisung Berliner Sparkasse', '2741'),
    ('SEPA-Lastschrift Berliner Sparkasse', '2742'),
    ]
PAYMENT_PAYABLE_FLAVOR = 'pain.001.001.09'
PAYMENT_RECEIVABLE_FLAVOR = 'pain.008.001.08'
PAYMENT_IBAN = 'DE46100500001234567890'
PAYMENT_CHARGE_BEARER = 'SLEV'
# rule 10 of an earlier version (key of the PmtInfId) - corrected; the
# former rule 'Einzelzahlung' is only reported
STATEMENT_RULE_OLD_KEYS = {'Zahlungslauf': 'camt_payment_information_identification'}
STATEMENT_RULES_OBSOLETE = ['Einzelzahlung']
# test creditor identifier of the Deutsche Bundesbank
CREDITOR_IDENTIFIER = 'DE98ZZZ09999999999'
# statement rules of the current account, applied in this order:
# (sequence, name, information key, regular expression, amount low, high)
# The payment group is found by its SEPA id = MsgId of the pain message
# (account.payment.group.search_rec_name); the PmtInfId is a UUID per
# payment block and the EndToEndId the id of the payment, neither is found
# by the standard rules (no rule on them).
STATEMENT_RULES = [
    (10, 'Zahlungslauf', 'camt_message_identification',
        r'(?P<payment_group>.+)', None, None),
    (30, 'Miete Vertragsnummer', 'camt_remittance_information',
        r'(?P<contract>\b[0-9A-Za-z]+-\d+-\d+\b)', '0.01', None),
    (40, 'Gutschrift Partei über IBAN', 'camt_debtor_iban',
        r'(?P<bank_account>.+)', '0.01', None),
    (50, 'Belastung Partei über IBAN', 'camt_creditor_iban',
        r'(?P<bank_account>.+)', None, '-0.01'),
    ]

# E9: exchange folder of the module account_banking_folder (block Q14);
# the folders lie below <root>/demo/<database>/
EXCHANGE_MODULE = 'account_banking_folder'
EXCHANGE_NAME = 'Demo Banking-Software'
EXCHANGE_IBAN = 'DE46100500001234567890'
# (field of banking.folder, folder)
EXCHANGE_PATHS = [
    ('camt_path', 'IN_CAMT'),
    ('camt_archive_path', 'IN_ARCHIVE'),
    ('camt_error_path', 'ERROR'),
    ('pain_path', 'OUT_PAIN'),
    ('pain_staging_path', 'TMP'),
    ]
# folder of the simulated banking software, unknown to Tryton
EXCHANGE_BANK_FOLDER = 'BANK'
EXCHANGE_VALUES = {
    'camt_import': True,
    'camt_053': True,
    'camt_min_age': 0,
    'camt_apply_rules': True,
    'camt_auto_import': False,
    'camt_archive_days': 0,
    'pain_export': True,
    'pain_auto_export': False,
    'pain_software_deletes': True,
    'pain_archive_days': 0,
    }

START_YEAR = datetime.date.today().year - 1


def set_start_year(year: int) -> None:
    global START_YEAR
    START_YEAR = year


# ---------------------------------------------------------------------------
# Verbindung und Ausgabe
# ---------------------------------------------------------------------------

def connect(database: str, cfg_file: str | None):
    if cfg_file:
        return config.set_trytond(database=database, config_file=cfg_file)
    return config.set_trytond(database=database)


class Report:
    """Collects the result of every setting."""

    def __init__(self):
        self.counts = {'angelegt': 0, 'gesetzt': 0, 'vorhanden': 0,
            'Hinweis': 0}

    def __call__(self, status, text):
        self.counts[status] += 1
        print(f'  {status:<10} {text}', flush=True)

    @property
    def changed(self):
        return self.counts['angelegt'] + self.counts['gesetzt']


report = Report()


def fail(message):
    print(f'ERROR: {message}', file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Suchen
# ---------------------------------------------------------------------------

def xml_record(model, xml_id):
    """Record of the data XML by its XML id ('module.fs_id' or fs_id of the
    module real_estate)."""
    if '.' not in xml_id:
        xml_id = f'{MODULE}.{xml_id}'
    ModelData = Model.get('ir.model.data')
    try:
        db_id = ModelData.get_id(xml_id, config.get_config().context)
    except Exception:
        fail(f'Datensatz {xml_id} ({model}) nicht gefunden - Modul '
            f'aktuell? (trytond-admin -u real_estate)')
    return Model.get(model)(db_id)


_accounts = {}


def account(code, company):
    if code not in _accounts:
        Account = Model.get('account.account')
        found = Account.find([
                ('company', '=', company.id),
                ('code', '=', code),
                ])
        if len(found) != 1:
            fail(f'Konto {code} in der Gesellschaft '
                f'{"nicht gefunden" if not found else "mehrfach"}.')
        _accounts[code] = found[0]
    return _accounts[code]


def label(record):
    if record is None:
        return '-'
    if record.__class__.__name__ == 'account.account':
        return f'{record.code} {record.name}'
    return record.rec_name


def set_m2o(record, field, value, text):
    """Set a Many2One only if empty. Returns True if set (record must be
    saved by the caller)."""
    current = getattr(record, field)
    if current is None:
        setattr(record, field, value)
        report('gesetzt', f'{text}: {label(value)}')
        return True
    if current.id == value.id:
        report('vorhanden', f'{text}: {label(current)}')
    else:
        report('Hinweis', f'{text}: {label(current)} (Vorgabe '
            f'{label(value)}, unverändert)')
    return False


# ---------------------------------------------------------------------------
# P1 / P2
# ---------------------------------------------------------------------------

def check_prerequisites():
    print('Prüfungen')
    Company = Model.get('company.company')
    companies = Company.find([('id', '=', COMPANY_ID)])
    if not companies:
        fail('P1: keine Gesellschaft mit der ID 1.')
    company, = companies
    if company.party.id != 1:
        fail(f'P1: die Partei der Gesellschaft hat die ID {company.party.id}, '
            f'erwartet 1.')
    print(f'  P1 ok     Gesellschaft ID 1: {company.rec_name} (Partei ID 1)')
    Account = Model.get('account.account')
    roots = Account.find([
            ('company', '=', company.id),
            ('parent', '=', None),
            ])
    if not roots:
        fail('P2: die Gesellschaft hat keinen Kontenrahmen.')
    template = xml_record('account.account.template', 'wowi_root')
    if len(roots) != 1 or not roots[0].template \
            or roots[0].template.id != template.id:
        fail('P2: der Kontenrahmen der Gesellschaft stammt nicht aus der '
            'Vorlage "Kontenrahmen der Wohnungswirtschaft (WoWi)".')
    print(f'  P2 ok     Kontenrahmen: {roots[0].name}')
    return company


# ---------------------------------------------------------------------------
# E1 - E3
# ---------------------------------------------------------------------------

def setup_party(company):
    print('E1 Partei der Gesellschaft')
    Party = Model.get('party.party')
    party = Party(company.party.id)
    TaxRule = Model.get('account.tax.rule')
    Currency = Model.get('currency.currency')
    Lang = Model.get('ir.lang')

    def tax_rule(xml_id):
        template = xml_record('account.tax.rule.template', xml_id)
        rules = TaxRule.find([
                ('company', '=', company.id),
                ('template', '=', template.id),
                ])
        if not rules:
            fail(f'Steuerregel aus der Vorlage {template.name} nicht '
                f'gefunden.')
        return rules[0]

    currency, = Currency.find([('code', '=', PARTY_CURRENCY)])
    lang, = Lang.find([('code', '=', PARTY_LANG)])
    changed = False
    for field, value, text in [
            ('account_receivable', account(PARTY_RECEIVABLE, company),
                'Konto Forderungen'),
            ('account_payable', account(PARTY_PAYABLE, company),
                'Konto Verbindlichkeiten'),
            ('customer_tax_rule', tax_rule(PARTY_CUSTOMER_TAX_RULE),
                'Steuerregel Kunde'),
            ('supplier_tax_rule', tax_rule(PARTY_SUPPLIER_TAX_RULE),
                'Steuerregel Lieferant'),
            ('customer_payment_term', xml_record(
                    'account.invoice.payment_term',
                    PARTY_CUSTOMER_PAYMENT_TERM), 'Zahlungsbedingung Kunde'),
            ('supplier_payment_term', xml_record(
                    'account.invoice.payment_term',
                    PARTY_SUPPLIER_PAYMENT_TERM),
                'Zahlungsbedingung Lieferant'),
            ('customer_currency', currency, 'Kundenwährung'),
            ('supplier_currency', currency, 'Lieferantenwährung'),
            ('lang', lang, 'Sprache'),
            ('role_number', xml_record('real_estate.party.role_number',
                    PARTY_ROLE_NUMBER), 'Partei-Rolle'),
            ]:
        if field not in party._fields:
            # customer/supplier currency come with the modules sale/purchase
            report('Hinweis', f'{text}: Feld {field} nicht vorhanden '
                '(Modul sale/purchase nicht aktiviert), übersprungen')
            continue
        changed |= set_m2o(party, field, value, text)
    # the module default (msg_salutation) in English counts as not set
    if party.salutation in (None, '', PARTY_SALUTATION_DEFAULT_EN):
        party.salutation = PARTY_SALUTATION
        report('gesetzt', f'Anrede: {PARTY_SALUTATION}')
        changed = True
    elif party.salutation == PARTY_SALUTATION:
        report('vorhanden', f'Anrede: {party.salutation}')
    else:
        report('Hinweis', f'Anrede: {party.salutation} (Vorgabe '
            f'{PARTY_SALUTATION}, unverändert)')
    if changed:
        party.save()
        party = Party(party.id)
    if party.role_number:
        print(f'  {"":<10} Folgenummer der Partei: {party.sequence}')


def setup_company(company):
    print('E2 Rechnungswesen der Gesellschaft')
    Company = Model.get('company.company')
    company = Company(company.id)
    re_accounting = xml_record('real_estate.re_accounting',
        're_accounting_default')
    if set_m2o(company, 're_accounting', re_accounting, 'RE-Rechnungswesen'):
        company.save()


def setup_account_configuration(company):
    print('E3 Rechnungswesen / Einstellungen')
    Configuration = Model.get('account.configuration')
    configuration = Configuration(1)
    changed = False
    names = {
        'default_account_receivable': 'Standardkonto Forderungen',
        'default_account_payable': 'Standardkonto Verbindlichkeiten',
        'default_category_account_revenue': 'Standardkonto Ertrag',
        'default_category_account_expense': 'Standardkonto Aufwand',
        }
    for field, code in CONFIG_ACCOUNTS:
        changed |= set_m2o(configuration, field, account(code, company),
            names[field])
    if changed:
        configuration.save()


# ---------------------------------------------------------------------------
# E4 / E4a
# ---------------------------------------------------------------------------

def setup_contract_types(company):
    print('E4 Vertragsarten')
    for xml_id, party_code, billing_code in CONTRACT_TYPE_ACCOUNTS:
        c_type = xml_record('real_estate.contract.type', xml_id)
        name = f'{c_type.name} ({c_type.sequence})'
        changed = set_m2o(c_type, 'account', account(party_code, company),
            f'{name}: Konto')
        changed |= set_m2o(c_type, 'account_billing_unit',
            account(billing_code, company),
            f'{name}: Konto Abrechnungseinheit')
        if xml_id == 'contract_commercial_lease_agreement_type':
            for field, template_id in COMMERCIAL_PROCESS_TEMPLATES:
                changed |= set_m2o(c_type, field, xml_record(
                        'real_estate.process.template', template_id),
                    f'{name}: {c_type._fields[field]["string"]}')
        if changed:
            c_type.save()


def setup_term_types(company):
    print('E4 Konditionsarten')
    for xml_id, code in TERM_TYPE_ACCOUNTS:
        term_type = xml_record('real_estate.contract.term.type', xml_id)
        if set_m2o(term_type, 'account', account(code, company),
                f'{term_type.name} ({term_type.sequence}): Konto'):
            term_type.save()

    print('E4a Zuordnung Konditionsart - Vertragsart')
    ContractType = Model.get('real_estate.contract.type')
    for xml_id, c_type_ids in TERM_TYPE_CONTRACT_TYPES:
        term_type = xml_record('real_estate.contract.term.type', xml_id)
        wanted = [xml_record('real_estate.contract.type', c) for c in
            c_type_ids]
        current = {c.id for c in term_type.c_type}
        missing = [c for c in wanted if c.id not in current]
        name = f'{term_type.name} ({term_type.sequence})'
        for c_type in missing:
            # fresh instance, see proteus M2M pattern (no shared _group)
            term_type.c_type.append(ContractType(c_type.id))
            report('angelegt', f'{name} - {c_type.name} ({c_type.sequence})')
        present = [c for c in wanted if c.id in current]
        if present:
            report('vorhanden', f'{name} - ' + ', '.join(
                    f'{c.name} ({c.sequence})' for c in present))
        extra = current - {c.id for c in wanted}
        if extra:
            report('Hinweis', f'{name}: weitere Vertragsarten ' + ', '.join(
                    f'{c.name} ({c.sequence})' for c in term_type.c_type
                    if c.id in extra) + ' (unverändert)')
        if missing:
            term_type.save()


def setup_cost_types(company):
    print('E4 Kostenarten')
    for xml_id, code in COST_TYPE_ACCOUNTS:
        cost_type = xml_record('real_estate.cost_type', xml_id)
        if set_m2o(cost_type, 'account', account(code, company),
                f'{cost_type.name}: Konto'):
            cost_type.save()


def setup_task_rules(company):
    print('E4 Aufgabenregeln')
    Rule = Model.get('real_estate.task.rule')
    for code in sorted(set(TASK_RULES_ACTIVE) | set(TASK_RULES_COMPANY),
            key=(TASK_RULES_COMPANY + TASK_RULES_ACTIVE).index):
        rule = xml_record('real_estate.task.rule', f'task_rule_{code}')
        name = f'{code.upper()} {rule.name}'
        values = {}
        if code in TASK_RULES_ACTIVE:
            if rule.active:
                report('vorhanden', f'{name}: aktiv')
            else:
                values['active'] = True
                report('gesetzt', f'{name}: aktiv')
        if code in TASK_RULES_COMPANY:
            if set_m2o(rule, 'company', company, f'{name}: Gesellschaft'):
                values['company'] = company.id
        if values:
            # The fields of an inactive rule are read-only for the client -
            # written without the access check
            Rule.write([rule], values, dict(
                    config.get_config().context, _check_access=False))


def setup_cron(company):
    print('E4 Cron-Aufträge')
    CronTask = Model.get('real_estate.cron_task')
    re_accounting = xml_record('real_estate.re_accounting',
        're_accounting_default')
    for values in CRON_TASKS:
        values = dict(CRON_TASK_DEFAULTS, **values)
        with config.get_config().set_context(active_test=False):
            found = CronTask.find([
                    ('re_accounting', '=', re_accounting.id),
                    ('task', '=', values['task']),
                    ])
        if found:
            task = found[0]
            diffs = [f'{k} {getattr(task, k)} (Vorgabe {v})'
                for k, v in values.items() if getattr(task, k) != v]
            if diffs:
                report('Hinweis', f'{task.name}: ' + ', '.join(diffs)
                    + ' (unverändert)')
            else:
                report('vorhanden', task.name)
            continue
        task = CronTask(re_accounting=re_accounting)
        for key, value in values.items():
            setattr(task, key, value)
        task.save()
        report('angelegt', task.name)

    Company = Model.get('company.company')
    cron = xml_record('ir.cron', 'cron_real_estate_daily')
    text = 'Immobilien: tägliche Aufgabe (cron_real_estate_daily): Gesellschaft'
    if any(c.id == company.id for c in cron.companies):
        report('vorhanden', f'{text} {company.rec_name}')
    elif cron.companies:
        report('Hinweis', f'{text} ' + ', '.join(
                c.rec_name for c in cron.companies) + ' (unverändert)')
    else:
        cron.companies.append(Company(company.id))
        cron.save()
        report('gesetzt', f'{text} {company.rec_name}')


# ---------------------------------------------------------------------------
# E5 / E6
# ---------------------------------------------------------------------------

def setup_sequences(company):
    """Returns {year: {number: strict sequence}} for the start year and
    the two following years."""
    print('E5 Strikte Nummernkreise')
    Sequence = Model.get('ir.sequence.strict')
    Company = Model.get('company.company')
    years = range(START_YEAR, START_YEAR + 3)
    patterns = {}
    result = {}
    for xml_id, number in BASIC_SEQUENCES:
        sequence = xml_record('ir.sequence.strict', xml_id)
        year_text, rest = sequence.name.split('/', 1)
        label_text = rest.split(' - ', 1)[1]
        patterns[number] = (label_text, sequence.sequence_type)
        if set_m2o(sequence, 'company', Company(company.id),
                f'{sequence.name}: Gesellschaft'):
            sequence.save()
        year = int(year_text)
        if year in years:
            result.setdefault(year, {})[number] = sequence
    for year in years:
        for number, (label_text, sequence_type) in sorted(patterns.items()):
            if number in result.get(year, {}):
                continue
            name = f'{year}/{number} - {label_text}'
            found = Sequence.find([
                    ('name', '=', name),
                    ('sequence_type', '=', sequence_type.id),
                    ('company', '=', company.id),
                    ])
            if found:
                sequence = found[0]
                report('vorhanden', name)
            else:
                sequence = Sequence(name=name)
                sequence.sequence_type = sequence_type
                sequence.company = Company(company.id)
                sequence.prefix = f'{year % 100:02d}{number}'
                sequence.padding = 5
                sequence.number_increment = 1
                sequence.type = 'incremental'
                sequence.save()
                report('angelegt', f'{name} (Präfix {sequence.prefix})')
            result.setdefault(year, {})[number] = sequence
    return result


def setup_fiscalyears(company, sequences):
    print('E6 Geschäftsjahre')
    FiscalYear = Model.get('account.fiscalyear')
    Company = Model.get('company.company')
    SequenceStrict = Model.get('ir.sequence.strict')
    for year in range(START_YEAR, START_YEAR + 3):
        start = datetime.date(year, 1, 1)
        end = datetime.date(year, 12, 31)
        seqs = sequences[year]
        found = FiscalYear.find([
                ('company', '=', company.id),
                ('start_date', '<=', end),
                ('end_date', '>=', start),
                ])
        if found:
            fiscalyear = found[0]
            if (fiscalyear.start_date, fiscalyear.end_date) != (start, end):
                report('Hinweis', f'Geschäftsjahr {fiscalyear.name}: '
                    f'{fiscalyear.start_date:%d.%m.%Y}-'
                    f'{fiscalyear.end_date:%d.%m.%Y} (unverändert)')
            else:
                report('vorhanden', f'Geschäftsjahr {fiscalyear.name}')
            if fiscalyear.move_sequence.id != seqs[1].id:
                report('Hinweis', f'Geschäftsjahr {fiscalyear.name}: '
                    f'Nummernkreis Buchungen {fiscalyear.move_sequence.name} '
                    f'(Vorgabe {seqs[1].name}, unverändert)')
        else:
            fiscalyear = FiscalYear(name=str(year))
            fiscalyear.company = Company(company.id)
            fiscalyear.start_date = start
            fiscalyear.end_date = end
            fiscalyear.move_sequence = SequenceStrict(seqs[1].id)
            # default_invoice_sequences gives one empty line for a user
            line = (fiscalyear.invoice_sequences[0]
                if fiscalyear.invoice_sequences
                else fiscalyear.invoice_sequences.new())
            line.company = Company(company.id)
            for field, number in INVOICE_SEQUENCE_FIELDS:
                setattr(line, field, SequenceStrict(seqs[number].id))
            fiscalyear.save()
            report('angelegt', f'Geschäftsjahr {year} '
                f'(Buchungen {seqs[1].name}; Rechnungen ' + ', '.join(
                    seqs[n].name for _, n in INVOICE_SEQUENCE_FIELDS) + ')')
            fiscalyear = FiscalYear(fiscalyear.id)
            fiscalyear.click('create_period')
            fiscalyear = FiscalYear(fiscalyear.id)
            report('angelegt', f'Geschäftsjahr {fiscalyear.name}: '
                f'{len(fiscalyear.periods)} Monatsperioden')
            continue
        # invoice sequences: one line without period
        fiscalyear = FiscalYear(fiscalyear.id)
        lines = list(fiscalyear.invoice_sequences)
        if lines:
            line = lines[0]
            diffs = [f'{f} {getattr(line, f).name}'
                for f, n in INVOICE_SEQUENCE_FIELDS
                if getattr(line, f) and getattr(line, f).id != seqs[n].id]
            if diffs:
                report('Hinweis', f'Geschäftsjahr {fiscalyear.name}: '
                    'Rechnungsnummernkreise ' + ', '.join(diffs)
                    + ' (unverändert)')
            else:
                report('vorhanden', f'Geschäftsjahr {fiscalyear.name}: '
                    'Rechnungsnummernkreise')
        else:
            line = fiscalyear.invoice_sequences.new()
            line.company = Company(company.id)
            for field, number in INVOICE_SEQUENCE_FIELDS:
                setattr(line, field, SequenceStrict(seqs[number].id))
            fiscalyear.save()
            report('gesetzt', f'Geschäftsjahr {fiscalyear.name}: '
                'Rechnungsnummernkreise ' + ', '.join(
                    seqs[n].name for _, n in INVOICE_SEQUENCE_FIELDS))
        # periods
        fiscalyear = FiscalYear(fiscalyear.id)
        if fiscalyear.periods:
            report('vorhanden', f'Geschäftsjahr {fiscalyear.name}: '
                f'{len(fiscalyear.periods)} Perioden')
        else:
            fiscalyear.click('create_period')
            fiscalyear = FiscalYear(fiscalyear.id)
            report('angelegt', f'Geschäftsjahr {fiscalyear.name}: '
                f'{len(fiscalyear.periods)} Monatsperioden')


# ---------------------------------------------------------------------------
# E7
# ---------------------------------------------------------------------------

def setup_bank(company):
    print('E7 Hausbank und Bankkonten')
    Party = Model.get('party.party')
    Address = Model.get('party.address')
    Country = Model.get('country.country')
    Lang = Model.get('ir.lang')
    Currency = Model.get('currency.currency')
    Bank = Model.get('bank')
    BankAccount = Model.get('bank.account')
    Number = Model.get('bank.account.number')
    RoleNumber = Model.get('real_estate.party.role_number')

    # bank (found by its BIC) with its party
    banks = Bank.find([('bic', '=', BANK_BIC)])
    if banks:
        bank = banks[0]
        report('vorhanden', f'Bank {bank.party.rec_name} ({BANK_BIC})')
        party = bank.party
    else:
        parties = Party.find([('name', '=', BANK_NAME)])
        if parties:
            party = parties[0]
            report('vorhanden', f'Partei {party.rec_name}')
        else:
            party = Party(name=BANK_NAME)
            party.lang, = Lang.find([('code', '=', PARTY_LANG)])
            party.save()
            report('angelegt', f'Partei {BANK_NAME}')
        bank = Bank(party=Party(party.id), bic=BANK_BIC)
        bank.save()
        report('angelegt', f'Bank {BANK_NAME} (BIC {BANK_BIC}, BLZ '
            f'{BANK_CODE} über die IBAN)')
    party = Party(party.id)
    # country of the bank on its first address (party saved first, address
    # separately - proteus pattern of the demo scripts)
    country, = Country.find([('code', '=', BANK_COUNTRY)])
    if party.addresses:
        address = Address(party.addresses[0].id)
        if address.country is None:
            address.country = country
            address.save()
            report('gesetzt', f'Partei {party.rec_name}: Land {BANK_COUNTRY}')
        elif address.country.id == country.id:
            report('vorhanden', f'Partei {party.rec_name}: Land '
                f'{BANK_COUNTRY}')
        else:
            report('Hinweis', f'Partei {party.rec_name}: Land '
                f'{address.country.code} (Vorgabe {BANK_COUNTRY}, unverändert)')
    else:
        address = Address(party=Party(party.id), country=country)
        address.save()
        report('angelegt', f'Partei {party.rec_name}: Adresse mit Land '
            f'{BANK_COUNTRY}')
    party = Party(party.id)
    role = xml_record('real_estate.party.role_number', BANK_ROLE_NUMBER)
    if set_m2o(party, 'role_number', RoleNumber(role.id),
            f'Partei {party.rec_name}: Partei-Rolle'):
        party.save()

    # bank accounts (found by the IBAN), owner = party of the company
    currency, = Currency.find([('code', '=', BANK_CURRENCY)])
    owner_id = company.party.id
    for name, kind, number, iban in BANK_ACCOUNTS:
        text = f'{name} ({kind}, IBAN {iban})'
        found = Number.find([
                ('type', '=', 'iban'),
                ('number_compact', '=', iban),
                ])
        if found:
            account = BankAccount(found[0].account.id)
            report('vorhanden', f'Bankkonto {text}')
            if account.bank is None or account.bank.id != bank.id:
                report('Hinweis', f'Bankkonto {name}: Bank '
                    f'{label(account.bank)} (Vorgabe {BANK_NAME}, '
                    'unverändert)')
            if owner_id not in [o.id for o in account.owners]:
                account.owners.append(Party(owner_id))
                account.save()
                report('gesetzt', f'Bankkonto {name}: Inhaber '
                    f'{company.party.rec_name}')
        else:
            account = BankAccount()
            account.bank = Bank(bank.id)
            account.currency = currency
            account.owners.append(Party(owner_id))
            account.save()
            Number(account=BankAccount(account.id), type='iban',
                number=iban, sequence=10).save()
            report('angelegt', f'Bankkonto {text}, Inhaber '
                f'{company.party.rec_name}')
        account = BankAccount(account.id)
        if any(n.type == 'other' and n.number == number
                for n in account.numbers):
            report('vorhanden', f'Bankkonto {name}: Kontonummer {number}')
        else:
            Number(account=BankAccount(account.id), type='other',
                number=number, sequence=20).save()
            report('angelegt', f'Bankkonto {name}: Kontonummer {number}')

    # names of the bank accounts in the chart of accounts of the company
    Account = Model.get('account.account')
    for code, template_name, name in BANK_LEDGER_ACCOUNTS:
        found = Account.find([
                ('company', '=', company.id),
                ('code', '=', code),
                ])
        if not found:
            report('Hinweis', f'Konto {code} fehlt in der Gesellschaft - '
                'Kontenplan aktualisieren (Rechnungswesen / Kontenplan '
                'aktualisieren), danach erneut ausführen')
            continue
        ledger, = found
        if ledger.name == name:
            report('vorhanden', f'Konto {code} {name}')
        elif ledger.name == template_name:
            ledger.name = name
            ledger.template_override = True
            ledger.save()
            report('gesetzt', f'Konto {code} {name} (Vorlage überschrieben)')
        else:
            report('Hinweis', f'Konto {code} {ledger.name} (Vorgabe {name}, '
                'unverändert)')


# ---------------------------------------------------------------------------
# E8
# ---------------------------------------------------------------------------

def _text(value):
    if hasattr(value, 'rec_name'):
        return label(value)
    return '-' if value in (None, '') else str(value)


def _same(current, value):
    if hasattr(value, 'id'):
        return current is not None and current.id == value.id
    return current == value


def ensure_record(Model, domain, values, text):
    """Record found by the domain or created with the values. Of an
    existing record only empty fields are set; a different value stays and
    is shown as a hint. Returns the record."""
    found = Model.find(domain)
    if not found:
        record = Model()
        for field, value in values.items():
            setattr(record, field, value)
        record.save()
        report('angelegt', text)
        return Model(record.id)
    record = found[0]
    changed = []
    for field, value in values.items():
        current = getattr(record, field)
        if current in (None, '') and value not in (None, ''):
            setattr(record, field, value)
            changed.append(field)
        elif not _same(current, value):
            report('Hinweis', f'{text}: {field} = {_text(current)} '
                f'(Vorgabe {_text(value)}, unverändert)')
    if changed:
        record.save()
        report('gesetzt', f'{text}: ' + ', '.join(changed))
    else:
        report('vorhanden', text)
    return Model(record.id)


def setup_payment(company):
    print('E8 Zahlungsverkehr')
    Journal = Model.get('account.journal')
    StatementJournal = Model.get('account.statement.journal')
    PaymentJournal = Model.get('account.payment.journal')
    Number = Model.get('bank.account.number')
    Currency = Model.get('currency.currency')
    Company = Model.get('company.company')
    Party = Model.get('party.party')
    Identifier = Model.get('party.identifier')
    Rule = Model.get('account.statement.rule')
    RuleInformation = Model.get('account.statement.rule.information')
    RuleLine = Model.get('account.statement.rule.line')
    Information = Model.get('account.statement.origin.information')

    currency, = Currency.find([('code', '=', BANK_CURRENCY)])

    def iban_number(iban):
        numbers = Number.find([
                ('type', '=', 'iban'),
                ('number_compact', '=', iban),
                ])
        if not numbers:
            fail(f'E8: Bankkonto mit der IBAN {iban} fehlt (E7).')
        return numbers[0]

    # account journals
    journals = {}
    for code, name, type_ in [STATEMENT_ACCOUNT_JOURNAL,
            CLEARING_ACCOUNT_JOURNAL]:
        journals[code] = ensure_record(Journal, [('code', '=', code)],
            {'name': name, 'code': code, 'type': type_},
            f'Journal {code} {name}')

    # statement journals
    statement_journals = []
    for name, code, iban in STATEMENT_JOURNALS:
        statement_journals.append(ensure_record(StatementJournal, [
                    ('company', '=', company.id),
                    ('name', '=', name),
                    ], {
                    'name': name,
                    'company': Company(company.id),
                    'journal': Journal(journals[
                            STATEMENT_ACCOUNT_JOURNAL[0]].id),
                    'currency': currency,
                    'account': account(code, company),
                    'bank_account': Model.get('bank.account')(
                        iban_number(iban).account.id),
                    'validation': STATEMENT_VALIDATION,
                    }, f'Kontoauszugsjournal {name} ({code})'))

    # creditor identifier of the company (needed for direct debits)
    party = Party(company.party.id)
    if party.sepa_creditor_identifier_used:
        if party.sepa_creditor_identifier_used == CREDITOR_IDENTIFIER:
            report('vorhanden', f'Gläubiger-ID {CREDITOR_IDENTIFIER}')
        else:
            report('Hinweis', 'Gläubiger-ID '
                f'{party.sepa_creditor_identifier_used} (Vorgabe '
                f'{CREDITOR_IDENTIFIER}, unverändert)')
    else:
        Identifier(party=Party(party.id), type='eu_at_02',
            code=CREDITOR_IDENTIFIER).save()
        report('angelegt', f'Gläubiger-ID {CREDITOR_IDENTIFIER} an der '
            f'Partei {party.rec_name}')

    # payment journals
    giro = iban_number(PAYMENT_IBAN)
    for name, code in PAYMENT_JOURNALS:
        ensure_record(PaymentJournal, [
                ('company', '=', company.id),
                ('name', '=', name),
                ], {
                'name': name,
                'company': Company(company.id),
                'currency': currency,
                'process_method': 'sepa',
                'sepa_bank_account_number': Number(giro.id),
                'sepa_payable_flavor': PAYMENT_PAYABLE_FLAVOR,
                'sepa_receivable_flavor': PAYMENT_RECEIVABLE_FLAVOR,
                'sepa_batch_booking': True,
                'sepa_charge_bearer': PAYMENT_CHARGE_BEARER,
                'clearing_account': account(code, company),
                'clearing_journal': Journal(
                    journals[CLEARING_ACCOUNT_JOURNAL[0]].id),
                'clearing_posting_delay': datetime.timedelta(0),
                }, f'Zahlungsjournal {name} (Verrechnungskonto {code})')

    # statement rules of the current account (parent saved first, the
    # information rules and lines separately - proteus pattern)
    giro_journal = statement_journals[0]
    for sequence, name, key, regex, low, high in STATEMENT_RULES:
        information, = Information.find([('name', '=', key)])
        rules = Rule.find([('company', '=', company.id), ('name', '=', name)])
        if rules:
            rule, = rules[:1]
            irules = list(rule.information_rules)
            old_key = STATEMENT_RULE_OLD_KEYS.get(name)
            if (len(irules) == 1 and old_key
                    and irules[0].key.name == old_key):
                irule = RuleInformation(irules[0].id)
                irule.key = Information(information.id)
                irule.char = regex
                irule.save()
                report('gesetzt', f'Auszugsregel {sequence} {name}: {key} '
                    f'{regex} (statt {old_key})')
            elif [(i.key.name, i.char) for i in irules] != [(key, regex)]:
                report('Hinweis', f'Auszugsregel {sequence} {name}: '
                    'Informationsregeln ' + ', '.join(
                        f'{i.key.name} {i.char}' for i in irules)
                    + f' (Vorgabe {key} {regex}, unverändert)')
            else:
                report('vorhanden', f'Auszugsregel {sequence} {name}')
            continue
        rule = Rule(name=name, sequence=sequence)
        rule.company = Company(company.id)
        rule.journal = StatementJournal(giro_journal.id)
        if low is not None:
            rule.amount_low = Decimal(low)
        if high is not None:
            rule.amount_high = Decimal(high)
        rule.save()
        RuleInformation(rule=Rule(rule.id),
            key=Information(information.id), char=regex).save()
        RuleLine(rule=Rule(rule.id), amount='pending').save()
        report('angelegt', f'Auszugsregel {sequence} {name}: {key} '
            f'{regex}')
    for name in STATEMENT_RULES_OBSOLETE:
        if Rule.find([('company', '=', company.id), ('name', '=', name)]):
            report('Hinweis', f'Auszugsregel {name} wird nicht mehr '
                'verwendet (findet keine Zahlung) - bitte von Hand löschen')


# ---------------------------------------------------------------------------
# E9
# ---------------------------------------------------------------------------

def exchange_root():
    """Root of the exchange folders from the server configuration of this
    process or None (hint). Only the root itself is shown, no other value
    of the configuration."""
    from trytond.exceptions import UserError
    from trytond.modules.account_banking_folder.core import \
        config as server_config

    section = f'trytond.conf [{EXCHANGE_MODULE}]'
    try:
        root = server_config.root()
    except UserError:
        state = ('nicht gültig (genau eine absolute Wurzel)'
            if server_config.roots() else 'nicht gesetzt')
        report('Hinweis', f'{section} roots: {state}, nichts angelegt')
        return None
    try:
        enabled = server_config.exchange_enabled()
    except UserError:
        report('Hinweis', f'{section} exchange: kein gültiger Wert, nichts '
            'angelegt')
        return None
    if not enabled:
        report('Hinweis', f'{section} exchange: nicht gesetzt oder '
            'ausgeschaltet, nichts angelegt')
        return None
    if not os.path.isdir(root):
        report('Hinweis', f'{section} roots: Ordner {root} nicht vorhanden, '
            'nichts angelegt')
        return None
    print(f'  {"":<10} Wurzel {root}, Dateiaustausch eingeschaltet')
    return root


def ensure_folders(root, folders):
    "Create the missing folders (paths relative to the root)"
    from trytond.modules.account_banking_folder.core import paths

    # resolve() makes sure that all folders lie below the root
    targets = [(f, paths.resolve(root, f)) for f in folders]
    for folder, target in targets:
        if os.path.isdir(target):
            report('vorhanden', f'Ordner {folder}')
        else:
            os.makedirs(target)
            report('angelegt', f'Ordner {folder}')


def setup_exchange(company, database):
    print('E9 Austauschverzeichnis (account_banking_folder)')
    Module = Model.get('ir.module')
    if not Module.find([
                ('name', '=', EXCHANGE_MODULE),
                ('state', '=', 'activated'),
                ]):
        print(f'  übersprungen Modul {EXCHANGE_MODULE} nicht aktiviert')
        return
    root = exchange_root()
    if root is None:
        return
    # F-CONF-07: only a user of the company may create the exchange folder
    user = Model.get('res.user')(config.get_config().user)
    if company.id not in [c.id for c in user.companies]:
        report('Hinweis', f'Benutzer {user.login} gehört nicht der '
            f'Gesellschaft {company.rec_name} an, nichts angelegt')
        return

    Directory = Model.get('banking.folder')
    Number = Model.get('bank.account.number')
    text = f'Austauschverzeichnis {EXCHANGE_NAME}'
    directories = Directory.find([
            ('companies', '=', company.id),
            ('active', 'in', [True, False]),
            ])
    own = [d for d in directories if d.name == EXCHANGE_NAME]
    own.sort(key=lambda d: not d.active)
    if not own or not own[0].active:
        others = [d.name for d in directories if d.active]
        if others:
            report('Hinweis', 'Die Gesellschaft hat schon ein aktives '
                f'Austauschverzeichnis: {", ".join(others)}; '
                f'{EXCHANGE_NAME} nicht angelegt')
            return
        if own:
            report('Hinweis', f'{text} ist archiviert, nichts angelegt '
                '(im Client "Reaktivieren")')
            return

    number, = Number.find([
            ('type', '=', 'iban'),
            ('number_compact', '=', EXCHANGE_IBAN),
            ])
    base = f'demo/{database}'
    exchange_paths = {f: f'{base}/{n}' for f, n in EXCHANGE_PATHS}
    values = dict(EXCHANGE_VALUES, **exchange_paths)
    if own:
        directory = own[0]
        report('vorhanden', text)
        for field, value in values.items():
            current = getattr(directory, field)
            if current != value:
                report('Hinweis', f'{text}: {field} = {_text(current)} '
                    f'(Vorgabe {_text(value)}, unverändert)')
        accounts = [a.id for a in directory.bank_accounts]
        if accounts != [number.account.id]:
            report('Hinweis', f'{text}: Bankkonten '
                + (', '.join(a.rec_name for a in directory.bank_accounts)
                    or '-')
                + f' (Vorgabe {number.account.rec_name}, unverändert)')
        # no folder for a path changed by hand
        folders = [p for f, p in exchange_paths.items()
            if getattr(directory, f) == p]
        ensure_folders(root, folders + [f'{base}/{EXCHANGE_BANK_FOLDER}'])
    else:
        ensure_folders(root, [*exchange_paths.values(),
                f'{base}/{EXCHANGE_BANK_FOLDER}'])
        # the company comes from the default (company of the context)
        directory = Directory(name=EXCHANGE_NAME)
        for field, value in values.items():
            setattr(directory, field, value)
        directory.bank_accounts.append(
            Model.get('bank.account')(number.account.id))
        directory.save()
        report('angelegt', f'{text} (Girokonto, IBAN {EXCHANGE_IBAN})')

    check = Wizard('banking.folder.check', [Directory(directory.id)])
    # first paragraph = the exchange folder; the second one (XSD files)
    # shows another value of the server configuration
    result = check.form.result.split('\n\n')[0]
    run, = check.form.runs
    if run.state != 'done' or run.count_done != run.count_total:
        report('Hinweis', f'{text}: "Verzeichnisse prüfen" mit Befund')
    else:
        print(f'  {"":<10} Verzeichnisse prüfen: ohne Befund')
    for line in result.splitlines():
        print(f'  {"":<10}   {line}')
    check.execute('end')


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    default_year = datetime.date.today().year - 1
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--database', required=True, help='Tryton-Datenbankname')
    parser.add_argument('--config', default=None, help='Pfad zur trytond.conf')
    parser.add_argument('--year', type=int, default=default_year,
        help=f'Startjahr (Default: aktuelles Jahr - 1 = {default_year}); '
             'Geschäftsjahre Startjahr bis Startjahr + 2')
    args = parser.parse_args()
    set_start_year(args.year)

    print(f'Datenbank:  {args.database}')
    print(f'Startjahr:  {START_YEAR} (Geschäftsjahre {START_YEAR}-'
          f'{START_YEAR + 2})')
    cfg = connect(args.database, args.config)
    cfg._context['company'] = COMPANY_ID
    print()

    try:
        company = check_prerequisites()
        setup_party(company)
        setup_company(company)
        setup_account_configuration(company)
        setup_contract_types(company)
        setup_term_types(company)
        setup_cost_types(company)
        setup_task_rules(company)
        setup_cron(company)
        sequences = setup_sequences(company)
        setup_fiscalyears(company, sequences)
        setup_bank(company)
        setup_payment(company)
        setup_exchange(company, args.database)
    except SystemExit:
        raise
    except Exception as exc:
        print(f'ERROR: {exc.__class__.__name__}: {exc}', file=sys.stderr)
        sys.exit(1)

    counts = report.counts
    print('\nErgebnis: ' + ', '.join(f'{v} {k}' for k, v in counts.items()))
    if not report.changed:
        print('Alles vorhanden, nichts angelegt oder gesetzt '
              f'(Exit-Code {EXIT_EXISTS}).')
        sys.exit(EXIT_EXISTS)
    print('Fertig.')


if __name__ == '__main__':
    main()
