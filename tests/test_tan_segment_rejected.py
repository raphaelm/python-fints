from datetime import date
from decimal import Decimal

import pytest

from fints.client import FinTS3PinTanClient
from fints.exceptions import FinTSClientError
from fints.message import FinTSInstituteMessage


def fetch_transactions(client, account):
    return client.get_transactions(account, date(2026, 10, 1), date(2026, 10, 2))


def transfer(client, account):
    return client.simple_sepa_transfer(
        account, 'DE111234567800000002', 'GENODE23X42', 'Test Receiver',
        Decimal('1.23'), 'Test Sender', 'Test transfer',
    )


@pytest.mark.parametrize("command", [fetch_transactions, transfer])
def test_tan_segment_rejected(fints_server, monkeypatch, command):
    """The bank rejects the TAN segment sent with a command, e.g. for an
    unknown TAN medium: its texts are raised as FinTSClientError, instead of
    a bare exception with the representation of the whole message"""
    client = FinTS3PinTanClient(
        '12345678', 'test1', '1234', fints_server,
        product_id="TEST-123", product_version="1.2.3",
    )
    client.fetch_tan_mechanisms()
    client.set_tan_mechanism('942')
    # The test server announces that no TAN is needed to fetch transactions
    monkeypatch.setattr(client, '_need_twostep_tan_for_segment', lambda seg: True)
    with client:
        accounts = client.get_sepa_accounts()
        send = client.connection.send

        def reject_tan_segment(message):
            client.connection.send = send
            return FinTSInstituteMessage(segments=(
                b"HNHBK:1:3+000000000000+300+" + message.segments[0].dialog_id.encode() + b"+2'"
                b"HIRMG:2:2+9050::Nachricht teilweise fehlerhaft.'"
                b"HIRMS:3:2:4+9955::TAN-Medium unbekannt.'"
                b"HNHBS:4:1+2'"
            ))

        client.connection.send = reject_tan_segment
        with pytest.raises(FinTSClientError) as error:
            command(client, accounts[0])
    assert str(error.value) == "9955 TAN-Medium unbekannt.; 9050 Nachricht teilweise fehlerhaft."
