# This file is part of the real_estate module for Tryton.
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
"Pure functions of the demo script demo_camt.py (no database, no server)"
import datetime
import os
import sys
import unittest
import xml.etree.ElementTree as ET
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


def pain(flavor, date, amounts=('100.10', '20.05'), msg_id='MSG1'):
    "Message with one payment block, reduced to the elements read"
    message, transaction = (
        CREDIT_TRANSFER if flavor.startswith('pain.001') else DIRECT_DEBIT)
    transactions = ''.join(transaction % a for a in amounts)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:{flavor}">
    <{message}>
        <GrpHdr><MsgId>{msg_id}</MsgId></GrpHdr>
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


class DemoCamtStatementTestCase(unittest.TestCase):
    "Features of the statement and selection of the pain files (Q14 S3)"

    NS = {'c': demo_camt.CAMT_NS}

    def statement(self, kind='in', month=5, entries=None):
        if entries is None:
            entries = [{
                    'amount': Decimal('120.15'),
                    'date': datetime.date(2025, month, 3),
                    'reference': 'R1',
                    'msg_id': 'MSG1',
                    'count': 2,
                    }]
        data = demo_camt.build_camt053(
            f'2025-{month:02d}-{demo_camt.SUFFIX[kind]}',
            datetime.datetime(2025, month, 3, 18, 0),
            'DE46100500001234567890', 'BELADEBEXXX', 'EUR',
            Decimal('1000.00'), entries,
            sequence=demo_camt.statement_sequence(kind, month),
            period=demo_camt.statement_period(2025, month))
        return ET.fromstring(data).find('c:BkToCstmrStmt/c:Stmt', self.NS)

    def test_statement_sequence(self):
        "ElctrncSeqNb per year: E = 2 x month - 1, A = 2 x month (F11)"
        for kind, month, sequence in [
                ('in', 1, 1), ('out', 1, 2), ('in', 5, 9), ('out', 5, 10),
                ('in', 12, 23), ('out', 12, 24)]:
            with self.subTest(kind=kind, month=month):
                self.assertEqual(
                    demo_camt.statement_sequence(kind, month), sequence)

    def test_statement_period(self):
        "FrToDt covers the whole month, also February of a leap year"
        for year, month, last in [(2025, 2, 28), (2024, 2, 29),
                (2025, 12, 31)]:
            with self.subTest(year=year, month=month):
                self.assertEqual(demo_camt.statement_period(year, month), (
                        datetime.datetime(year, month, 1, 0, 0, 0),
                        datetime.datetime(year, month, last, 23, 59, 59)))

    def test_build_camt053_features(self):
        "Id, ElctrncSeqNb and FrToDt in the order of the schema"
        for kind, month, sequence in [('in', 5, '9'), ('out', 5, '10')]:
            with self.subTest(kind=kind):
                statement = self.statement(kind, month)
                tags = [child.tag.rsplit('}', 1)[1]
                    for child in statement][:4]
                self.assertEqual(
                    tags, ['Id', 'ElctrncSeqNb', 'CreDtTm', 'FrToDt'])
                self.assertEqual(statement.findtext('c:Id', None, self.NS),
                    f'2025-05-{demo_camt.SUFFIX[kind]}')
                self.assertEqual(
                    statement.findtext('c:ElctrncSeqNb', None, self.NS),
                    sequence)
                self.assertEqual(statement.findtext(
                        'c:FrToDt/c:FrDtTm', None, self.NS),
                    '2025-05-01T00:00:00')
                self.assertEqual(statement.findtext(
                        'c:FrToDt/c:ToDtTm', None, self.NS),
                    '2025-05-31T23:59:59')

    def test_build_camt053_without_features(self):
        "Without sequence and period the elements are left out"
        data = demo_camt.build_camt053('2025-05-E',
            datetime.datetime(2025, 5, 3, 18, 0),
            'DE46100500001234567890', 'BELADEBEXXX', 'EUR', Decimal(0), [])
        statement = ET.fromstring(data).find(
            'c:BkToCstmrStmt/c:Stmt', self.NS)
        self.assertIsNone(statement.find('c:ElctrncSeqNb', self.NS))
        self.assertIsNone(statement.find('c:FrToDt', self.NS))

    def test_month_folder(self):
        "Folder per database and month, no collision of two databases"
        self.assertEqual(demo_camt.month_folder('out', 'demo', 2025, 5),
            os.path.join('out', 'demo', '2025-05'))
        self.assertNotEqual(
            demo_camt.month_folder('out', 'demo', 2025, 5),
            demo_camt.month_folder('out', 'demo2', 2025, 5))

    def test_select_pain_files(self):
        "Only the files of the payment groups of the month (T6)"
        date = '<ReqdColltnDt>2025-05-31</ReqdColltnDt>'
        current = pain('pain.008.001.08', date, msg_id='GRP-0005')
        stale = pain('pain.008.001.08', date, msg_id='GRP-0001')
        selected, skipped = demo_camt.select_pain_files([
                ('pain.008_0001.xml', stale),
                ('pain.008_0005.xml', current),
                ], {'GRP-0005'})
        self.assertEqual(selected, [('pain.008_0005.xml', current)])
        self.assertEqual(skipped, [('pain.008_0001.xml', 'GRP-0001')])
        self.assertEqual(
            demo_camt.pain_message_id(current), 'GRP-0005')

    def test_select_pain_files_none(self):
        "Without a payment group of the month every file is skipped"
        data = pain('pain.001.001.09',
            '<ReqdExctnDt><Dt>2025-05-31</Dt></ReqdExctnDt>')
        selected, skipped = demo_camt.select_pain_files(
            [('pain.001_1.xml', data)], set())
        self.assertEqual(selected, [])
        self.assertEqual(skipped, [('pain.001_1.xml', 'MSG1')])


if __name__ == '__main__':
    unittest.main()
