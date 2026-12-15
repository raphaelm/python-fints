from decimal import Decimal

import pytest

from fints.client import FinTS3PinTanClient, NeedTANResponse
from fints.exceptions import FinTSDialogAbortedError


def test_tan_wrong_dialog_aborted(fints_server):
    """A bank which aborts the dialog for a wrong TAN: the error of the bank
    is raised, nothing more is sent in the aborted dialog"""
    client = FinTS3PinTanClient(
        '12345678',
        'test1',
        '1234',
        fints_server,
        product_id="TEST-123", product_version="1.2.3",
    )
    sent = []
    send = client.connection.send

    def capture(message):
        sent.append(message.render_bytes())
        return send(message)

    with pytest.raises(FinTSDialogAbortedError, match="^9941 TAN ungültig"):
        with client:
            accounts = client.get_sepa_accounts()
            challenge = client.simple_sepa_transfer(
                accounts[0],
                'DE111234567800000002',
                'GENODE23X42',
                'Test Receiver',
                Decimal('3.33'),
                'Test Sender',
                'Test transfer 2step',
            )
            assert isinstance(challenge, NeedTANResponse)
            client.connection.send = capture
            # The test bank aborts the dialog for this wrong TAN
            client.send_tan(challenge, '98000')
    # Only the TAN, no end of the dialog the bank aborted already
    assert len(sent) == 1
    assert b"HKEND" not in sent[0]
