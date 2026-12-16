"""The Verification of Payee of a single transfer as Atruvia (Volksbanken
Raiffeisenbanken) does it, recorded from a transfer, with made-up names and
IBAN: the result of the check is only polled, and comes as a payment status
report, also for one transfer."""
from fints.client import FinTS3PinTanClient, NeedTANResponse, NeedVOPResponse
from fints.message import FinTSInstituteMessage
from fints.segments.auth import HKTAN6
from fints.segments.transfer import HKCCS1

PAIN002 = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.002.001.10"><CstmrPmtStsRpt>'
    '<GrpHdr><MsgId>MSG-1</MsgId><CreDtTm>2026-12-15T16:14:22</CreDtTm>'
    '<DbtrAgt><FinInstnId><BICFI>GENODEF1XXX</BICFI></FinInstnId></DbtrAgt></GrpHdr>'
    '<OrgnlGrpInfAndSts><OrgnlMsgId>PAY0003</OrgnlMsgId><OrgnlMsgNmId>pain.001.001.09</OrgnlMsgNmId>'
    '<OrgnlNbOfTxs>1</OrgnlNbOfTxs><OrgnlCtrlSum>31.00</OrgnlCtrlSum><GrpSts>RCVC</GrpSts>'
    '<StsRsnInf><AddtlInf>RVMC Der Name weicht leicht ab.</AddtlInf>'
    '<AddtlInf>RVNM Der Name passt nicht.</AddtlInf></StsRsnInf>'
    '<NbOfTxsPerSts><DtldNbOfTxs>1</DtldNbOfTxs><DtldSts>RCVC</DtldSts></NbOfTxsPerSts>'
    '<NbOfTxsPerSts><DtldNbOfTxs>0</DtldNbOfTxs><DtldSts>RVMC</DtldSts></NbOfTxsPerSts>'
    '</OrgnlGrpInfAndSts>'
    '<OrgnlPmtInfAndSts><OrgnlPmtInfId>PAY0003</OrgnlPmtInfId><OrgnlNbOfTxs>1</OrgnlNbOfTxs>'
    '<TxInfAndSts><OrgnlInstrId>1</OrgnlInstrId><OrgnlEndToEndId>E2E-1</OrgnlEndToEndId>'
    '<TxSts>RCVC</TxSts><OrgnlTxRef><Cdtr><Pty><Nm>Erika Mustermann</Nm></Pty></Cdtr>'
    '<CdtrAcct><Id><IBAN>DE02120300000000202051</IBAN></Id></CdtrAcct></OrgnlTxRef>'
    '</TxInfAndSts></OrgnlPmtInfAndSts></CstmrPmtStsRpt></Document>'
).encode()

# To HKVPP (3), HKCCS (4) and HKTAN (5): no result yet, to be polled
CHECK_PENDING = (
    "HIRMG:2:2+3060::Bitte beachten Sie die enthaltenen Warnungen/Hinweise."
    "+3905::Es wurde keine Challenge erzeugt.'"
    "HIRMS:3:2:3+3040::Es liegen weitere Informationen vor.:staticscrollref'"
    "HIRMS:4:2:5+3945::Freigabe ohne VOP-Bestätigung nicht möglich.'"
    "HIVPP:5:1:3+++@7@POLL-ID+++++2'"
).encode('iso-8859-1')
# To the poll HKVPP (3): the result, as payment status report
CHECK_RESULT = (
    "HIRMG:2:2+0010::Nachricht entgegengenommen.'"
    "HIRMS:3:2:3+0020::Auftrag ausgeführt.+0025::Keine Namensabweichung.'"
    "HIVPP:4:1:3+@6@VOP-ID+++urn?:iso?:std?:iso?:20022?:tech?:xsd?:pain.002.001.10"
    "+@{}@".format(len(PAIN002))
).encode('iso-8859-1') + PAIN002 + b"'"
# To HKVPA (3), HKCCS (4) and HKTAN (5): the transfer asks for the TAN
EXECUTION = (
    "HIRMG:2:2+3060::Bitte beachten Sie die enthaltenen Warnungen/Hinweise.'"
    "HIRMS:3:2:3+0020::Ausführungsbestätigung nach Namensabgleich erhalten.'"
    "HIRMS:4:2:5+0030::Auftrag empfangen - Sicherheitsfreigabe erforderlich'"
    "HITAN:5:6:5+4++REF+Bitte TAN eingeben'"
).encode('iso-8859-1')


def test_atruvia_single_transfer(mocker):
    client = FinTS3PinTanClient(
        '12345678', 'test1', '1234', 'https://fints.example.com/',
        product_id='TEST-123', product_version='1.2.3',
    )
    answers = [CHECK_PENDING, CHECK_RESULT, EXECUTION]
    sent = []

    def send(*segments):
        for number, segment in enumerate(segments, 3):
            segment.header.number = number
        sent.append(segments)
        return FinTSInstituteMessage(None, answers.pop(0))

    dialog = mocker.MagicMock()
    dialog.__enter__.return_value = dialog
    dialog.send.side_effect = send
    mocker.patch.object(client, '_get_dialog', return_value=dialog)
    mocker.patch.object(client, '_find_vop_format_for_segment',
                        return_value='urn:iso:std:iso:20022:tech:xsd:pain.002.001.10')
    mocker.patch.object(client, '_need_twostep_tan_for_segment', return_value=True)
    mocker.patch.object(client, '_get_tan_segment',
                        side_effect=lambda *args: HKTAN6(tan_process='4', segment_type='HKCCS'))
    mocker.patch.object(client, 'is_challenge_structured', return_value=False)
    mocker.patch('fints.client.NeedTANResponse._parse_tan_challenge')
    sleep = mocker.patch('fints.client.time.sleep')

    response = client._send_pay_with_possible_retry(dialog, HKCCS1(), client._continue_sepa_transfer)

    # The full match is executed right away: no question to the user
    assert isinstance(response, NeedTANResponse)
    assert response.tan_request.task_reference == 'REF'
    assert [[seg.header.type for seg in segments] for segments in sent] == [
        ['HKVPP', 'HKCCS', 'HKTAN'], ['HKVPP'], ['HKVPA', 'HKCCS', 'HKTAN'],
    ]
    poll = sent[1][0]
    assert (poll.polling_id, poll.aufsetzpunkt) == (b'POLL-ID', 'staticscrollref')
    sleep.assert_called_once_with(2)
    assert sent[2][0].vop_id == b'VOP-ID'
    assert response.vop_result.vop_id == b'VOP-ID'


# The poll result of a payee whose name could not be checked: Atruvia sends the
# group status RVCM, unknown to the client, and RVNA for the transfer
PAIN002_NOT_APPLICABLE = PAIN002.replace(
    b'<GrpSts>RCVC</GrpSts>', b'<GrpSts>RVCM</GrpSts>'
).replace(b'<TxSts>RCVC</TxSts>', b'<TxSts>RVNA</TxSts>')
CHECK_RESULT_NOT_APPLICABLE = (
    "HIRMG:2:2+3060::Bitte beachten Sie die enthaltenen Warnungen/Hinweise.'"
    "HIRMS:3:2:3+3090::Ergebnis des Namensabgleichs prüfen.'"
    "HIVPP:4:1:3+@6@VOP-ID+++urn?:iso?:std?:iso?:20022?:tech?:xsd?:pain.002.001.10"
    "+@{}@".format(len(PAIN002_NOT_APPLICABLE))
).encode('iso-8859-1') + PAIN002_NOT_APPLICABLE + b"'"


def test_atruvia_not_applicable(mocker):
    """A polled result which is no full match is returned to be confirmed,
    the order is not executed"""
    client = FinTS3PinTanClient(
        '12345678', 'test1', '1234', 'https://fints.example.com/',
        product_id='TEST-123', product_version='1.2.3',
    )
    answers = [CHECK_PENDING, CHECK_RESULT_NOT_APPLICABLE]
    sent = []

    def send(*segments):
        for number, segment in enumerate(segments, 3):
            segment.header.number = number
        sent.append(segments)
        return FinTSInstituteMessage(None, answers.pop(0))

    dialog = mocker.MagicMock()
    dialog.__enter__.return_value = dialog
    dialog.send.side_effect = send
    mocker.patch.object(client, '_get_dialog', return_value=dialog)
    mocker.patch.object(client, '_find_vop_format_for_segment',
                        return_value='urn:iso:std:iso:20022:tech:xsd:pain.002.001.10')
    mocker.patch.object(client, '_need_twostep_tan_for_segment', return_value=True)
    mocker.patch.object(client, '_get_tan_segment',
                        side_effect=lambda *args: HKTAN6(tan_process='4', segment_type='HKCCS'))
    mocker.patch('fints.client.time.sleep')

    response = client._send_pay_with_possible_retry(dialog, HKCCS1(), client._continue_sepa_transfer)

    assert isinstance(response, NeedVOPResponse)
    assert response.result.result == 'RVNA'
    assert response.result.transactions[0].result == 'RVNA'
    assert [[seg.header.type for seg in segments] for segments in sent] == [
        ['HKVPP', 'HKCCS', 'HKTAN'], ['HKVPP'],
    ]
