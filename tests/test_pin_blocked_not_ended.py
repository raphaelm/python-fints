import pytest

from fints.client import FinTS3PinTanClient
from fints.exceptions import FinTSClientPINError, FinTSClientTemporaryAuthError
from fints.message import FinTSInstituteMessage


@pytest.mark.parametrize("code,text,error", [
    (b"9942", b"PIN falsch", FinTSClientPINError),
    (b"3938", b"Ihr Zugang ist vorlaeufig gesperrt", FinTSClientTemporaryAuthError),
])
def test_pin_rejected_in_open_dialog(fints_server, code, text, error):
    """The bank rejects the PIN in its answer to an order, without aborting
    the dialog (no 9800): the PIN is blocked and its error is raised. The
    dialog is not ended with HKEND, which cannot be signed with the blocked
    PIN and failed with "Refusing to use PIN after block" instead."""
    client = FinTS3PinTanClient(
        '12345678', 'test1', '1234', fints_server,
        product_id="TEST-123", product_version="1.2.3",
    )
    sent = []
    with pytest.raises(error):
        with client:

            def reject_pin(message):
                sent.append(message.render_bytes())
                return FinTSInstituteMessage(segments=(
                    b"HNHBK:1:3+000000000000+300+" + message.segments[0].dialog_id.encode() + b"+2'"
                    b"HIRMG:2:2+9050::Nachricht teilweise fehlerhaft.'"
                    b"HIRMS:3:2:3+" + code + b"::" + text + b"'"
                    b"HNHBS:4:1+2'"
                ))

            client.connection.send = reject_pin
            client.get_sepa_accounts()
    assert client.pin.blocked
    assert len(sent) == 1
    assert b"HKEND" not in sent[0]
