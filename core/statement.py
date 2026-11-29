# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"""Statement rules: assignment of bank statement lines by the contract
number (specs/spezifikation-zahlungsverkehr.md, rules ZV1-ZV5).

Extends the standard module account_statement_rule with the regular
expression group 'contract' (in the description or in an information rule):

- ZV1 the party of the line is the contractual partner of the contract,
- ZV2 a payer other than the contractual partner only gives a note in the
  description of the line,
- ZV3 / ZV5 a credit is related to the oldest open customer invoice of the
  contract with the same amount to pay (otherwise only the party),
- ZV4 a rule whose contract number finds no or several contracts does not
  match, so that the next rule applies.
"""
from trytond.i18n import gettext
from trytond.pool import Pool, PoolMeta
from trytond.transaction import Transaction, without_check_access

CONTRACT_GROUP = 'contract'


def select_contract_invoice(candidates, amount):
    """Return the invoice to relate a credit of 'amount' to (rule ZV3).

    candidates: iterable of (invoice_date, invoice_id, amount_to_pay,
    invoice) of the open posted customer invoices of the contract.
    The oldest invoice (by date, then id) whose amount to pay equals the
    amount is returned; None if there is none or the amount is not a
    credit (ZV5).
    """
    if amount is None or amount <= 0:
        return None
    matching = sorted(
        (c for c in candidates if c[2] == amount),
        key=lambda c: (c[0], c[1]))
    return matching[0][3] if matching else None


def find_contracts(number, company):
    "Contracts of the company with this contract number (also inactive)"
    pool = Pool()
    Contract = pool.get('real_estate.contract')
    if not number:
        return []
    with without_check_access(), \
            Transaction().set_context(active_test=False):
        return Contract.search([
                ('contract_number', '=', number.strip()),
                ('company', '=', company.id),
                ])


def unique_contract(keywords, origin):
    "The contract of the group 'contract' if it is unique, else None"
    contracts = find_contracts(keywords.get(CONTRACT_GROUP), origin.company)
    if len(contracts) == 1:
        return contracts[0]


class StatementRule(metaclass=PoolMeta):
    __name__ = 'account.statement.rule'

    @classmethod
    def __setup__(cls):
        super().__setup__()
        cls.description.help += "\n'%s'" % CONTRACT_GROUP

    def match(self, origin):
        keywords = super().match(origin)
        # ZV4: an unknown or ambiguous contract number does not match
        if (keywords and keywords.get(CONTRACT_GROUP)
                and not unique_contract(keywords, origin)):
            return False
        return keywords


class StatementRuleInformation(metaclass=PoolMeta):
    __name__ = 'account.statement.rule.information'

    @classmethod
    def __setup__(cls):
        super().__setup__()
        cls.char.help += "\n%s" % CONTRACT_GROUP


class StatementRuleLine(metaclass=PoolMeta):
    __name__ = 'account.statement.rule.line'

    def get_line(self, origin, keywords, **context):
        line = super().get_line(origin, keywords, **context)
        # ZV2: note a payer other than the contractual partner
        if (line and keywords.get(CONTRACT_GROUP) and line.party
                and origin.party and origin.party != line.party):
            note = gettext('real_estate.msg_statement_line_other_payer',
                payer=origin.party.rec_name,
                partner=line.party.rec_name)
            line.description = (
                '%s - %s' % (line.description, note)
                if line.description else note)
        return line

    def _get_party(self, origin, keywords, amount=0):
        party = super()._get_party(origin, keywords, amount=amount)
        # ZV1: the contractual partner of the contract
        if not party and keywords.get(CONTRACT_GROUP):
            contract = unique_contract(keywords, origin)
            if contract and contract.contractual_partner:
                party = contract.contractual_partner
        return party

    def _get_related_to(self, origin, keywords, party=None, amount=0):
        return super()._get_related_to(
            origin, keywords, party=party, amount=amount) | {
            self._get_contract_invoice(
                origin, keywords, party=party, amount=amount),
            }

    def _get_contract_invoice(self, origin, keywords, party=None, amount=0):
        "ZV3 / ZV5: oldest open invoice of the contract with this amount"
        pool = Pool()
        Invoice = pool.get('account.invoice')
        if not keywords.get(CONTRACT_GROUP) or not amount or amount <= 0:
            return None
        contract = unique_contract(keywords, origin)
        if not contract:
            return None
        domain = [
            ('contract', '=', contract.id),
            ('company', '=', origin.company.id),
            ('currency', '=', origin.currency.id),
            ('type', '=', 'out'),
            ('state', '=', 'posted'),
            ]
        if party:
            domain.append(['OR',
                    ('party', '=', party.id),
                    ('alternative_payees', '=', party.id),
                    ])
        with without_check_access():
            invoices = Invoice.search(domain)
            return select_contract_invoice(
                ((i.invoice_date, i.id, i.amount_to_pay, i)
                    for i in invoices), amount)
