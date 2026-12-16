import pytest

from fints.client import FinTS3PinTanClient, NeedTANResponse
from fints.exceptions import FinTSClientError
from fints.message import FinTSInstituteMessage
from fints.segments.accounts import HKSPA1
from fints.segments.auth import HITAN6


@pytest.mark.parametrize("command_seg,resume_method", [
    (None, '_continue_dialog_initialization'),
    (HKSPA1(), '_get_sepa_accounts'),
])
def test_tan_rejected_without_aborted_dialog(fints_server, command_seg, resume_method):
    """The bank rejects the TAN of the login, or of the list of accounts,
    without aborting the dialog (no 9800): its texts are raised. Before,
    the login counted as confirmed, and the list of accounts failed with a
    missing response instead of what the bank says."""
    client = FinTS3PinTanClient(
        '12345678', 'test1', '1234', fints_server,
        product_id="TEST-123", product_version="1.2.3",
    )
    client.fetch_tan_mechanisms()
    client.set_tan_mechanism('942')
    challenge = NeedTANResponse(
        command_seg,
        HITAN6(tan_process='4', task_reference='abc', challenge='Enter the TAN'),
        resume_method,
    )
    with client:
        send = client.connection.send

        def reject_tan(message):
            client.connection.send = send
            return FinTSInstituteMessage(segments=(
                b"HNHBK:1:3+000000000000+300+" + message.segments[0].dialog_id.encode() + b"+2'"
                b"HIRMG:2:2+9050::Nachricht teilweise fehlerhaft.'"
                b"HIRMS:3:2:3+9941::TAN ungueltig.'"
                b"HNHBS:4:1+2'"
            ))

        client.connection.send = reject_tan
        with pytest.raises(FinTSClientError) as error:
            client.send_tan(challenge, '123456')
    assert str(error.value) == "9941 TAN ungueltig.; 9050 Nachricht teilweise fehlerhaft."
