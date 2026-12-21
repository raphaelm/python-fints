from types import SimpleNamespace

import pytest

from fints.client import FinTS3PinTanClient
from fints.message import FinTSInstituteMessage
from fints.parser import FinTSParserWarning

HISAL = b"HISAL:5:7:3+DE02120300000000202051:BYLADEM1001+Kontokorrent+EUR+%s'"
COMMAND = SimpleNamespace(header=SimpleNamespace(number=3))


def get_balance(balance):
    client = FinTS3PinTanClient('12345678', 'test1', '1234', 'https://bank.invalid', product_id='TEST-123')
    response = FinTSInstituteMessage(segments=HISAL % balance)
    return client._get_balance(COMMAND, response)


def test_balance():
    balance = get_balance(b'C:12,34:EUR:20261221')

    assert str(balance.amount.amount) == '12.34'
    assert balance.date.isoformat() == '2026-12-21'


@pytest.mark.parametrize('balance', [b'C:0,:EUR', b'C:0,:EUR:', b'C:0,:EUR:00000000', b''])
def test_balance_that_cannot_be_read(balance, mocker):
    """A balance without a valid date is no balance, not an AttributeError"""
    # The default outside of the tests
    mocker.patch('fints.parser.robust_mode', True)
    with pytest.warns(FinTSParserWarning):
        assert get_balance(balance) is None
