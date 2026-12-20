# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"Pure functions of the demo script demo_camt.py (no database, no server)"
import datetime
import sys
import unittest
from decimal import Decimal
from unittest import mock

try:
    from trytond.modules.real_estate.tests import demo_camt
except ModuleNotFoundError as exc:
    if exc.name != 'proteus':
        raise
    # the pure functions do not need proteus (not installed by tox)
    with mock.patch.dict(sys.modules, proteus=mock.MagicMock()):
        from trytond.modules.real_estate.tests import demo_camt

CREDIT_TRANSFER = ('CstmrCdtTrfInitn',
    '<CdtTrfTxInf><PmtId><EndToEndId>1</EndToEndId></PmtId>'
    '<Amt><InstdAmt Ccy="EUR">%s</InstdAmt></Amt></CdtTrfTxInf>')
DIRECT_DEBIT = ('CstmrDrctDbtInitn',
    '<DrctDbtTxInf><PmtId><EndToEndId>1</EndToEndId></PmtId>'
    '<InstdAmt Ccy="EUR">%s</InstdAmt></DrctDbtTxInf>')


def pain(flavor, date, amounts=('100.10', '20.05')):
    "Message with one payment block, reduced to the elements read"
    message, transaction = (
        CREDIT_TRANSFER if flavor.startswith('pain.001') else DIRECT_DEBIT)
    transactions = ''.join(transaction % a for a in amounts)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:{flavor}">
    <{message}>
        <GrpHdr><MsgId>MSG1</MsgId></GrpHdr>
        <PmtInf>
            <PmtInfId>INF1</PmtInfId>
            {date}
            {transactions}
        </PmtInf>
    </{message}>
</Document>'''.encode()


class DemoCamtTestCase(unittest.TestCase):
    "Read the pain files of both generations"

    def test_parse_pain_flavors(self):
        "Date, sum and count of every flavor"
        for flavor, date in [
                ('pain.001.001.03',
                    '<ReqdExctnDt>2025-05-31</ReqdExctnDt>'),
                ('pain.001.001.09',
                    '<ReqdExctnDt>\n  <Dt>2025-05-31</Dt>\n</ReqdExctnDt>'),
                ('pain.001.001.09',
                    '<ReqdExctnDt><DtTm>2025-05-31T10:30:00+02:00</DtTm>'
                    '</ReqdExctnDt>'),
                ('pain.008.001.02',
                    '<ReqdColltnDt>2025-05-31</ReqdColltnDt>'),
                ('pain.008.001.08',
                    '<ReqdColltnDt>2025-05-31</ReqdColltnDt>'),
                ]:
            with self.subTest(flavor=flavor, date=date):
                self.assertEqual(
                    demo_camt.parse_pain(pain(flavor, date)), [{
                            'msg_id': 'MSG1',
                            'pmt_inf_id': 'INF1',
                            'date': datetime.date(2025, 5, 31),
                            'amount': Decimal('120.15'),
                            'count': 2,
                            }])

    def test_parse_pain_without_date(self):
        "A missing date is reported with the file and the PmtInfId"
        for flavor, date in [
                ('pain.001.001.03', ''),
                ('pain.001.001.09', '<ReqdExctnDt></ReqdExctnDt>'),
                ('pain.008.001.08', ''),
                ]:
            with self.subTest(flavor=flavor, date=date):
                with self.assertRaisesRegex(
                        ValueError, r'pain_1\.xml.*INF1'):
                    demo_camt.parse_pain(pain(flavor, date), 'pain_1.xml')


if __name__ == '__main__':
    unittest.main()
