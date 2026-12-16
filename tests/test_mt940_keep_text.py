from fints.utils import mt940_to_array

MT940 = """
:20:STARTUMS
:25:12345678/0000000001
:28C:0
:13D:1501011200-0000
:60F:C150101EUR1041,23
:61:150101C182,34NMSCNONREF
:86:051?00UEBERWEISG?20Rechnung RE-0000123 und?21RG-2015-00007?32Bank
:62F:C150101EUR1223,57
-
"""


def test_text_with_minus_and_zeros_is_kept():
    """The text of a transaction is not changed, e.g. an invoice number with
    leading zeros after a hyphen. A statement with the offset -0000 in its
    date/time indication (:13D:) is still read."""
    transactions = mt940_to_array(MT940)

    assert len(transactions) == 1
    assert transactions[0].data['purpose'] == 'Rechnung RE-0000123 undRG-2015-00007'
