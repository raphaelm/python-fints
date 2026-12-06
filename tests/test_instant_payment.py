from fints.client import FinTS3PinTanClient
from fints.formals import KTI1
from fints.parser import FinTS3Serializer
from fints.segments.transfer import HKIPZ1, HKIPZ2
from fints.types import SegmentSequence


def test_serialize_hkipz2_without_conversion():
    seg = HKIPZ2(
        account=KTI1(iban="DE111234567800000001", bic="GENODE00TES"),
        sepa_descriptor="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09",
        sepa_pain_message=b"<x/>",
        allow_convert_sepa_transfer=False,
    )
    seg.header.number = 3
    assert FinTS3Serializer().serialize_message(seg) == (
        b"HKIPZ:3:2+DE111234567800000001:GENODE00TES"
        b"+urn?:iso?:std?:iso?:20022?:tech?:xsd?:pain.001.001.09+@4@<x/>+N'"
    )


def _client_with_bpd(bpd: bytes) -> FinTS3PinTanClient:
    client = FinTS3PinTanClient("12345678", "test1", "1234", "https://example.invalid/", product_id="TEST")
    client.bpd = SegmentSequence(bpd)
    return client


def test_highest_instant_version_is_chosen():
    # A bank that only offers version 2 of the instant transfer
    client = _client_with_bpd(b"HIIPZS:5:2:4+1+1+1'")
    _, command = client._find_highest_supported_command(HKIPZ1, HKIPZ2, return_parameter_segment=True)
    assert command is HKIPZ2

    client = _client_with_bpd(b"HIIPZS:5:1:4+1+1+1'")
    _, command = client._find_highest_supported_command(HKIPZ1, HKIPZ2, return_parameter_segment=True)
    assert command is HKIPZ1
