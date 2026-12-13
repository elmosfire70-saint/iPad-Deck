# 실제 키 입력과 화면 변경 없이 버튼 매핑과 조절 범위를 검사한다.
import asyncio
import json
import unittest
from unittest.mock import Mock, patch

import deck
from monitor import Monitor, Ramp, curve


class DeckTest(unittest.TestCase):
    def test_reconnect(self):
        attempts = [ConnectionResetError(), SystemExit('Open Safari'), None]

        async def connect(ready):
            failure = attempts.pop(0)
            if failure:
                raise failure
            await ready(Mock())

        with patch.object(deck, 'Monitor') as monitor, patch.object(deck, 'status'), \
                patch.object(deck, 'connect', connect), patch('asyncio.sleep') as sleep, \
                patch.object(deck, 'run', side_effect=asyncio.CancelledError) as run:
            with self.assertRaises(asyncio.CancelledError):
                asyncio.run(deck.serve())
            self.assertEqual(sleep.await_count, 2)
            run.assert_awaited_once()
            monitor.return_value.close.assert_called_once()

    def test_layout(self):
        pages = json.loads((deck.ROOT / 'buttons.json').read_text(encoding='utf-8'))
        self.assertEqual(len(pages['홈']), 15)
        for page in pages.values():
            for label, icon, kind, target in page:
                if kind == 'page':
                    self.assertIn(target, [*pages, '화면 조절'])
                elif kind == 'keys':
                    self.assertTrue(deck.codes(target))
                else:
                    with patch('os.startfile') as launch:
                        deck.action(kind, target)
                        launch.assert_called_once()

    def test_keys(self):
        with patch('win32api.keybd_event') as key:
            deck.dispatch(['tap', 0], [['복사', 'C', 'keys', 'CTRL+C']], None)
            self.assertEqual([(c.args[0], c.args[2]) for c in key.call_args_list],
                             [(17, 0), (67, 0), (67, 2), (17, 2)])

    def test_limits(self):
        monitor = Monitor.__new__(Monitor)
        monitor.start = {'gamma': 100}
        for event in (['tap', -1], ['tap', True], ['app', 'cmd.exe'],
                      ['gamma', 136], ['gamma', 74], ['brightness', 0]):
            with self.assertRaises(ValueError):
                deck.dispatch(event, [], monitor)
        monitor.set = Mock()
        deck.dispatch(['gamma', 'reset'], [], monitor)
        monitor.set.assert_called_once_with('gamma', 100)

    def test_curve(self):
        base = Ramp(*([i * 257 for i in range(256)] * 3))
        self.assertEqual(curve(base, 100)[:], base[:])
        self.assertGreater(curve(base, 105)[128], base[128])
        self.assertLess(curve(base, 95)[128], base[128])
