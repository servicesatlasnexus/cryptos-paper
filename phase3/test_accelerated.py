import copy
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import accelerated as a

SPEC = dict(tick_size='0.001', lot_decimals=8, ordermin='0.1', costmin='0.5', status='online')


class AcceleratedTest(unittest.TestCase):
    def test_roundtrip_and_terminal(self):
        start = a.initial()
        bought = a.transition(start, 30, 1800000000, SPEC, '100', 'workflow_dispatch')
        self.assertEqual(start['phase'], 'ARMED')
        self.assertEqual(bought['phase'], 'OPEN')
        self.assertEqual(bought['portfolio']['trades'], 0)
        # Independent cost reconciliation against the same public reference prices.
        q = bought['portfolio']['position']['qty']
        self.assertAlmostEqual(bought['portfolio']['cash'], start['portfolio']['cash'] - q*30*1.001*1.008)
        for sell in (20, 35):
            done = a.transition(bought, sell, 1800003600, SPEC, '101', 'workflow_dispatch')
            net = q*(sell*.999*.992-30*1.001*1.008)
            self.assertAlmostEqual(done['portfolio']['realized'], net)
            self.assertAlmostEqual(done['portfolio']['cash'], start['portfolio']['cash'] + net)
            self.assertEqual(done['phase'], 'DONE')
            self.assertFalse(done['enabled'])
            self.assertIsNone(done['portfolio']['position'])
            self.assertEqual(done['portfolio']['trades'], 1)
            self.assertEqual(done, a.transition(done, 40, 1800007200, SPEC, '102', 'schedule'))

    def test_distinct_runs_and_restart(self):
        bought = a.transition(a.initial(), 30, 1800000000, SPEC, '100', 'schedule')
        restored = json.loads(json.dumps(bought))
        self.assertEqual(restored, a.transition(restored, 32, 1800003600, SPEC, '100', 'schedule'))
        self.assertEqual(restored, a.transition(restored, 32, 1800000100, SPEC, '101', 'workflow_dispatch'))
        done = a.transition(restored, 32, 1800003600, SPEC, '102', 'workflow_dispatch')
        self.assertEqual([e['trade']['type'] for e in done['events']], ['BUY', 'SELL'])

    def test_persist_restart_and_no_network_after_done(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            (root/'etat.json').write_text(json.dumps(a.initial()))
            for run_id, now in [('100', 1800000000), ('101', 1800003600)]:
                with patch.dict('os.environ', GITHUB_ACTIONS='true', GITHUB_RUN_ID=run_id,
                                GITHUB_RUN_ATTEMPT='1', GITHUB_EVENT_NAME='workflow_dispatch'), \
                     patch.object(a, 'observe', return_value=(30, now, SPEC)), patch('builtins.print'):
                    a.execute(root)
            saved = (root/'etat.json').read_bytes()
            with patch.object(a, 'observe', side_effect=AssertionError('No API after DONE')), patch('builtins.print'):
                a.execute(root)
            self.assertEqual(saved, (root/'etat.json').read_bytes())
            self.assertEqual(len((root/'journal.jsonl').read_text().splitlines()), 2)

    def test_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(FileNotFoundError):
                a.execute(pathlib.Path(temp))
        state = a.initial()
        for price in (0, float('nan'), -1):
            with self.assertRaises(ValueError):
                a.transition(state, price, 1800000000, SPEC, '100', 'schedule')
        offline = copy.deepcopy(SPEC); offline['status'] = 'cancel_only'
        with self.assertRaises(ValueError):
            a.transition(state, 30, 1800000000, offline, '100', 'schedule')
        self.assertEqual(state, a.initial())


if __name__ == '__main__':
    unittest.main()
