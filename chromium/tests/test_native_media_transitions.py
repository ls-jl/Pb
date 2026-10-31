"""Reject missing transition evidence; these fixtures do not prove playback."""
import unittest
from native_media_transitions import validate_transition_decode


class TransitionTests(unittest.TestCase):
    def test_actual_decode_must_continue_after_replacement(self):
        transitions={'pause':{'seconds':11.2,'after':{'paused':True}},'eos':{'ended':True,'endedEvents':1},'reload':{'sourceEpoch':1}}
        init='PenMppVideoDecoder initialized codec=H264 low_delay=0\n'
        log=init+'PenMppVideoDecoder frames=120\nPenMppVideoDecoder reset held=1\nPenMppVideoDecoder flushed frames=180\n'+init
        with self.assertRaises(AssertionError):validate_transition_decode(log,transitions)
        log+='PenMppVideoDecoder frames=120\n'
        self.assertTrue(validate_transition_decode(log,transitions)['verified'])
        with self.assertRaises(AssertionError):validate_transition_decode(log+'PenMppVideoDecoder failed stage=receive',transitions)
        with self.assertRaises(AssertionError):validate_transition_decode(log.replace('low_delay=0','low_delay=1'),transitions)


if __name__=='__main__':unittest.main()
