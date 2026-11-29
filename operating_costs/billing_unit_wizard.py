# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
'Billing Unit Wizards'
from trytond.model import ModelView, fields
from trytond.model.exceptions import ValidationError
from trytond.i18n import gettext
from trytond.pool import Pool
from trytond.transaction import Transaction
from trytond.pyson import Eval, PYSONEncoder
from trytond.wizard import (
    Button, StateAction, StateTransition, StateView, Wizard)
from trytond.transaction import check_access, without_check_access

import datetime
import calendar
from decimal import Decimal


#**********************************************************************
class BillingUnitStart(ModelView):
    'Billing Unit - Start'
    __name__ = 'real_estate.billing_unit.start'

    date = fields.Date('to Date', required=True)
    company = fields.Many2One('company.company', 'Company', required=True)
    invoice_date = fields.Date('Invoice Date', required=True)
    invoice_date_in_past = fields.Boolean('Invoice Date in Past', readonly=True)
    invoice_state = fields.Selection([
        ('draft', 'Draft'),
        ('posted', 'Posted'),
        ], 'Invoice State')
    payment_term = fields.Many2One(
        'account.invoice.payment_term', 'Payment Term',
        help="Payment term written to all invoices created by this billing "
             "run — it determines the invoice due date. Defaults to the "
             "operating cost billing payment term from the account "
             "configuration.")
    execute_in_queue = fields.Boolean('Execute in queue',
        help="If checked, billing will be processed in the background queue.")
    propertys = fields.Many2Many(
        'real_estate.base_object', None, None, 'Filter Properties',
        domain=[
            ('company', '=', Eval('company', -1)),
            ('type', '=', 'property'),
        ],
    )
    billing_units = fields.Many2Many(
        'real_estate.billing_unit', None, None, 'Filter Billing Units',
        help="Optional: restrict billing to these billing units. "
             "With collective billing active, all billing units of the "
             "same property and start date are always processed together.",
        domain=[('company', '=', Eval('company', -1))],
    )

    @fields.depends('date', 'invoice_date')
    def on_change_date(self):
        today = Pool().get('ir.date').today()
        if self.date and self.date < today:
            self.invoice_date = self.date.replace(day=1)
        self.invoice_date_in_past = self._check_past(self.invoice_date)

    @fields.depends('invoice_date')
    def on_change_invoice_date(self):
        self.invoice_date_in_past = self._check_past(self.invoice_date)

    @staticmethod
    def _check_past(invoice_date):
        if not invoice_date:
            return False
        return invoice_date < Pool().get('ir.date').today()

    @staticmethod
    def default_date():
        Date = Pool().get('ir.date')
        today = Date.today()
        last_day = calendar.monthrange(today.year, today.month)[1]
        return datetime.date(today.year, today.month, last_day)

    @staticmethod
    def default_company():
        user = Pool().get('res.user')(Transaction().user)
        return user.company.id if user.company else None

    @staticmethod
    def default_invoice_date():
        return Pool().get('ir.date').today()

    @staticmethod
    def default_invoice_state():
        return 'draft'

    @staticmethod
    def default_payment_term():
        user = Pool().get('res.user')(Transaction().user)
        re_accounting = user.company.re_accounting if user.company else None
        return (re_accounting.re_payment_term_billing.id
            if re_accounting and re_accounting.re_payment_term_billing
            else None)

    @staticmethod
    def default_invoice_date_in_past():
        return False

    @staticmethod
    def default_execute_in_queue():
        return True

    @classmethod
    def default_propertys(cls):
        context = Transaction().context
        active_id = context.get('active_id')
        active_model = context.get('active_model')
        if active_id and active_model == 'real_estate.base_object':
            return [active_id]
        return []

    @classmethod
    def default_billing_units(cls):
        context = Transaction().context
        active_id = context.get('active_id')
        active_model = context.get('active_model')
        if active_id and active_model == 'real_estate.billing_unit':
            return [active_id]
        return []


#**********************************************************************
class BillingUnitConfirm(ModelView):
    'Billing Unit - Confirm'
    __name__ = 'real_estate.billing_unit.confirm'

    billing_units_count = fields.Integer('Matching Billing Units', readonly=True)
    date = fields.Date('Up to Date', readonly=True)
    invoice_state = fields.Char('Invoice State', readonly=True)
    payment_term = fields.Many2One(
        'account.invoice.payment_term', 'Payment Term', readonly=True)
    execute_in_queue = fields.Boolean('Execute in Queue', readonly=True)
    n_properties = fields.Integer('Properties Filter', readonly=True)
    n_billing_units = fields.Integer('Billing Units Filter', readonly=True)


#**********************************************************************
class BillingUnitResult(ModelView):
    'Billing Unit - Result'
    __name__ = 'real_estate.billing_unit.result'

    billing_units_count = fields.Integer('Billing Units', readonly=True)
    mode = fields.Char('Mode', readonly=True)
    message = fields.Text('Details', readonly=True)


#**********************************************************************
class BillingUnitWizard(Wizard):
    'Billing Unit Wizard'
    __name__ = 'real_estate.billing_unit.wizard'

    start = StateView('real_estate.billing_unit.start',
        'real_estate.billing_unit_start_view_form', [
            Button('Cancel', 'end', 'tryton-cancel'),
            Button('OK', 'confirm', 'tryton-ok', True),
        ])
    confirm = StateView('real_estate.billing_unit.confirm',
        'real_estate.billing_unit_confirm_view_form', [
            Button('Cancel', 'end', 'tryton-cancel'),
            Button('Process', 'do_billing', 'tryton-ok', True),
        ])
    do_billing = StateTransition()
    result = StateView('real_estate.billing_unit.result',
        'real_estate.billing_unit_result_view_form', [
            Button('Close', 'end', 'tryton-ok', True),
        ])

    def _get_billing_unit_ids(self):
        """Return explicit BU id set from start.billing_units, or None if not set."""
        if self.start.billing_units:
            return {bu.id for bu in self.start.billing_units}
        return None

    def _resolve_property_ids(self, bu_id_filter):
        """Resolve property IDs from explicit BU filter or domain search."""
        pool = Pool()
        BillingUnit = pool.get('real_estate.billing_unit')

        if bu_id_filter is not None:
            units = BillingUnit.browse(list(bu_id_filter))
        else:
            domain = [('state', '=', 'ready_for_billing')]
            if self.start.propertys:
                domain.append(('property', 'in',
                    [p.id for p in self.start.propertys]))
            if self.start.date:
                domain.append(('start_date', '<=', self.start.date))
            units = BillingUnit.search(domain)

        prop_ids = list({bu.property.id for bu in units if bu.property})
        return prop_ids, len(units)

    def default_confirm(self, fields):
        invoice_labels = {'draft': 'Draft', 'posted': 'Posted'}
        bu_id_filter = self._get_billing_unit_ids()
        prop_ids, count = self._resolve_property_ids(bu_id_filter)
        return {
            'billing_units_count': count,
            'date': self.start.date,
            'invoice_state': invoice_labels.get(
                self.start.invoice_state or 'draft',
                self.start.invoice_state or 'draft'),
            'payment_term': (self.start.payment_term.id
                if self.start.payment_term else None),
            'execute_in_queue': self.start.execute_in_queue,
            'n_properties': len(self.start.propertys) if self.start.propertys else 0,
            'n_billing_units': len(self.start.billing_units) if self.start.billing_units else 0,
        }

    @without_check_access
    def transition_do_billing(self):
        pool = Pool()
        BaseObject = pool.get('real_estate.base_object')
        with check_access():
            bu_id_filter = self._get_billing_unit_ids()
            prop_ids, count = self._resolve_property_ids(bu_id_filter)

            skipped = 0
            if prop_ids:
                skipped = BaseObject.call_billing(
                    prop_ids,
                    list(bu_id_filter) if bu_id_filter is not None else None,
                    self.start.execute_in_queue,
                    self.start.invoice_state or 'draft',
                    self.start.invoice_date,
                    self.start.payment_term.id if self.start.payment_term else None) or 0

            self.result.billing_units_count = count
            date = (self.start.date.strftime('%d.%m.%Y')
                if self.start.date else '-')
            if count == 0:
                self.result.mode = gettext('real_estate.msg_queue_mode_none')
                self.result.message = gettext(
                    'real_estate.msg_billing_run_none', date=date)
            elif self.start.execute_in_queue:
                self.result.mode = gettext('real_estate.msg_queue_mode_queued')
                lines = []
                if len(prop_ids) - skipped:
                    lines.append(gettext(
                            'real_estate.msg_billing_run_queued', count=count,
                            properties=len(prop_ids) - skipped))
                if skipped:
                    lines.append(gettext(
                            'real_estate.msg_billing_run_skipped',
                            count=skipped))
                lines.append(gettext('real_estate.msg_billing_run_hint'))
                self.result.message = '\n'.join(lines)
            else:
                self.result.mode = gettext(
                    'real_estate.msg_queue_mode_completed')
                self.result.message = gettext(
                    'real_estate.msg_billing_run_done', count=count)
        return 'result'

    def default_result(self, fields):
        return {
            'billing_units_count': self.result.billing_units_count,
            'mode': self.result.mode,
            'message': self.result.message,
        }


#**********************************************************************
class CancelBillingStart(ModelView):
    'Cancel Billing - Start'
    __name__ = 'real_estate.cancel_billing.start'

    company = fields.Many2One('company.company', 'Company', required=True)
    property = fields.Many2One('real_estate.base_object', 'Property',
        domain=[
            ('type', '=', 'property'),
            ('company', '=', Eval('company', -1)),
        ])
    billing_run_id = fields.Selection('get_billing_run_ids', 'Billing Run ID',
        required=True,
        help="Only billing run IDs of billed billing units matching "
             "Company/Property above are shown. All billed billing units "
             "with this billing run ID will be cancelled.")
    invoice_date = fields.Date('Invoice Date', required=True,
        help="Reference date for this cancellation, recorded in the "
             "billing unit log. The date of the reversal accounting "
             "move itself is determined automatically by the "
             "accounting module.")

    @fields.depends('company', 'property')
    def get_billing_run_ids(self):
        pool = Pool()
        BillingUnit = pool.get('real_estate.billing_unit')
        domain = [('state', '=', 'billed'), ('billing_run_id', '!=', None)]
        if self.company:
            domain.append(('company', '=', self.company.id))
        if self.property:
            domain.append(('property', '=', self.property.id))
        units = BillingUnit.search(domain)
        run_ids = sorted({u.billing_run_id for u in units if u.billing_run_id})
        return [(run_id, run_id) for run_id in run_ids]

    @staticmethod
    def default_invoice_date():
        return Pool().get('ir.date').today()

    @classmethod
    def default_company(cls):
        pool = Pool()
        context = Transaction().context
        active_id = context.get('active_id')
        active_model = context.get('active_model')
        if active_id and active_model == 'real_estate.base_object':
            prop = pool.get('real_estate.base_object')(active_id)
            return prop.company.id if prop.company else None
        if active_id and active_model == 'real_estate.billing_unit':
            billing_unit = pool.get('real_estate.billing_unit')(active_id)
            return billing_unit.company.id if billing_unit.company else None
        user = pool.get('res.user')(Transaction().user)
        return user.company.id if user.company else None

    @classmethod
    def default_property(cls):
        pool = Pool()
        context = Transaction().context
        active_id = context.get('active_id')
        active_model = context.get('active_model')
        if active_id and active_model == 'real_estate.base_object':
            return active_id
        if active_id and active_model == 'real_estate.billing_unit':
            billing_unit = pool.get('real_estate.billing_unit')(active_id)
            return billing_unit.property.id if billing_unit.property else None
        return None


#**********************************************************************
class CancelBillingWizard(Wizard):
    'Cancel Billing Wizard'
    __name__ = 'real_estate.cancel_billing.wizard'

    start = StateView('real_estate.cancel_billing.start',
        'real_estate.cancel_billing_start_view_form', [
            Button('Cancel', 'end', 'tryton-cancel'),
            Button('OK', 'do_cancel', 'tryton-ok', True),
        ])
    do_cancel = StateTransition()

    def transition_do_cancel(self):
        pool = Pool()
        BillingUnit = pool.get('real_estate.billing_unit')

        units = BillingUnit.search([
            ('billing_run_id', '=', self.start.billing_run_id),
            ('state', '=', 'billed'),
        ])
        if not units:
            raise ValidationError(gettext(
                'real_estate.msg_cancel_billing_no_units_found',
                billing_run_id=self.start.billing_run_id))

        BillingUnit.cancel_units(units, invoice_date=self.start.invoice_date)
        for unit in units:
            unit.add_log('cancel_billing_wizard',
                f'Billing cancelled via wizard (billing_run_id='
                f'{self.start.billing_run_id}). Reference invoice date: '
                f'{self.start.invoice_date}.')

        return 'end'


#**********************************************************************
class ReconcileAdvancePaymentsStart(ModelView):
    """Reconcile Advance Payments - Start

    A standalone, manually triggered action: it looks up the settlement
    invoice(s) of already-billed billing units and their original
    advance-payment postings (from real_estate.billing_unit.moves and
    BillingUnit.cash_flow_lines) and reconciles the matching open items.
    Deliberately not automated on Invoice.post() - the settlement invoice
    may be posted long after billing() runs, and this keeps the
    reconciliation an explicit, reviewable step."""
    __name__ = 'real_estate.reconcile_advance_payments.start'

    company = fields.Many2One('company.company', 'Company', required=True)
    property = fields.Many2One('real_estate.base_object', 'Property',
        domain=[
            ('type', '=', 'property'),
            ('company', '=', Eval('company', -1)),
        ])
    billing_run_id = fields.Selection('get_billing_run_ids', 'Billing Run ID',
        required=True,
        help="Only billing run IDs of billed billing units matching "
             "Company/Property above are shown. The advance payments "
             "dissolved by these billing units' settlement invoices will "
             "be reconciled against their original open items - the "
             "settlement invoice itself must already be posted.")

    @fields.depends('company', 'property')
    def get_billing_run_ids(self):
        pool = Pool()
        BillingUnit = pool.get('real_estate.billing_unit')
        domain = [('state', '=', 'billed'), ('billing_run_id', '!=', None)]
        if self.company:
            domain.append(('company', '=', self.company.id))
        if self.property:
            domain.append(('property', '=', self.property.id))
        units = BillingUnit.search(domain)
        run_ids = sorted({u.billing_run_id for u in units if u.billing_run_id})
        return [(run_id, run_id) for run_id in run_ids]

    @classmethod
    def default_company(cls):
        pool = Pool()
        context = Transaction().context
        active_id = context.get('active_id')
        active_model = context.get('active_model')
        if active_id and active_model == 'real_estate.base_object':
            prop = pool.get('real_estate.base_object')(active_id)
            return prop.company.id if prop.company else None
        if active_id and active_model == 'real_estate.billing_unit':
            billing_unit = pool.get('real_estate.billing_unit')(active_id)
            return billing_unit.company.id if billing_unit.company else None
        user = pool.get('res.user')(Transaction().user)
        return user.company.id if user.company else None

    @classmethod
    def default_property(cls):
        pool = Pool()
        context = Transaction().context
        active_id = context.get('active_id')
        active_model = context.get('active_model')
        if active_id and active_model == 'real_estate.base_object':
            return active_id
        if active_id and active_model == 'real_estate.billing_unit':
            billing_unit = pool.get('real_estate.billing_unit')(active_id)
            return billing_unit.property.id if billing_unit.property else None
        return None


#**********************************************************************
class ReconcileAdvancePaymentsResult(ModelView):
    'Reconcile Advance Payments - Result'
    __name__ = 'real_estate.reconcile_advance_payments.result'

    reconciled_count = fields.Integer('Reconciled Groups', readonly=True)
    skipped_count = fields.Integer('Skipped', readonly=True)
    message = fields.Text('Details', readonly=True)


#**********************************************************************
class ReconcileAdvancePaymentsWizard(Wizard):
    'Reconcile Advance Payments Wizard'
    __name__ = 'real_estate.reconcile_advance_payments.wizard'

    start = StateView('real_estate.reconcile_advance_payments.start',
        'real_estate.reconcile_advance_payments_start_view_form', [
            Button('Cancel', 'end', 'tryton-cancel'),
            Button('OK', 'do_reconcile', 'tryton-ok', True),
        ])
    do_reconcile = StateTransition()
    result = StateView('real_estate.reconcile_advance_payments.result',
        'real_estate.reconcile_advance_payments_result_view_form', [
            Button('Close', 'end', 'tryton-ok', True),
        ])

    @staticmethod
    def _cash_flow_lines_by_co(billing_unit):
        by_co = {}
        for line in billing_unit.cash_flow_lines:
            if line.contract:
                key = (line.contract.id,
                    line.base_object.id if line.base_object else None)
                by_co.setdefault(key, []).append(line)
        return by_co

    def transition_do_reconcile(self):
        pool = Pool()
        BillingUnit = pool.get('real_estate.billing_unit')
        SettlementResult = pool.get('real_estate.settlement_result')
        BillingUnitMoves = pool.get('real_estate.billing_unit.moves')
        MoveLine = pool.get('account.move.line')

        units = BillingUnit.search([
            ('billing_run_id', '=', self.start.billing_run_id),
            ('state', '=', 'billed'),
        ])
        if not units:
            raise ValidationError(gettext(
                'real_estate.msg_reconcile_advance_payments_no_units_found',
                billing_run_id=self.start.billing_run_id))

        reconciled = 0
        skipped = []
        for billing_unit in units:
            cash_flow_by_co = self._cash_flow_lines_by_co(billing_unit)

            results = SettlementResult.search([
                ('billing_unit', '=', billing_unit.id),
                ('state', '=', 'billed'),
                ('invoice', '!=', None),
            ])
            for result in results:
                invoice = result.invoice
                if invoice.state not in ('posted', 'paid'):
                    skipped.append(
                        f'{billing_unit.name}/{result.name}: invoice '
                        f'{invoice.rec_name} is not posted yet '
                        f'(state={invoice.state}) - post it first.')
                    continue

                moves = BillingUnitMoves.search([
                    ('settlement_result', '=', result.id),
                    ('moves_advanced_payment', '!=', None),
                ])
                if not moves:
                    continue

                key = (result.contract.id if result.contract else None,
                    result.base_object.id if result.base_object else None)
                source_lines = cash_flow_by_co.get(key, [])
                if not source_lines:
                    skipped.append(
                        f'{billing_unit.name}/{result.name}: no matching '
                        f'advance payment postings found to reconcile.')
                    continue

                for move in moves:
                    adv_line = move.moves_advanced_payment
                    new_lines = MoveLine.search([
                        ('origin', '=', str(adv_line)),
                    ])
                    if not new_lines:
                        continue
                    group = list(new_lines)
                    for cash_flow in source_lines:
                        if not cash_flow.invoice_line:
                            continue
                        group.extend(MoveLine.search([
                            ('origin', '=', str(cash_flow.invoice_line)),
                            ('reconciliation', '=', None),
                        ]))
                    group = [l for l in group if not l.reconciliation]
                    if len(group) < 2:
                        continue
                    if sum(l.debit - l.credit for l in group) != Decimal(0):
                        skipped.append(
                            f'{billing_unit.name}/{result.name}: open '
                            f'items do not balance to zero - skipped, '
                            f'please check manually.')
                        continue
                    MoveLine.reconcile(group)
                    reconciled += 1

            billing_unit.add_log('reconcile_advance_payments_wizard',
                f'Advance payment reconciliation run (billing_run_id='
                f'{self.start.billing_run_id}).')

        self.result.reconciled_count = reconciled
        self.result.skipped_count = len(skipped)
        self.result.message = (
            '\n'.join(skipped) if skipped
            else 'All matched advance payments were reconciled.')
        return 'result'

    def default_result(self, fields):
        return {
            'reconciled_count': self.result.reconciled_count,
            'skipped_count': self.result.skipped_count,
            'message': self.result.message,
        }


#**********************************************************************
class OpenContractSettlementUnits(Wizard):
    "Open the Operating Cost Settlement Units of a Contract"
    __name__ = 'real_estate.contract.open_settlement_units'

    start_state = 'open_'
    open_ = StateAction('real_estate.act_contract_settlement_unit_relate')

    def do_open_(self, action):
        Contract = Pool().get('real_estate.contract')
        ids = []
        for contract in self.records:
            ids.extend(su.id for su in
                Contract.get_settlement_units_all_periods(contract)
                if su.id not in ids)
        action['pyson_domain'] = PYSONEncoder().encode([('id', 'in', ids)])
        return action, {}
