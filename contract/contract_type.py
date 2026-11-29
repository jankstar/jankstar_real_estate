# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
'Contract Type and Term Type'
from trytond.model import (sequence_ordered,
    DeactivableMixin, ModelSQL, ModelView, fields, Unique)
from trytond.model.exceptions import ValidationError
from trytond.i18n import gettext
from trytond.pool import Pool, PoolMeta
from trytond.pyson import Eval, If
from trytond import backend
from trytond.modules.product import price_digits

from ..base import base_object
import logging

logger = logging.getLogger(__name__)

# Rent adjustment procedures - shared by term type (allowed/default
# procedures), contract term (agreed procedures) and the adjustment wizard
ADJUSTMENT_PROCEDURES = [
    ('graduated_rent', 'Graduated Rent'),
    ('index_rent', 'Index Rent'),
    ('comparative_rent', 'Comparative Rent'),
    ('modernisation', 'Modernisation'),
    ('operation_costs_billing', 'Operation Costs Billing'),
    ('operation_costs_plan', 'Operation Costs Plan'),
    ('free_adjustment', 'Free Adjustment'),
    ]
# Procedures adjusting the rent itself - only for terms without operating
# cost processing
RENT_ADJUSTMENT_PROCEDURES = {
    'graduated_rent', 'index_rent', 'comparative_rent', 'modernisation'}
# Procedures that require a rental unit whose use class allows them (no
# use class: not allowed) - the comparative rent applies to apartments only
USE_CLASS_BOUND_PROCEDURES = {'comparative_rent'}
# Procedures adjusting operating cost advances/flat rates - only for terms
# with operating cost processing
OC_ADJUSTMENT_PROCEDURES = {'operation_costs_billing', 'operation_costs_plan'}
# Procedures processed by the adjustment run with an agreement (rent
# adjustment) per term: declaration, receipt and execution of adjustments
RUN_AGREEMENT_PROCEDURES = ['index_rent', 'comparative_rent', 'modernisation']
# Increases not counted for the waiting period and the cap of the
# comparative rent (§ 558 para. 1 sentence 3, para. 3 BGB)
CAP_EXCLUDED_PROCEDURES = {'modernisation', 'operation_costs_billing',
    'operation_costs_plan'}



#**********************************************************************
class ContractTypeTax(ModelSQL):
    __name__ = 'real_estate.contract.type.tax'

    c_type = fields.Many2One(
        'real_estate.contract.type', "Contract Type",
        ondelete='RESTRICT', required=True)

    tax = fields.Many2One('account.tax', 'Tax', ondelete='RESTRICT',
            required=True)

    @classmethod
    def __setup__(cls):
        super().__setup__()
        t = cls.__table__()
        cls._sql_constraints += [
            ('contracterm_type_tax_unique', Unique(t, t.c_type, t.tax),
                'real_estate.msg_contracterm_type_tax_unique'),
            ]

    @classmethod
    def __register__(cls, module):
        backend.TableHandler.table_rename(
            'contrac_type_tax', cls._table)
        super().__register__(module)


#**********************************************************************
class ContractTermTypeCType(ModelSQL):
    "Contract Term Type - Contract Type"
    __name__ = 'real_estate.contract.term.type-contract.type'

    term_type = fields.Many2One(
        'real_estate.contract.term.type', "Term Type",
        ondelete='CASCADE', required=True)

    c_type = fields.Many2One(
        'real_estate.contract.type', "Contract Type",
        ondelete='CASCADE', required=True)

    @classmethod
    def __setup__(cls):
        super().__setup__()
        t = cls.__table__()
        cls._sql_constraints += [
            ('term_type_c_type_unique', Unique(t, t.term_type, t.c_type),
                'real_estate.msg_contract_term_type_c_type_unique'),
            ]


#**********************************************************************
class UseClass(metaclass=PoolMeta):
    __name__ = 'real_estate.use_class'

    adjustment_procedures = fields.MultiSelection(
        ADJUSTMENT_PROCEDURES, "Allowed Adjustment Procedures", sort=False,
        help="Rent adjustment procedures allowed for terms of contract items "
             "with rental units of this use class (in addition to the "
             "contract type and the term type) - e.g. the comparative rent "
             "(rent survey) only for apartments.")

    @classmethod
    def allows(cls, objects, procedure):
        """The procedure is allowed for the rental units: at least one of
        their use classes allows it - without any use class only the
        procedures not bound to apartments (comparative rent)"""
        classes = {o.use_class for o in objects if o.use_class}
        if not classes:
            return procedure not in USE_CLASS_BOUND_PROCEDURES
        return any(procedure in (c.adjustment_procedures or [])
            for c in classes)


#**********************************************************************
class ContractType(DeactivableMixin, base_object.re_sequence_ordered(), ModelSQL, ModelView):
    __name__ = 'real_estate.contract.type'

    re_accounting = fields.Many2One('real_estate.re_accounting',
        'Real Estate Accounting', required=True)

    name = fields.Char("Name", required=True, translate=True)
    types_of_use = fields.MultiSelection(
            'get_term_types_of_use', "Types",
            help="The type of object which can use this contract type.")

    adjustment_procedures = fields.MultiSelection(
        ADJUSTMENT_PROCEDURES, "Allowed Adjustment Procedures", sort=False,
        help="Rent adjustment procedures allowed for contracts of this type. "
             "A rent adjustment is only possible for a term if both the "
             "contract type and the term type allow its procedure.")

    invoice_type = fields.Selection('get_invoice_types',
                                    "Invoice Type", required=True,)

    account = fields.Many2One('account.account', 'Party Account',
        domain=[
            If(Eval('invoice_type') == 'out',
                ('type.receivable', '=', True),
                ('type.payable', '=', True)),
            ('closed', '!=', True),
            ('party_required', '=', True),
            ],
        help="Party account for invoice headers. "
             "Overrides the party's default receivable/payable account.")

    taxes = fields.Many2Many('real_estate.contract.type.tax',
        'c_type', 'tax', 'Default Term Taxes',
        order=[('tax.sequence', 'ASC'), ('tax.id', 'ASC')],
        domain=[('parent', '=', None),
                ['OR',
                    ('group', '=', None),
                    ('group.kind', 'in',
                       If(Eval('invoice_type') == 'out',
                           ['sale', 'both'],
                           ['purchase', 'both']))
                ],
            ],
        )

    account_journal = fields.Many2One('account.journal', 'Journal',
        domain=[('type', 'in', ('revenue', 'expense'))],
        required=True)

    account_billing_unit = fields.Many2One('account.account',
        'Settlement Income/Reduction Account',
        domain=[
            ('closed', '!=', True),
            ('company', '=', Eval('context', {}).get('company', -1)),
            ],
        help="Account for income (surcharge) or cost reduction (refund) "
             "resulting from the operating cost settlement.")

    oc_mark = fields.Char("OC Mark", translate=True,
        help="Label used in operating cost settlement invoice descriptions, "
             "e.g. 'Betriebskostenabrechnung 2025'.")

    prefix = fields.Char("Prefix", required=True)

    start_number = fields.Integer("Start Number", help='start contract number', required=True)

    step_item = fields.Integer("Step Item", help='step for item sequence', required=True)
    step_term = fields.Integer("Step Term", help='step for term sequence', required=True)

    mark = fields.Char("Mark", translate=True,
        help='Periodic posting Mark')

    occupancy = fields.Boolean("Occupancy",
        help='If set, only one active contract per object is allowed at a time.')

    main_tenant_role = fields.Many2One(
        'real_estate.contract.party.role', "Main Tenant Role",
        help="Role used to mark a contract's own contractual partner as "
             "the main tenant in the party assignment list, including the "
             "new partner assigned by the 'Change Partner' function.")

    secondary_tenant_role = fields.Many2One(
        'real_estate.contract.party.role', "Secondary Tenant Role",
        help="Role assigned to the previous contractual partner when "
             "using 'Change Partner' on a contract of this type - their "
             "'Main Tenant Role' assignment is ended and this role is "
             "assigned instead, both as of the change date.")

    @classmethod
    def default_step_item(cls):
        return 10

    @classmethod
    def default_step_term(cls):
        return 10

    @classmethod
    def get_term_types_of_use(cls):
        pool = Pool()
        BaseObject = pool.get('real_estate.base_object')
        return BaseObject.fields_get(['type_of_use'])['type_of_use']['selection']

    @classmethod
    def get_invoice_types(cls):
        pool = Pool()
        AccountInvoice = pool.get('account.invoice')
        return AccountInvoice.fields_get(['type'])['type']['selection']


#**********************************************************************
class ContractTermType(DeactivableMixin, base_object.re_sequence_ordered(), ModelSQL, ModelView):
    __name__ = 'real_estate.contract.term.type'
    __rec_name__ = 'compute_name'

    re_accounting = fields.Many2One('real_estate.re_accounting',
        'Real Estate Accounting', required=True)

    c_type = fields.Many2Many(
        'real_estate.contract.term.type-contract.type', 'term_type', 'c_type',
        'Contract Types',
        help="Optional - restricts this term type to specific contract "
             "types. Leave empty to keep it available for any contract "
             "type matching Types/Real Estate Accounting.")

    name = fields.Char("Name", required=True, translate=True)
    types_of_use = fields.MultiSelection(
            'get_term_types_of_use', "Types",
            help="The type of object which can use this contract term type.")

    m_type = fields.Many2One('real_estate.measurement.type', "Measurement Type",
        )

    info_m_type = fields.Many2One(
        'real_estate.measurement.type', "Informative Measurement Type",
        ondelete='RESTRICT',
        help="Optional - only used to back-calculate and display a value "
             "per measurement unit (e.g. price per m²) on the term. Has no "
             "effect on quantity or the booked amount.")

    default_quantity = fields.Float('Default Quantity', digits=price_digits,)

    account = fields.Many2One('account.account', 'Account',
        domain=['OR',
                ('type.revenue', '=', True),
                ('type.expense', '=', True),
                ('type.debt', '=', True),
                ('type.deposit', '=', True),
                ])

    oc_processing = fields.Selection([
            ('none', 'None'),
            ('advance_with_settlement', 'Advance payment with settlement'),
            ('flat_rate', 'Flat rate'),
            ], "Operating Cost Processing", sort=False, required=True,
        help=(
            "None: this term type is not available for operating cost "
            "settlement (cannot be selected as a Billing Unit term type).\n"
            "Advance payment with settlement: tenant payments are advance "
            "payments; the settlement reconciles them against actual costs "
            "(surcharge or refund).\n"
            "Flat rate: tenant payments are final, there is no "
            "reconciliation with the tenant. Actual costs are booked like "
            "a vacancy allocation, borne by the owner."
        ))

    amount_sign = fields.Selection([
            ('any', "Any"),
            ('positive', "Positive Only"),
            ('negative', "Negative Only"),
            ], "Amount Sign", sort=False, required=True,
        help="Sign of the net amount (quantity × unit price) of the terms "
             "of this type, checked when a term is saved:\n"
             "Any: positive and negative amounts are allowed.\n"
             "Positive only: the amount must not be negative (e.g. rent, "
             "advance payments, deposit).\n"
             "Negative only: the amount must not be positive (e.g. rent "
             "reduction).\n"
             "An amount of 0 is always allowed.")

    separate_move = fields.Boolean("Separate Move",
        help="Post terms of this type in periodic postings as a separate "
             "move (own invoice per contract and posting date) instead of "
             "together with the other terms of the contract.")
    move_description = fields.Char("Move Description", translate=True,
        states={'invisible': ~Eval('separate_move', False)},
        help="Description of the separate move - empty = default "
             "description of the contract type.")

    rhythm = fields.Integer("Rhythm (count)",)

    adjustment_procedures = fields.MultiSelection(
        ADJUSTMENT_PROCEDURES, "Allowed Adjustment Procedures", sort=False,
        help="Rent adjustment procedures allowed for contract terms of this "
             "type. Empty = terms of this type cannot be adjusted (e.g. "
             "deposit).")

    rhythm_type = fields.Selection([
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('annually', 'Annually'),
        ('one_time', 'One Time '),
        ], "Rhythm Type",
        sort=False,
        required=True,
        help="Defines the frequency of the term. 30 days for monthly, 90 days for quarterly, 365 days for annually."
    )

    rhythm_start = fields.Selection([
        (None, 'first day of month'),
        ('term_start', 'Day of term valid from date'),
        ('15th_month', '15th day of month'),
        ('month_end', 'last day of month'),
        ], "Rhythm Start",
        sort=False,
    )

    compute_name = fields.Function(fields.Char("Description"),
                                    'on_change_with_compute_name',
                                    searcher='compute_name_search'
                                    )

    @classmethod
    def default_rhythm(cls):
        return 1

    @classmethod
    def default_rhythm_type(cls):
        return 'monthly'

    @classmethod
    def default_oc_processing(cls):
        return 'advance_with_settlement'

    @classmethod
    def default_amount_sign(cls):
        return 'any'

    @classmethod
    def default_adjustment_procedures(cls):
        return []

    @classmethod
    def default_separate_move(cls):
        return False

    @classmethod
    def validate_fields(cls, term_types, field_names):
        super().validate_fields(term_types, field_names)
        if field_names & {
                'adjustment_procedures', 'oc_processing', 'rhythm_type'}:
            cls._check_adjustment_procedures(term_types)

    @classmethod
    def _check_adjustment_procedures(cls, term_types):
        labels = dict(cls.fields_get(
            ['adjustment_procedures'])['adjustment_procedures']['selection'])

        def names(procedures):
            return ', '.join(labels.get(p, p) for p in sorted(procedures))

        for term_type in term_types:
            allowed = set(term_type.adjustment_procedures or [])
            if allowed and term_type.rhythm_type == 'one_time':
                raise ValidationError(gettext(
                    'real_estate.msg_term_type_procedures_one_time',
                    term_type=term_type.rec_name))
            if term_type.oc_processing == 'none':
                wrong = allowed & OC_ADJUSTMENT_PROCEDURES
                message = 'real_estate.msg_term_type_procedures_need_oc'
            else:
                wrong = allowed & RENT_ADJUSTMENT_PROCEDURES
                message = 'real_estate.msg_term_type_procedures_without_oc'
            if wrong:
                raise ValidationError(gettext(message,
                        term_type=term_type.rec_name,
                        procedures=names(wrong)))

    @classmethod
    def get_term_types_of_use(cls):
        pool = Pool()
        BaseObject = pool.get('real_estate.base_object')
        return BaseObject.fields_get(['type_of_use'])['type_of_use']['selection']

    @fields.depends('name', 'm_type', 'sequence')
    def on_change_with_compute_name(self, name=None):
        if self.sequence:
            if self.m_type:
                return f'{self.sequence} - {self.name}  ( {self.m_type.name} )'
            else:
                return f'{self.sequence} - {self.name}  ( - )'
        return f' - {self.name}  ( - )'

    @classmethod
    def compute_name_search(cls, name, clause):
        if clause[1].startswith('!') or clause[1].startswith('not '):
            bool_op = 'AND'
        else:
            bool_op = 'OR'

        return [bool_op,
            ('name',) + tuple(clause[1:]),
            ('m_type.name',) + tuple(clause[1:]),
        ]
