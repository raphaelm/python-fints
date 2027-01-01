import re

import pytest

from fints.client import NeedTANResponse
from fints.segments.auth import HITAN6

ALLOWED_TAG = re.compile(r'</?(?:br|p|b|i|u|ul|ol|li)>')


def challenge_html(challenge, structured=True):
    tan_request = HITAN6(tan_process='4', task_reference='1', challenge=challenge)
    return NeedTANResponse(None, tan_request, tan_request_structured=structured).challenge_html


def test_formatting_is_kept():
    text = '<p>Bitte <b>TAN</b> <i>eingeben</i><br>A &amp; B</p><ul><li><u>1</u></li></ul><ol><li>2</li></ol>'
    assert challenge_html(text) == text


@pytest.mark.parametrize('challenge, expected', [
    ('<BR/>a<br />b', '<br>a<br>b'),
    ('<b>open', '<b>open</b>'),
    ('<ul><li>1<li>2</ul>', '<ul><li>1</li><li>2</li></ul>'),
    ('a</b>', 'a'),
])
def test_tags_are_normalized(challenge, expected):
    assert challenge_html(challenge) == expected


@pytest.mark.parametrize('attribute', [
    'title="x"', 'lang="de"', 'class=x', 'style="color: red"', 'onclick="alert(1)"', "id='x'", 'title="a', '/onclick=x',
])
def test_attributes_are_removed(attribute):
    assert challenge_html('<p ' + attribute + '>a</p>') == '<p>a</p>'


@pytest.mark.parametrize('challenge, expected', [
    # Not HTML at all
    ('Betrag < 50 EUR & mehr', 'Betrag &lt; 50 EUR &amp; mehr'),
    ('Müller <info@example.org>', 'Müller &lt;info@example.org&gt;'),
    ('<b Betrag 50', '&lt;b Betrag 50'),
    ('5 <', '5 &lt;'),
    # Tags that are not allowed
    ('<script>alert(1)</script>', '&lt;script&gt;alert(1)&lt;/script&gt;'),
    ('<img src=x onerror=y>a', '&lt;img src=x onerror=y&gt;a'),
    ('<a href="x?a=1&amp;b=2">a</a>', '&lt;a href="x?a=1&amp;b=2"&gt;a&lt;/a&gt;'),
    ('<svg><style><b>a</b>', '&lt;svg&gt;&lt;style&gt;<b>a</b>'),
    ('<h1>a</h1>', '&lt;h1&gt;a&lt;/h1&gt;'),
    ('<!-- a -->b', '&lt;!-- a --&gt;b'),
    ('<![CDATA[a]]><?b?><!DOCTYPE c>', '&lt;![CDATA[a]]&gt;&lt;?b?&gt;&lt;!DOCTYPE c&gt;'),
    # Looks like an allowed tag, but is none
    ('<b@example.org>', '&lt;b@example.org&gt;'),
    ('<b\xa0Betrag 50 EUR>', '&lt;b&nbsp;Betrag 50 EUR&gt;'),
    # Escaped by the bank: stays text
    ('&lt;script&gt; &#60;b&#62;', '&lt;script&gt; &lt;b&gt;'),
    # An attribute without its closing quote must not swallow the text after it
    ('<p title=">Betrag 50 EUR</p>', '<p>Betrag 50 EUR</p>'),
])
def test_everything_else_is_shown_as_text(challenge, expected):
    assert challenge_html(challenge) == expected


@pytest.mark.parametrize('challenge, expected', [
    # Without a semicolon, or not a known name: an ampersand of the text, e.g. in a recipient's name
    ('KUNST&REGION GMBH', 'KUNST&amp;REGION GMBH'),
    ('SMITH&LTD', 'SMITH&amp;LTD'),
    ('MEIER&LTD; Betrag', 'MEIER&amp;LTD; Betrag'),
    ('A&notit;', 'A&amp;notit;'),
    ('x?a=1&copy=2', 'x?a=1&amp;copy=2'),
    ('A &amp', 'A &amp;amp'),
    ('&#60 &#x3C &#; &;', '&amp;#60 &amp;#x3C &amp;#; &amp;;'),
    # References
    ('A &amp; B &lt; C', 'A &amp; B &lt; C'),
    ('5 &euro; &#8364; &#x20AC; &#X20ac;', '5 € € € €'),
])
@pytest.mark.parametrize('structured', [True, False])
def test_only_complete_references_are_decoded(challenge, expected, structured):
    assert challenge_html(challenge, structured) == expected


@pytest.mark.parametrize('whitespace', [' ', '\t', '\n', '\f', '\r'])
def test_whitespace_in_tags(whitespace):
    assert challenge_html('<p' + whitespace + 'class=x>a</p' + whitespace + '>') == '<p>a</p>'


@pytest.mark.parametrize('challenge, expected', [
    ('Bitte <b>TAN</b> eingeben<br>', 'Bitte &lt;b&gt;TAN&lt;/b&gt; eingeben&lt;br&gt;'),
    ('<p title="x">A &amp; B', '&lt;p title="x"&gt;A &amp; B'),
])
def test_unstructured_challenge_has_no_tags(challenge, expected):
    assert challenge_html(challenge, structured=False) == expected


@pytest.mark.parametrize('part', ['<', '</', '<b', '<b ', '<b>', '<ul><li>', '<p title="', '<!--', '<svg><p><style>', '&', '&lt'])
@pytest.mark.parametrize('structured', [True, False])
def test_repeated_and_broken_markup(part, structured):
    html = challenge_html((part * 2048)[:2048], structured)
    assert '<' not in (ALLOWED_TAG.sub('', html) if structured else html)
