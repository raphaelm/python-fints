import pytest

from fints.client import FinTS3PinTanClient
from fints.exceptions import FinTSClientPINError


def test_dialog_aborted_not_ended(fints_server):
    """The bank aborts the dialog (9800) in its answer to an order: the error
    of the answer is raised, the aborted dialog is not ended with HKEND, which
    failed with "Refusing to use PIN after block" and hid that error"""
    client = FinTS3PinTanClient(
        '12345678', 'test1', '9800', fints_server,
        product_id="TEST-123", product_version="1.2.3",
    )
    with client:
        sent = []
        send = client.connection.send

        def capture(message):
            sent.append(message.render_bytes())
            return send(message)

        client.connection.send = capture
        with pytest.raises(FinTSClientPINError):
            client.get_sepa_accounts()
    assert len(sent) == 1
    assert b"HKEND" not in sent[0]
