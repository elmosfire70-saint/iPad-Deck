# 실제 키 입력과 화면 변경 없이 버튼 매핑과 조절 범위를 검사한다.
import asyncio
import json
import plistlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, Mock, patch

import deck
import editor
from layout import prepare, read_layout, write_layout
from usb_test import inspect_page
from monitor import Monitor, Ramp, curve


class DeckTest(unittest.TestCase):
    def test_backup_restore_preview_and_conflict(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'buttons.json'
            backup = path.with_name('backup.json')
            original = {'홈': []}
            changed = {'홈': [['동영상', '▶', 'web', 'https://youtu.be/test']]}
            write_layout(path, original)
            with patch.object(editor, 'CONFIG', path):
                api = editor.Editor()
                api._window = Mock()
                api._window.create_file_dialog.return_value = (str(backup),)
                self.assertEqual(api.load(), original)
                self.assertTrue(api.backup(changed))
                self.assertEqual(api.restore(), changed)
                self.assertEqual(read_layout(path), original)
                path.touch()
                api.save(api.restore())
                self.assertEqual(read_layout(path), changed)
                write_layout(path, original)
                with self.assertRaises(ValueError):
                    api.save(changed)
                self.assertEqual(read_layout(path), original)

    def test_editor_save_and_reload(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'buttons.json'
            link = ['음악', '▶', 'web', 'https://youtu.be/example', '#223344']
            write_layout(path, {'홈': [None, link]})
            for bad in (['x', '!', 'web', 'file:///bad'], ['x', '!', 'page', '없는 메뉴'],
                        ['x', '!', 'keys', 'BAD'], link[:4] + ['red']):
                with self.assertRaises(ValueError):
                    write_layout(path, {'홈': [bad]})
            pages = read_layout(path)
            self.assertEqual(prepare(pages), [link[:4]])
            self.assertEqual(pages['홈'], [None, ['음악', '▶', 'tap', 0, '#223344']])

            async def evaluate(seq, expression):
                if seq == 1:
                    self.assertNotIn(link[3], expression)
                    pages, _, kinds = json.loads(expression.rsplit('.apply(null,', 1)[1][:-1])
                    self.assertEqual(kinds[pages['홈'][1][3]], 'web')
                    return True
                if seq == 2:
                    stamp = path.stat().st_mtime_ns
                    write_layout(path, {'홈': [['새 버튼', 'N', 'keys', 'CTRL+N']]})
                    deck.os.utime(path, ns=(stamp, stamp + 1000000000))
                    return []
                if seq == 3:
                    self.assertIn('새 버튼', expression)
                    return True
                raise asyncio.CancelledError

            with patch.object(deck, 'CONFIG', path), patch.object(deck, 'status') as status:
                with self.assertRaises(asyncio.CancelledError):
                    asyncio.run(deck.run(evaluate, Mock(), {}, Mock(), 0))
                status.assert_called_with('USB connected · layout updated')

    def test_out_of_order_pages(self):
        def frame(**args):
            return dict(WIRFinalMessageKey=plistlib.dumps(dict(__argument=args)))

        service = AsyncMock()
        service.recv_plist.side_effect = [
            frame(WIRApplicationDictionaryKey={
                'browser': dict(WIRApplicationBundleIdentifierKey='com.apple.mobilesafari'),
                'tab': dict(WIRHostApplicationIdentifierKey='browser')}),
            frame(WIRApplicationIdentifierKey='tab', WIRListingKey={
                '1': dict(WIRURLKey='about:blank', WIRPageIdentifierKey=1)}),
            frame(WIRApplicationIdentifierKey='browser', WIRListingKey={}),
        ]
        ready = AsyncMock()
        asyncio.run(inspect_page(service, ready))
        ready.assert_awaited_once()
        setup = plistlib.loads(service.send_plist.await_args.args[0]['WIRFinalMessageKey'])
        self.assertEqual(setup['__argument']['WIRApplicationIdentifierKey'], 'tab')

    def test_usb_detection(self):
        with patch.object(deck, 'status') as status, \
                patch.object(deck, 'select_device', side_effect=[None, Mock()]) as select, \
                patch('asyncio.sleep') as sleep:
            self.assertTrue(asyncio.run(deck.wait_for_usb()))
        select.assert_awaited_with(connection_type='USB')
        status.assert_called_once_with('Waiting: USB')
        sleep.assert_awaited_once_with(0.5)

    def test_boot_recovery(self):
        for responses, startup, expected in [
            ([], True, 0), ([None] * 30, True, 0), ([None] * 31, True, 1),
            ([None] * 70, True, 1), ([None] * 70, False, 0),
            ([None] * 30 + [ConnectionRefusedError(), None], True, 0),
        ]:
            with patch.object(deck, 'status'), patch('asyncio.sleep'), \
                    patch.object(deck, 'select_device', side_effect=responses + [Mock()]), \
                    patch.object(deck, 'restart_missing_ipad') as restart:
                asyncio.run(deck.wait_for_usb(startup))
                self.assertEqual(restart.call_count, expected)

    def test_recovery_target(self):
        with patch('win32com.client.Dispatch') as scheduler, \
                patch('ctypes.windll.cfgmgr32.CM_Locate_DevNodeW') as locate:
            task = scheduler.return_value.GetFolder.return_value.GetTask.return_value
            actions = task.Definition.Actions
            actions.Count = 1
            action = actions.Item.return_value
            action.Path = str(Path(deck.os.environ['ProgramFiles']) / 'iPadDeckUsbRecovery.exe')
            action.Arguments = r'"USB\OTHER\1234"'
            self.assertFalse(deck.restart_missing_ipad())
            locate.assert_not_called()
            action.Arguments = r'"USB\VID_05AC&PID_12AB\1234"'
            locate.return_value = 13
            self.assertFalse(deck.restart_missing_ipad())
            task.Run.assert_not_called()
            locate.return_value = 0
            self.assertTrue(deck.restart_missing_ipad())
            task.Run.assert_called_once_with(None)

    def test_reconnect(self):
        attempts = [ConnectionResetError(), SystemExit('Open Safari'), None]

        async def connect(ready):
            failure = attempts.pop(0)
            if failure:
                raise failure
            await ready(Mock())

        with patch.object(deck, 'wait_for_usb', new=AsyncMock(side_effect=[False, True])) as wait, \
                patch.object(deck, 'Monitor'), patch.object(deck, 'status'), \
                patch.object(deck, 'connect', connect), patch('asyncio.sleep') as sleep, \
                patch.object(deck, 'run', side_effect=asyncio.CancelledError) as run:
            with self.assertRaises(asyncio.CancelledError):
                asyncio.run(deck.serve())
            self.assertEqual([c.args for c in wait.await_args_list], [(True,), (False,)])
            self.assertEqual([c.args[0] for c in sleep.await_args_list], [0.5, 2, 0.5])
            run.assert_awaited_once()

    def test_layout(self):
        pages = json.loads((deck.ROOT / 'buttons.json').read_text(encoding='utf-8'))
        self.assertEqual(len(pages['홈']), 15)
        for page in pages.values():
            for item in page:
                if not item:
                    continue
                label, icon, kind, target = item[:4]
                if kind == 'page':
                    self.assertIn(target, [*pages, '화면 조절'])
                elif kind == 'keys':
                    self.assertTrue(deck.codes(target))
                else:
                    with patch('os.startfile') as launch, patch.object(Path, 'is_dir', return_value=True):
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

    def test_screen_brightness(self):
        base = Ramp(*([i * 257 for i in range(256)] * 3))
        with patch('win32api.EnumDisplayMonitors', return_value=[(0,)]), \
                patch.object(Monitor, 'gamma', return_value=base):
            m = Monitor()
        m.gamma = Mock(side_effect=lambda ramp: ramp)
        m.set('brightness', 0)
        self.assertEqual(m.gamma.call_args.args[0][255], 39321)
        m.set('gamma', 110)
        self.assertEqual(m.gamma.call_args.args[0][:], curve(base, 110, 0)[:])
        deck.dispatch(['brightness', 'reset'], [], m)
        self.assertEqual(m.gamma.call_args.args[0][:], curve(base, 110)[:])
        m.set('brightness', 100)
        self.assertGreater(m.gamma.call_args.args[0][128], curve(base, 110)[128])
        m.gamma.side_effect = [base, curve(base, 110, 100)]
        with self.assertRaises(OSError):
            m.set('brightness', 10)
        self.assertEqual(m.values, {'brightness': 100, 'gamma': 110})
        self.assertEqual(m.gamma.call_args.args[0][:], curve(base, 110, 100)[:])
        with patch('win32api.EnumDisplayMonitors', return_value=[]):
            self.assertEqual(Monitor().values, {})

    def test_speaker_only(self):
        hdmi = Mock(FriendlyName='LS32FG51x')
        speaker = Mock(FriendlyName='스피커(Sound BlasterX AE-5 Plus)', volume_percent=46)
        playing = Mock(ProcessId=1, State=1, InstanceIdentifier='music')
        paused = Mock(ProcessId=2, State=0, InstanceIdentifier='paused')
        system = Mock(ProcessId=0, State=1, InstanceIdentifier='system')
        muted = Mock(ProcessId=3, State=1, InstanceIdentifier='muted')
        volume = playing.SimpleAudioVolume
        volume.GetMasterVolume.return_value = 1.0
        volume.GetMute.return_value = False
        muted.SimpleAudioVolume.GetMute.return_value = True
        sessions = speaker.AudioSessionManager.GetSessionEnumerator.return_value
        sessions.GetCount.return_value = 4
        with patch.object(deck.AudioUtilities, 'GetAllDevices', return_value=[hdmi, speaker]) as outputs, \
                patch.object(deck, 'AudioSession', side_effect=[playing, paused, system, muted] * 8), \
                patch('win32api.keybd_event') as key:
            volume.SetMasterVolume.side_effect = lambda v, _: setattr(volume.GetMasterVolume, 'return_value', v)
            volume.SetMute.side_effect = lambda v, _: setattr(volume.GetMute, 'return_value', v)
            buttons = [['-', '-', 'keys', 'DOWNVOL'], ['+', '+', 'keys', 'UPVOL']]
            for bad in [-1, 101, 2.5, True, '50']:
                with self.assertRaises(ValueError):
                    deck.dispatch(['volume', bad], buttons, None)
            with self.assertRaises(ValueError):
                deck.dispatch(['volume', 50], [], None)
            self.assertEqual(deck.dispatch(['tap', 0], buttons, None), ['앱 95%', 'volume', 95])
            self.assertEqual(deck.dispatch(['tap', 1], buttons, None), ['앱 100%', 'volume', 100])
            for level in [0, 37, 100]:
                self.assertEqual(deck.dispatch(['volume', level], buttons, None),
                                 [f'앱 {level}%', 'level', level])
                self.assertAlmostEqual(volume.GetMasterVolume(), level / 100)
            self.assertEqual(speaker.volume_percent, 46)
            deck.action('keys', 'MUTE')
            self.assertTrue(volume.GetMute())
            playing.State = 0
            deck.action('keys', 'MUTE')
            self.assertFalse(volume.GetMute())
            for other in (system, paused, muted):
                other.SimpleAudioVolume.SetMute.assert_not_called()
                other.SimpleAudioVolume.SetMasterVolume.assert_not_called()
            hdmi.AudioSessionManager.GetSessionEnumerator.assert_not_called()
            speaker.EndpointVolume.SetMute.assert_not_called()
            muted.State = 0
            self.assertEqual(deck.dispatch(['tap', 1], buttons, None), ['재생 앱 없음', 'volume', None])
            outputs.return_value = [hdmi]
            with self.assertRaises(OSError):
                deck.action('keys', 'UPVOL')
            key.assert_not_called()
