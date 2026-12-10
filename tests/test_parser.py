"""Regression tests. NOTE: fixtures are SYNTHETIC reconstructions from the handoff
(amounts match receipts C and D). Replace/add real OCR output from the Pama PDFs
as soon as available (see tests/fixtures/)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from parser import parse, decide_status, pick_best, gap_of


def by_name(r, frag):
    return next(i for i in r['items'] if frag.lower() in i['description'].lower())


HEAD = "PAMA SUPERMARKET\nDate 05-12-2026\nTransaction Id: 1234567890\n"

C_ROWS = HEAD + """Sunshine Crix Mild Chilli 0.89
Kitchen Department L029 5.30
Conad Frollini Panna 400G 1.69
Pepsi Zero Can 33CL 0.69
BCRS 0.10
PAVI/PAMA SHOPPING BAG 0.79
AMOUNT EUR 9.46
"""

C_COLUMNS = HEAD + """Sunshine Crix Mild Chilli
Kitchen Department L029
Conad Frollini Panna 400G
Pepsi Zero Can 33CL
BCRS
PAVI/PAMA SHOPPING BAG
0.89
5.30
1.69
0.69
0.10
0.79
AMOUNT EUR
9.46
"""

D_AFTER = HEAD + """Pringles Hot Fried Chicken 1.85
Pringles Hot & Spicy 1.79
Pepsi Zero 33CL 1.38
2 x 0.69
BCRS 2 x 0.10 0.20
Spray 2 x 3.99 7.98
Hershey's Cookies 'n' Creme 4 x 2.15 8.60
AMOUNT EUR 21.80
"""


def test_receipt_c_rows():
    r = parse(C_ROWS)
    assert r['store'] == 'Pavi/Pama' and r['total'] == 946
    assert sorted(i['line_total'] for i in r['items']) == [69, 89, 169, 530]
    assert r['deposits'] == [10] and r['bags'] == [79]
    assert r['reconciliation_gap'] == 0
    assert decide_status(r, 100) == 'processed'
    assert not any('BCRS' in i['description'].upper() or 'BAG' in i['description'].upper() for i in r['items'])


def test_receipt_c_column_split_is_paired_but_not_verified():
    r = parse(C_COLUMNS)
    assert by_name(r, 'Kitchen')['line_total'] == 530
    assert by_name(r, 'Pepsi')['line_total'] == 69
    assert r['deposits'] == [10] and r['bags'] == [79]
    assert all(i['price_source'] == 'column_paired' for i in r['items'])
    assert r['reconciliation_gap'] == 0
    assert decide_status(r, 100) == 'partial'          # never 'processed' on inferred pairing


def test_column_pairing_refused_when_it_does_not_reconcile():
    bad = C_COLUMNS.replace('AMOUNT EUR\n9.46', 'AMOUNT EUR\n9.99')
    r = parse(bad)
    assert r['items'] == []
    assert decide_status(r, 100) == 'needs_rescan'


def test_receipt_d_multipliers_and_deposits():
    r = parse(D_AFTER)
    assert r['total'] == 2180 and r['reconciliation_gap'] == 0
    p = by_name(r, 'Pepsi'); assert (p['quantity'], p['unit_price'], p['line_total']) == (2, 69, 138)
    s = by_name(r, 'Spray'); assert (s['quantity'], s['unit_price'], s['line_total']) == (2, 399, 798)   # lost in v0.4
    h = by_name(r, 'Hershey'); assert (h['quantity'], h['unit_price']) == (4, 215)
    assert r['deposits'] == [20]
    assert decide_status(r, 100) == 'processed'


def test_multiplier_before_product():
    r = parse(HEAD + "2 x 0.69\nPepsi Zero 33CL 1.38\nAMOUNT EUR 1.38\n")
    p = by_name(r, 'Pepsi'); assert (p['quantity'], p['unit_price']) == (2, 69)


def test_inline_x2_quantity():
    r = parse(HEAD + "Pepsi Zero 33CL x2 1.38\nAMOUNT EUR 1.38\n")
    p = by_name(r, 'Pepsi'); assert (p['quantity'], p['unit_price']) == (2, 69)


def test_unreadable_price_is_never_inferred():
    txt = D_AFTER.replace('Pringles Hot Fried Chicken 1.85', 'Pringles Hot Fried Chicken')
    r = parse(txt)
    assert not any('Fried' in i['description'] for i in r['items'])
    assert r['reconciliation_gap'] == 185               # reported, not filled in
    assert decide_status(r, 100) == 'partial'


def test_ocr_digit_confusion_is_flagged():
    r = parse(HEAD + "Pepsi Zero Can 33CL O.69\nAMOUNT EUR 0.69\n")
    p = by_name(r, 'Pepsi'); assert p['line_total'] == 69 and p['price_source'] == 'ocr_corrected'


def test_product_starting_with_total_is_kept():
    r = parse(HEAD + "Total Greek Yoghurt 1.99\nAMOUNT EUR 1.99\n")
    assert by_name(r, 'Total Greek')['line_total'] == 199


def test_payment_lines_after_total_are_not_products():
    r = parse(HEAD + "Milk 1.20\nAMOUNT EUR 1.20\nCASH 5.00\nCHANGE 3.80\n")
    assert [i['description'] for i in r['items']] == ['Milk']


def test_empty_receipt_needs_rescan():
    r = parse("garbage")
    assert decide_status(r, 10) == 'needs_rescan'


def test_pick_best_prefers_reconciling_parse():
    good = parse(C_ROWS); bad = parse(C_ROWS.replace('Kitchen Department L029 5.30', 'Kitchen Department L029'))
    assert pick_best(bad, good) is good and pick_best(good, bad) is good
