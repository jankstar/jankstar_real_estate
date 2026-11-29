# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"Module tests of the area core (part of RealEstateTestCase)"
import datetime
from decimal import Decimal

from trytond.pool import Pool
from trytond.tests.test_tryton import with_transaction


class CoreTests:
    "Tests of the area core, mixed into RealEstateTestCase"

    @with_transaction()
    def test_posted_invoice_line_assignment_locked(self):
        "Posted invoice: assignment of the invoice and move lines locked"
        from trytond.model.exceptions import AccessError
        from trytond.modules.account.tests import (
            create_chart, get_fiscalyear)
        from trytond.modules.account_invoice.tests import (
            set_invoice_sequences)
        from trytond.modules.company.tests import create_company, set_company

        pool = Pool()
        Account = pool.get('account.account')
        FiscalYear = pool.get('account.fiscalyear')
        Party = pool.get('party.party')
        Invoice = pool.get('account.invoice')
        InvoiceLine = pool.get('account.invoice.line')
        Journal = pool.get('account.journal')
        MoveLine = pool.get('account.move.line')
        BaseObject = pool.get('real_estate.base_object')

        # The client shows the fields read-only once posted
        for Model in [InvoiceLine, MoveLine]:
            for name in [
                    'assignment_control', 'contract', 'term', 'base_object']:
                self.assertIn('readonly', Model._fields[name].states,
                    msg='%s.%s' % (Model.__name__, name))

        company = create_company()
        with set_company(company):
            create_chart(company)
            fiscalyear = set_invoice_sequences(get_fiscalyear(company,
                    today=datetime.date(2025, 1, 1)))
            fiscalyear.save()
            FiscalYear.create_period([fiscalyear])
            expense, = Account.search([
                    ('type.expense', '=', True),
                    ('company', '=', company.id),
                    ], limit=1)
            payable, = Account.search([
                    ('type.payable', '=', True),
                    ('party_required', '=', True),
                    ('company', '=', company.id),
                    ], limit=1)
            supplier = Party(name="Reinigung Müller", addresses=[{}])
            supplier.save()
            prop, other = BaseObject.create([{
                        'name': name, 'type': 'property',
                        'sequence': sequence, 'company': company.id,
                        'start_date': datetime.date(2025, 1, 1)}
                    for name, sequence in [('P', 10), ('Q', 20)]])

            journal, = Journal.search([('code', '=', 'EXP')])
            invoice = Invoice(type='in', party=supplier, journal=journal,
                invoice_address=supplier.addresses[0], company=company,
                currency=company.currency, account=payable,
                invoice_date=datetime.date(2025, 3, 15))
            invoice.lines = [InvoiceLine(type='line', account=expense,
                    quantity=1, unit_price=Decimal('100.00'),
                    description="Hausreinigung", base_object=prop,
                    assignment_control='operating_costs')]
            invoice.save()
            Invoice.post([invoice])
            line, = invoice.lines
            move_line, = [l for l in invoice.move.lines
                if l.account == expense]
            self.assertEqual(move_line.base_object, prop)

            for values in [
                    {'base_object': other.id},
                    {'assignment_control': 'contract'}]:
                with self.assertRaises(AccessError):
                    InvoiceLine.write([line], values)
                with self.assertRaises(AccessError):
                    MoveLine.write([move_line], values)

    def test_party_sequence_function(self):
        "Sequence of a party: role number plus the digits of the code"
        from trytond.modules.real_estate.core.party import party_sequence

        self.assertEqual(party_sequence(700000, '42'), 700042)
        self.assertEqual(party_sequence(40000, 'K-42'), 40042)
        # No check of the range: plain addition
        self.assertEqual(party_sequence(10000, '10000'), 20000)
        self.assertIsNone(party_sequence(40000, 'ABC'))
        self.assertIsNone(party_sequence(40000, None))
        self.assertIsNone(party_sequence(None, '42'))

    @with_transaction()
    def test_party_role_number(self):
        "Party role number: sequence computed on create and write"
        pool = Pool()
        Party = pool.get('party.party')
        RoleNumber = pool.get('real_estate.party.role_number')
        ModelData = pool.get('ir.model.data')

        # Standard data
        supplier = RoleNumber(ModelData.get_id(
                'real_estate', 'party_role_number_supplier'))
        self.assertEqual(supplier.number, 40000)
        self.assertEqual(
            sorted(r.number for r in RoleNumber.search([])),
            [10000, 20000, 30000, 40000, 50000, 60000, 90000])

        role, = RoleNumber.create([{'name': 'Lieferant', 'number': 700000}])
        other, = RoleNumber.create([{'name': 'Kunde', 'number': 100000}])

        # T1: create with role
        party, = Party.create([{
                    'name': 'L', 'code': '42', 'role_number': role.id}])
        self.assertEqual(party.sequence, 700042)
        # code from the sequence of the party configuration
        auto, = Party.create([{'name': 'A', 'role_number': role.id}])
        self.assertEqual(auto.sequence, 700000 + auto.code_digit)

        # T2: without role the sequence stays as entered
        manual, = Party.create([{'name': 'M', 'code': '43', 'sequence': 7}])
        self.assertEqual(manual.sequence, 7)
        Party.write([manual], {'name': 'M2'})
        self.assertEqual(manual.sequence, 7)
        Party.write([manual], {'sequence': 8})
        self.assertEqual(manual.sequence, 8)

        # T3: set, change, remove the role; change the code
        Party.write([manual], {'role_number': role.id})
        self.assertEqual(manual.sequence, 700043)
        Party.write([manual], {'role_number': other.id})
        self.assertEqual(manual.sequence, 100043)
        Party.write([manual], {'code': 'K-44'})
        self.assertEqual(manual.sequence, 100044)
        # a sequence written by hand is overruled while the role is set
        Party.write([manual], {'sequence': 5})
        self.assertEqual(manual.sequence, 100044)
        Party.write([manual], {'role_number': None})
        self.assertIsNone(manual.sequence)

        # T4: a changed number does not recompute existing parties
        RoleNumber.write([role], {'number': 800000})
        self.assertEqual(Party(party.id).sequence, 700042)
        Party.write([party], {'code': '45'})
        self.assertEqual(party.sequence, 800045)

        # T5: code without digits
        Party.write([party], {'code': 'ABC'})
        self.assertIsNone(party.sequence)

        # on_change in the client
        party.code = '46'
        party.role_number = other
        party.on_change_role_number()
        self.assertEqual(party.sequence, 100046)
        party.role_number = None
        party.on_change_role_number()
        self.assertIsNone(party.sequence)

    def test_statement_select_contract_invoice(self):
        "Rule contract number: choice of the invoice (ZV3, ZV5)"
        from trytond.modules.real_estate.core.statement import (
            select_contract_invoice)
        d = datetime.date
        candidates = [
            (d(2025, 3, 1), 3, Decimal('800.00'), 'march'),
            (d(2025, 2, 1), 2, Decimal('800.00'), 'february'),
            (d(2025, 1, 1), 1, Decimal('750.00'), 'january'),
            (d(2025, 2, 1), 4, Decimal('800.00'), 'february bis'),
            ]
        # oldest with the same amount, equal dates by id
        self.assertEqual(
            select_contract_invoice(candidates, Decimal('800.00')),
            'february')
        self.assertEqual(
            select_contract_invoice(candidates, Decimal('750.00')),
            'january')
        # no invoice with this amount, no credit, no candidates
        self.assertIsNone(
            select_contract_invoice(candidates, Decimal('799.99')))
        self.assertIsNone(
            select_contract_invoice(candidates, Decimal('-800.00')))
        self.assertIsNone(select_contract_invoice([], Decimal('800.00')))

    @with_transaction()
    def test_statement_rule_contract_number(self):
        "Rule contract number: party, invoice, other payer (ZV1-ZV4)"
        from trytond.modules.account.tests import (
            create_chart, get_fiscalyear)
        from trytond.modules.account_invoice.tests import (
            set_invoice_sequences)
        from trytond.modules.company.tests import create_company, set_company
        from trytond.transaction import Transaction

        pool = Pool()
        Account = pool.get('account.account')
        FiscalYear = pool.get('account.fiscalyear')
        Party = pool.get('party.party')
        Invoice = pool.get('account.invoice')
        Journal = pool.get('account.journal')
        BaseObject = pool.get('real_estate.base_object')
        Contract = pool.get('real_estate.contract')
        ModelData = pool.get('ir.model.data')
        Rule = pool.get('account.statement.rule')
        Information = pool.get('account.statement.origin.information')
        StatementJournal = pool.get('account.statement.journal')
        Statement = pool.get('account.statement')

        company = create_company()
        with set_company(company), \
                Transaction().set_context(_skip_warnings=True):
            create_chart(company)
            company.re_accounting = ModelData.get_id(
                'real_estate', 're_accounting_default')
            company.save()
            fiscalyear = set_invoice_sequences(get_fiscalyear(company,
                    today=datetime.date(2025, 1, 1)))
            fiscalyear.save()
            FiscalYear.create_period([fiscalyear])
            accounts = {}
            for key, domain in [
                    ('revenue', [('type.revenue', '=', True)]),
                    ('receivable', [('type.receivable', '=', True),
                            ('party_required', '=', True)]),
                    ('cash', [('type.statement', '=', 'balance'),
                            ('type.receivable', '=', False),
                            ('type.payable', '=', False),
                            ('reconcile', '=', False),
                            ('party_required', '=', False)]),
                    ]:
                accounts[key], = Account.search(domain + [
                        ('company', '=', company.id),
                        ('closed', '!=', True),
                        ], limit=1)
            tenant, payer = Party.create([
                    {'name': "Mieter 1", 'addresses': [('create', [{}])]},
                    {'name': "Jobcenter", 'addresses': [('create', [{}])]},
                    ])
            prop, = BaseObject.create([{
                        'name': "Musterstraße 1-4", 'type': 'property',
                        'sequence': 10, 'company': company.id,
                        'start_date': datetime.date(2025, 1, 1)}])
            contract, = Contract.create([{
                        'company': company.id,
                        'property': prop.id,
                        'c_type': ModelData.get_id(
                            'real_estate', 'contract_rental_agreement_type'),
                        'type_of_use': 'residential',
                        'currency': company.currency.id,
                        'start_date': datetime.date(2025, 1, 1),
                        'sequence': 1001,
                        'contract_number': '1-10-1001',
                        'contractual_partner': tenant.id,
                        'parties': [('create', [{
                                        'party': tenant.id,
                                        'role': ModelData.get_id(
                                            'real_estate',
                                            'contract_party_role_main_tenant'),
                                        'valid_from': datetime.date(
                                            2025, 1, 1),
                                        }])],
                        }])

            journal, = Journal.search([('code', '=', 'REV')])
            invoices = []
            for month, amount in [(2, '800.00'), (1, '800.00'),
                    (3, '750.00')]:
                invoice = Invoice(type='out', party=tenant, journal=journal,
                    invoice_address=tenant.addresses[0], company=company,
                    currency=company.currency,
                    account=accounts['receivable'], contract=contract,
                    invoice_date=datetime.date(2025, month, 1))
                invoice.lines = [{
                        'type': 'line', 'account': accounts['revenue'],
                        'quantity': 1, 'unit_price': Decimal(amount),
                        'description': "Miete"}]
                invoice.save()
                invoices.append(invoice)
            Invoice.post(invoices)
            february, january, march = invoices

            remittance, = Information.search([
                    ('name', '=', 'camt_remittance_information')])
            Rule.create([{
                        'name': "Miete Vertragsnummer",
                        'company': company.id,
                        'amount_low': Decimal('0.01'),
                        'information_rules': [('create', [{
                                        'key': remittance.id,
                                        'char': (r'(?P<contract>\b[0-9A-Za-z]+'
                                            r'-\d+-\d+\b)'),
                                        }])],
                        'lines': [('create', [{'amount': 'pending'}])],
                        }])
            sta, = Journal.search([('code', '=', 'STA')])
            statement_journal, = StatementJournal.create([{
                        'name': "Girokonto", 'journal': sta.id,
                        'account': accounts['cash'].id,
                        'currency': company.currency.id,
                        'company': company.id,
                        'validation': 'number_of_lines',
                        }])

            def origin(amount, text, party=None):
                return {
                    'date': datetime.date(2025, 3, 3),
                    'amount': Decimal(amount),
                    'party': party.id if party else None,
                    'information': {'camt_remittance_information': text},
                    }

            def statement_of(name, origins):
                statement, = Statement.create([{
                            'name': name, 'journal': statement_journal.id,
                            'company': company.id,
                            'date': datetime.date(2025, 3, 31),
                            'number_of_lines': len(origins),
                            'origins': [('create', origins)],
                            }])
                Statement.apply_rules([statement])
                statement = Statement(statement.id)
                return {o.information['camt_remittance_information']: o.lines
                    for o in statement.origins}, statement

            lines, statement = statement_of("2025-03", [
                    # ZV1 / ZV3: oldest invoice with the amount
                    origin('800.00', "Miete 03/2025 1-10-1001", tenant),
                    # ZV2: paid by another party
                    origin('750.00', "Miete 1-10-1001", payer),
                    # no invoice with this amount: party only
                    origin('123.45', "Nachzahlung 1-10-1001", tenant),
                    ])
            line, = lines["Miete 03/2025 1-10-1001"]
            self.assertEqual(line.party, tenant)
            self.assertEqual(line.related_to, january)
            self.assertEqual(line.account, accounts['receivable'])
            self.assertNotIn("Jobcenter", line.description or '')

            line, = lines["Miete 1-10-1001"]
            self.assertEqual(line.party, tenant)
            self.assertEqual(line.related_to, march)
            self.assertIn("Jobcenter", line.description)

            line, = lines["Nachzahlung 1-10-1001"]
            self.assertEqual(line.party, tenant)
            self.assertIsNone(line.related_to)
            self.assertEqual(line.account, accounts['receivable'])

            # posting the statement reconciles the related invoices (the
            # state 'paid' follows from Invoice.process in the queue)
            Statement.validate_statement([statement])
            Statement.post([statement])
            for invoice, paid in [
                    (january, True), (march, True), (february, False)]:
                invoice = Invoice(invoice.id)
                self.assertEqual(bool(invoice.reconciled), paid,
                    msg=invoice.invoice_date)
                self.assertEqual(invoice.amount_to_pay == 0, paid)

            # ZV4: unknown contract number - the rule does not match
            lines, _ = statement_of("2025-03b", [
                    origin('800.00', "Miete 1-10-9999", tenant)])
            self.assertEqual(lines["Miete 1-10-9999"], ())
