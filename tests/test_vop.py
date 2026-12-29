"""Verification of Payee: FinTS 3.0 Messages, Verification of Payee V1.02, chapters C.10.7 and E.8.1"""
import pytest

from fints.client import (
    FinTS3PinTanClient, NeedRetryResponse, NeedTANResponse, NeedVOPResponse, ResponseStatus, TransactionResponse,
)
from fints.exceptions import FinTSNoResponseError
from fints.formals import Response
from fints.message import FinTSCustomerMessage, FinTSInstituteMessage
from fints.segments.auth import EVPE, HITAN7, HIVPP1, HKTAN7
from fints.segments.dialog import HIRMS2
from fints.segments.transfer import HKCCS1


class FakeDialog:
    """Answers each message with the next answer: (codes by segment type, VoP result or None, send HITAN?)"""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.sent = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def send(self, *segments):
        message = FinTSCustomerMessage()
        for seg in segments:
            message += seg
        self.sent.append([seg.header.type for seg in segments])
        numbers = {seg.header.type: seg.header.number for seg in segments}

        codes, vop_result, with_hitan = self.answers.pop(0)
        response = FinTSInstituteMessage()

        def add(seg, reference):
            nonlocal response
            response += seg
            seg.header.reference = numbers[reference]

        for seg_type, seg_codes in codes.items():
            add(HIRMS2(responses=[Response(code=code, text='Text') for code in seg_codes]), seg_type)
        if vop_result:
            add(HIVPP1(vop_id=b'VOP1', vop_single_result=EVPE(result=vop_result)), 'HKVPP')
        if with_hitan:
            add(HITAN7(tan_process='4', task_reference='ref', challenge='Challenge'), 'HKTAN')
        return response


@pytest.fixture
def transfer(monkeypatch):
    def tan_segment(self, orig_seg, tan_process, tan_seg=None):
        return HKTAN7(tan_process=tan_process, task_reference=tan_seg.task_reference if tan_seg else None)

    monkeypatch.setattr(FinTS3PinTanClient, '_get_tan_segment', tan_segment)
    monkeypatch.setattr(FinTS3PinTanClient, '_need_twostep_tan_for_segment', lambda self, seg: True)
    monkeypatch.setattr(FinTS3PinTanClient, '_find_vop_format_for_segment', lambda self, seg: 'pain.002')
    monkeypatch.setattr(FinTS3PinTanClient, 'is_challenge_structured', lambda self: False)

    def run(*answers):
        dialog = FakeDialog(*answers)
        monkeypatch.setattr(FinTS3PinTanClient, '_get_dialog', lambda self: dialog)
        client = FinTS3PinTanClient('12345678', 'test1', '1234', 'https://example.invalid/', product_id='TEST')
        command = HKCCS1(sepa_descriptor='pain.001', sepa_pain_message=b'<x/>')
        return client, dialog, lambda: client._send_pay_with_possible_retry(
            dialog, command, client._continue_sepa_transfer
        )

    return run


EXECUTED = ({'HKTAN': ['0010']}, None, False)


@pytest.mark.parametrize('vop_code, confirmation', [
    ('3091', ['HKTAN']),
    ('0025', ['HKVPA', 'HKTAN']),
])
def test_match_is_only_confirmed_if_the_bank_needs_it(transfer, vop_code, confirmation):
    client, dialog, send = transfer(({'HKVPP': [vop_code], 'HKTAN': ['0030']}, 'RCVC', True), EXECUTED)
    challenge = send()
    assert isinstance(challenge, NeedTANResponse)
    assert client.send_tan(challenge, '123').status == ResponseStatus.SUCCESS
    assert dialog.sent[1] == confirmation


@pytest.mark.parametrize('vop_result', [None, 'RCVC', 'RVNA'])
def test_order_executed_at_once_is_not_sent_again(transfer, vop_result):
    client, dialog, send = transfer(
        ({'HKVPP': ['3091'], 'HKCCS': ['0010'], 'HKTAN': ['3076']}, vop_result, False),
    )
    result = send()
    assert isinstance(result, TransactionResponse)
    assert '0010' in [resp.code for resp in result.responses]
    assert len(dialog.sent) == 1


def test_rejected_order_without_vop_result_returns_the_banks_error(transfer):
    client, dialog, send = transfer(({'HKCCS': ['9210']}, None, False))
    result = send()
    assert result.status == ResponseStatus.ERROR
    assert [resp.code for resp in result.responses] == ['9210']


@pytest.mark.parametrize('codes', [
    {'HKTAN': ['3945']},
    {'HKCCS': ['0010'], 'HKTAN': ['3945']},
    {'HKVPP': ['0025']},
    {'HKCCS': ['0025']},
    {'HKCCS': ['0030']},
])
def test_unanswered_order_without_vop_result_still_raises(transfer, codes):
    client, dialog, send = transfer((codes, None, False))
    with pytest.raises(FinTSNoResponseError):
        send()


@pytest.mark.parametrize('vop_result, codes', [
    ('RVMC', {'HKVPP': ['3090'], 'HKTAN': ['3945']}),
    ('RVNM', {'HKVPP': ['3090']}),
    ('RVNA', {'HKVPP': ['3091'], 'HKTAN': ['3945']}),
    ('RCVC', {'HKVPP': ['0025'], 'HKTAN': ['3945']}),
])
def test_approval_is_still_requested(transfer, vop_result, codes):
    client, dialog, send = transfer((codes, vop_result, False), ({'HKTAN': ['0030']}, None, True))
    challenge = send()
    assert isinstance(challenge, NeedVOPResponse)
    assert isinstance(client.approve_vop_response(challenge), NeedTANResponse)
    assert dialog.sent[1] == ['HKVPA', 'HKCCS', 'HKTAN']


@pytest.mark.parametrize('vop_code, confirmation', [
    ('3091', ['HKTAN']),
    ('0025', ['HKVPA', 'HKTAN']),
])
def test_stored_tan_response_continues_the_same_way(transfer, vop_code, confirmation):
    client, dialog, send = transfer(
        ({'HKVPP': [vop_code], 'HKTAN': ['3955']}, 'RCVC', True),
        ({'HKTAN': ['3956']}, None, True),
    )
    restored = NeedRetryResponse.from_data(send().get_data())
    assert restored.decoupled is True
    assert restored.vop_result.vop_id == b'VOP1'
    assert restored.vop_result.vop_single_result.result == 'RCVC'

    pending = client.send_tan(restored, '')
    assert isinstance(pending, NeedTANResponse)
    assert dialog.sent[1] == confirmation


def test_stored_init_tan_response_stays_decoupled():
    challenge = NeedTANResponse(
        None, HITAN7(tan_process='4', task_reference='ref', challenge='c'), '_continue_dialog_initialization',
        decoupled=True,
    )
    restored = NeedRetryResponse.from_data(challenge.get_data())
    assert restored.command_seg is None
    assert restored.decoupled is True
    assert restored.vop_result is None


def test_tan_response_stored_by_older_version_can_be_restored():
    challenge = NeedTANResponse(
        HKCCS1(sepa_descriptor='d', sepa_pain_message=b'x'),
        HITAN7(tan_process='4', task_reference='ref', challenge='c'), '_continue_sepa_transfer',
    )
    from fints.client import DATA_BLOB_MAGIC_RETRY
    from fints.utils import compress_datablob, decompress_datablob
    _, data = decompress_datablob(DATA_BLOB_MAGIC_RETRY, challenge.get_data())
    for key in ('decoupled', 'vop_approval_required'):
        del data[key]
    restored = NeedRetryResponse.from_data(compress_datablob(DATA_BLOB_MAGIC_RETRY, 1, data))
    assert restored.decoupled is False
    assert restored.vop_result is None
