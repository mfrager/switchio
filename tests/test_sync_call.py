# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""
Tests for synchronous call helper
"""
import time
import pytest
from switchio import sync_caller
from switchio.apps.players import TonePlay, PlayRec


def test_toneplay(fsip, fssip_host):
    '''Test the synchronous caller with a simple toneplay
    '''
    with sync_caller(fsip, apps={"TonePlay": TonePlay}, sip_host=fssip_host) as caller:
        # have the external prof call itself by default
        assert 'TonePlay' in caller.app_names
        sess, waitfor = caller(
            "doggy@{}:{}".format(caller.client.sip_host, 5080),
            'TonePlay',
            timeout=3,
        )
        assert sess.is_outbound()
        time.sleep(1)
        sess.hangup()
        time.sleep(0.1)
        assert caller.client.listener.count_calls() == 0


@pytest.mark.skip(reason='FS 1.6+ bug in record events')
def test_playrec(fsip, fssip_host):
    '''Test the synchronous caller with a simulated conversation using the the
    `PlayRec` app. Currently this test does no audio checking but merely
    verifies the callback chain is invoked as expected.
    '''
    with sync_caller(fsip, apps={"PlayRec": PlayRec}, sip_host=fssip_host) as caller:
        # have the external prof call itself by default
        caller.apps.PlayRec['PlayRec'].rec_rate = 1
        sess, waitfor = caller(
            "doggy@{}:{}".format(caller.client.sip_host, 5080),
            'PlayRec',
            timeout=10,
        )
        waitfor(sess, 'recorded', timeout=15)
        waitfor(sess.call.get_peer(sess), 'recorded', timeout=15)
        assert sess.call.vars['record']
        time.sleep(1)
        assert sess.hungup


def test_alt_call_tracking_header(fsip, fssip_host):
    '''Test that an alternate `EventListener.call_tracking_header` (in this
    case using the 'Caller-Destination-Number' channel variable) can be used
    to associate sessions into calls.
    '''
    with sync_caller(fsip, sip_host=fssip_host) as caller:
        # use the destination number as the call association var
        caller.client.listener.call_tracking_header = 'Caller-Destination-Number'
        dest = 'doggy'
        # have the external prof call itself by default
        sess, waitfor = caller(
            "{}@{}:{}".format(dest, caller.client.sip_host, 5080),
            'TonePlay',  # the default app
            timeout=3,
        )
        assert sess.is_outbound()
        # FS may omit ``Caller-Destination-Number`` on the first event(s) or
        # deliver the inbound leg slightly later; poll instead of a fixed sleep.
        listener = caller.client.listener
        deadline = time.time() + 10.0
        call = None
        while time.time() < deadline:
            if dest in listener.calls:
                call = listener.calls[dest]
                if call.last is not None and call.first is sess:
                    break
            time.sleep(0.05)
        assert call is not None, (
            "expected a call keyed by {!r}; have {!r}"
            .format(dest, tuple(listener.calls.keys())))
        assert call.first is sess
        assert call.last is not None
        call.hangup()
        deadline = time.time() + 5.0
        while time.time() < deadline and listener.count_calls() > 0:
            time.sleep(0.05)
        assert listener.count_calls() == 0


def test_untracked_call(fsip, fssip_host):
    with sync_caller(fsip, sip_host=fssip_host) as caller:
        # use an invalid chan var for call tracking
        caller.client.listener.call_tracking_header = 'doggypants'
        # have the external prof call itself by default
        sess, waitfor = caller(
            "{}@{}:{}".format('jonesy', caller.client.sip_host, 5080),
            'TonePlay',  # the default app
            timeout=3,
        )
        # calls should be created for both inbound and outbound sessions
        # since our tracking variable is nonsense
        l = caller.client.listener
        # assert len(l.sessions) == len(l.calls) == 2
        assert l.count_sessions() == l.count_calls() == 2
        sess.hangup()
        time.sleep(0.1)
        # no calls or sessions should be active
        assert l.count_sessions() == l.count_calls() == 0
        assert not l.sessions and not l.calls
