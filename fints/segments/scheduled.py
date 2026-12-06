"""Segments for scheduled SEPA credit transfers (HKCSE submit, HKCSB list) and scheduled SEPA instant
credit transfers (HKIPT submit, HKTIA modify), each with response and parameter segment.

Source: FinTS 3.0, Messages -- Multibankfähige Geschäftsvorfälle (SEPA), edition with SEPA Instant
Payments. HKCSB/HICSB/HICSBS follow HKDBS1/HIDBS1/HIDBSS1 (fints/segments/debit.py). Parameter layouts
verified against the BPD of an Atruvia-hosted bank (HIIPTS/HITIAS, HICSES, HICSBS)."""
from fints.fields import DataElementField, DataElementGroupField
from fints.formals import KTI1, DataElementGroup, SupportedSEPAPainMessages1
from fints.segments.base import FinTS3Segment, ParameterSegment


class HKCSE1(FinTS3Segment):
    """Terminierte SEPA-Überweisung einreichen, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    account = DataElementGroupField(type=KTI1, _d="Kontoverbindung international")
    sepa_descriptor = DataElementField(type='an', max_length=256, _d="SEPA Descriptor")
    sepa_pain_message = DataElementField(type='bin', _d="SEPA pain message")


class HICSE1(FinTS3Segment):
    """Einreichung terminierter SEPA-Überweisung bestätigen, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    task_id = DataElementField(type='an', max_length=99, required=False, _d="Auftragsidentifikation")


class ScheduledTransferParameter1(DataElementGroup):
    """Parameter terminierte SEPA-Überweisung einreichen, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    min_lead_time = DataElementField(type='num', max_length=4, _d="Minimale Vorlaufzeit")
    max_lead_time = DataElementField(type='num', max_length=4, _d="Maximale Vorlaufzeit")


class HICSES1(ParameterSegment):
    """Terminierte SEPA-Überweisung einreichen Parameter, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    parameter = DataElementGroupField(type=ScheduledTransferParameter1, _d="Parameter terminierte SEPA-Überweisung")


class HKCSB1(FinTS3Segment):
    """Bestand terminierter SEPA-Überweisungen anfordern, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    account = DataElementGroupField(type=KTI1, _d="Kontoverbindung international")
    supported_sepa_pain_messages = DataElementGroupField(type=SupportedSEPAPainMessages1,
                                                         _d="Unterstützte SEPA pain messages")
    date_start = DataElementField(type='dat', required=False, _d="Von Datum")
    date_end = DataElementField(type='dat', required=False, _d="Bis Datum")
    max_number_responses = DataElementField(type='num', max_length=4, required=False, _d="Maximale Anzahl Einträge")
    touchdown_point = DataElementField(type='an', max_length=35, required=False, _d="Aufsetzpunkt")


class HICSB1(FinTS3Segment):
    """Bestand terminierter SEPA-Überweisungen rückmelden, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    account = DataElementGroupField(type=KTI1, _d="Kontoverbindung international")
    sepa_descriptor = DataElementField(type='an', max_length=256, _d="SEPA Descriptor")
    sepa_pain_message = DataElementField(type='bin', _d="SEPA pain message")
    task_id = DataElementField(type='an', max_length=99, required=False, _d="Auftragsidentifikation")
    task_cancelable = DataElementField(type='jn', required=False, _d="Terminierter Auftrag löschbar")
    task_changeable = DataElementField(type='jn', required=False, _d="Terminierter Auftrag änderbar")


class QueryScheduledTransferParameter1(DataElementGroup):
    """Parameter Bestand terminierter SEPA-Überweisungen, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    date_range_allowed = DataElementField(type='jn', _d="Zeitraum möglich")
    max_number_responses_allowed = DataElementField(type='jn', _d="Eingabe Anzahl Einträge erlaubt")


class HICSBS1(ParameterSegment):
    """Bestand terminierter SEPA-Überweisungen Parameter, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    parameter = DataElementGroupField(type=QueryScheduledTransferParameter1,
                                      _d="Parameter Bestand terminierter SEPA-Überweisungen")


class ScheduledInstantTransferParameter1(DataElementGroup):
    """Parameter terminierte SEPA-Instant-Überweisung einreichen bzw. ändern, version 1

    Zeitfenster als Text „Tag;HHMMSS;HHMMSS“ (wiederholt), z. B. „00;010000;230000“.

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    min_lead_time_days = DataElementField(type='num', max_length=4, _d="Minimale Vorlaufzeit")
    min_lead_time_minutes = DataElementField(type='num', max_length=4, required=False,
                                             _d="Minimale Vorlaufzeit Minuten (Pflicht bei Vorlaufzeit 0)")
    max_lead_time_days = DataElementField(type='num', max_length=4, _d="Maximale Vorlaufzeit")
    conversion_allowed = DataElementField(type='jn', _d="Umwandlung nach SEPA-Überweisung zulässig erlaubt")
    time_indicator = DataElementField(type='code', length=1, _d="Kennzeichen Uhrzeitangabe (B, D, U)")
    forbidden_time_windows = DataElementField(type='an', max_length=4096, required=False,
                                              _d="Nicht zulässige Zeitfenster")
    preferred_time_windows = DataElementField(type='an', max_length=4096, required=False, _d="Präferierte Zeitfenster")
    preset_time_options = DataElementField(type='code', max_length=2, required=False,
                                           _d="Vorgegebene Uhrzeitmöglichkeiten (Minuten)")
    allowed_purpose_codes = DataElementField(type='an', max_length=4096, required=False, _d="Zulässige purpose codes")
    supported_sepa_formats = DataElementField(type='an', max_length=256, max_count=9, required=False,
                                              _d="Unterstützte SEPA-Datenformate")


class HKIPT1(FinTS3Segment):
    """Terminierte SEPA-Instant-Überweisung einreichen, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    account = DataElementGroupField(type=KTI1, _d="Kontoverbindung international")
    sepa_descriptor = DataElementField(type='an', max_length=256, _d="SEPA Descriptor")
    sepa_pain_message = DataElementField(type='bin', _d="SEPA pain message")
    conversion_allowed = DataElementField(type='jn', required=False,
                                          _d="Umwandlung nach SEPA-Überweisung zulässig (nur wenn die BPD es erlauben)")


class HIIPT1(FinTS3Segment):
    """Einreichung terminierter SEPA-Instant-Überweisung rückmelden, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    task_id = DataElementField(type='an', max_length=99, _d="Auftragsidentifikation")
    sepa_c_code = DataElementField(type='code', max_length=2, required=False, _d="SEPA-C-Code")
    sepa_order_status = DataElementField(type='code', max_length=2, required=False, _d="Status SEPA-Auftrag")


class HIIPTS1(ParameterSegment):
    """Terminierte SEPA-Instant-Überweisung einreichen Parameter, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    parameter = DataElementGroupField(type=ScheduledInstantTransferParameter1,
                                      _d="Parameter terminierte SEPA-Instant-Überweisung einreichen")


class HKTIA1(FinTS3Segment):
    """Terminierte SEPA-Instant-Überweisung ändern, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    account = DataElementGroupField(type=KTI1, _d="Kontoverbindung international")
    sepa_descriptor = DataElementField(type='an', max_length=256, _d="SEPA Descriptor")
    sepa_pain_message = DataElementField(type='bin', _d="SEPA pain message")
    task_id = DataElementField(type='an', max_length=99, _d="Auftragsidentifikation")
    conversion_allowed = DataElementField(type='jn', required=False,
                                          _d="Umwandlung nach SEPA-Überweisung zulässig (nur wenn die BPD es erlauben)")


class HITIA1(FinTS3Segment):
    """Änderung terminierter SEPA-Instant-Überweisung rückmelden, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    task_id = DataElementField(type='an', max_length=99, _d="Auftragsidentifikation")
    task_id_old = DataElementField(type='an', max_length=99, required=False, _d="Auftragsidentifikation alt")
    sepa_c_code = DataElementField(type='code', max_length=2, required=False, _d="SEPA-C-Code")
    sepa_order_status = DataElementField(type='code', max_length=2, required=False, _d="Status SEPA-Auftrag")


class HITIAS1(ParameterSegment):
    """Terminierte SEPA-Instant-Überweisung ändern Parameter, version 1

    Source: FinTS Financial Transaction Services, Schnittstellenspezifikation,
    Messages -- Multibankfähige Geschäftsvorfälle """
    parameter = DataElementGroupField(type=ScheduledInstantTransferParameter1,
                                      _d="Parameter terminierte SEPA-Instant-Überweisung ändern")
