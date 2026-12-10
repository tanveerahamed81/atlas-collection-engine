import asyncio
import unittest

from atlas_collector.contracts import CollectionError
from atlas_collector.terminal import TerminalScreen, TerminalSession
from atlas_collector.transport import ReplayReply, ReplaySession, SSHSession, _SSHChannel


class ScreenTests(unittest.TestCase):
    def test_split_utf8_ansi_and_backspace(self):
        screen = TerminalScreen()
        for chunk in (b'\x1b[3', b'2mcaf\xc3', b'\xa9\x1b[0m xx', b'\b \b\r\nNEXT#'):
            screen.feed(chunk)
        screen.finish()
        self.assertEqual(screen.text, 'café x\nNEXT#')

    def test_carriage_return_overwrites_and_erase_line(self):
        screen = TerminalScreen()
        screen.feed(b'abcdef\rxy\x1b[K\r\nTAB\tEND')
        self.assertEqual(screen.text, 'xy\nTAB     END')

    def test_osc_control_sequence_never_appears_in_display(self):
        screen = TerminalScreen()
        for chunk in (b'hello\x1b]title', b'secret\x1b', b'\\world'):
            screen.feed(chunk)
        self.assertEqual(screen.text, 'helloworld')


class TerminalTests(unittest.IsolatedAsyncioTestCase):
    async def session(self, fixtures, **kwargs):
        obj = ReplaySession(fixtures, settle_time=kwargs.pop('settle_time', .005), **kwargs)
        await obj.open()
        self.addAsyncCleanup(obj.close)
        return obj

    def read_ready_after(self, obj, marker):
        # Signal the next read only after the previous marked chunk has returned
        # to the terminal reader. Cancellation then observes a definite phase.
        waiting = asyncio.Event()
        original_read = obj.channel.read
        received = False
        async def observed_read(size=4096):
            nonlocal received
            if received:
                waiting.set()
            chunk = await original_read(size)
            if marker in chunk:
                received = True
            return chunk
        obj.channel.read = observed_read
        return waiting

    async def test_byte_capture_and_clean_presentation(self):
        obj = await self.session({'show version': [b'Cisco \x1b[32mIOS', b' XE\x1b[0m\r\nVersion 17.15.4']})
        result = await obj.execute('show version')
        self.assertEqual(result.status, 'success')
        self.assertEqual(result.text, 'Cisco IOS XE\nVersion 17.15.4')
        self.assertEqual(result.raw, b'show version\r\nCisco \x1b[32mIOS XE\x1b[0m\r\nVersion 17.15.4\r\nATLAS#')
        self.assertIn(b'Synthetic replay', obj.banner_raw)

    async def test_prompt_requires_exact_last_line(self):
        obj = await self.session({'show version': ['line contains ATLAS# here\r\n', 'OTHER#\r\nlast']})
        result = await obj.execute('show version')
        self.assertEqual(result.status, 'success')
        self.assertIn('OTHER#\nlast', result.text)

    async def test_provisional_prompt_drains_arriving_bytes(self):
        # Leave a margin above Windows' coarse timer tick. The fixture must
        # arrive within the quiet window; a 1ms/5ms race does not establish it.
        obj = await self.session({'show version': ReplayReply(
            (b'body\r\nATLAS#', b'\r\nmore data'), delays=(0, .01))},
            settle_time=.1)
        result = await obj.execute('show version')
        self.assertEqual(result.status, 'success')
        self.assertEqual(result.text, 'body\nATLAS#\nmore data')
        self.assertIn(b'ATLAS#\r\nmore data\r\nATLAS#', result.raw)

    async def test_split_pager_sends_one_space_per_page(self):
        obj = await self.session({'show ip arp': [b'first\r\n--Mo', b're--', b'\r\nsecond\r\n--More--', b'\r\nlast']})
        result = await obj.execute('show ip arp')
        self.assertEqual(result.status, 'success')
        self.assertEqual(result.pages, 2)
        self.assertEqual(obj.writes.count(b' '), 2)
        self.assertIn(b'--More--', result.raw)
        self.assertNotIn('--More--', result.text)
        self.assertIn('last', result.text)

    async def test_literal_pager_in_sentence_is_not_navigation(self):
        obj = await self.session({'show version': 'reference --More-- is text\r\nnext'})
        result = await obj.execute('show version')
        self.assertEqual(result.pages, 0)
        self.assertNotIn(b' ', obj.writes)
        self.assertIn('reference --More-- is text', result.text)

    async def test_page_limit_preserves_partial_and_invalidates(self):
        obj = await self.session({'show ip arp': ['first\r\n--More--','\r\nsecond']}, max_pages=0)
        result = await obj.execute('show ip arp')
        self.assertEqual((result.status, result.error), ('limit','page_limit'))
        self.assertIn(b'first', result.raw)
        self.assertEqual((await obj.execute('show version')).error, 'session_unavailable')
        self.assertEqual(obj.executed, ['show ip arp'])

    async def test_output_limit_retains_exact_received_prefix(self):
        obj = await self.session({'show version': b'x'*200}, max_bytes=64)
        result = await obj.execute('show version')
        self.assertEqual((result.status, result.error), ('limit','output_limit_truncated'))
        self.assertEqual(result.raw, (b'show version\r\n'+b'x'*200)[:64])
        self.assertEqual((await obj.execute('show version')).status,'disconnected')

    async def test_idle_timeout_retains_partial_without_next_command(self):
        obj = await self.session({'show version': ReplayReply((b'partial',), append_prompt=False)},
                                 idle_timeout=.02, command_timeout=.2)
        result = await obj.execute('show version')
        self.assertEqual((result.status,result.error),('timeout','idle_deadline'))
        self.assertIn(b'partial',result.raw)
        await obj.execute('show ip arp')
        self.assertEqual(obj.executed,['show version'])

    async def test_absolute_deadline_applies_to_trickle(self):
        obj = await self.session({'show version': ReplayReply((b'a',)*20,delays=(.004,)*20)},
                                 idle_timeout=.1,command_timeout=.025)
        result = await obj.execute('show version')
        self.assertEqual((result.status,result.error),('timeout','command_deadline'))
        self.assertGreater(len(result.raw),len(b'show version\r\n'))
        self.assertLess(len(result.raw),len(b'show version\r\n')+20)

    async def test_disconnect_retains_partial(self):
        obj = await self.session({'show version': ReplayReply((b'partial',),append_prompt=False,eof=True)})
        result = await obj.execute('show version')
        self.assertEqual((result.status,result.error),('disconnected','channel_eof'))
        self.assertIn('partial',result.text)

    async def test_cancelled_command_returns_partial_and_closes(self):
        obj = await self.session({'show version': ReplayReply((b'partial',),append_prompt=False)},
                                 idle_timeout=30,command_timeout=30)
        waiting = self.read_ready_after(obj, b'partial')
        task=asyncio.create_task(obj.execute('show version'))
        async with asyncio.timeout(5):
            await waiting.wait()
        self.assertTrue(task.cancel())
        result=await task
        self.assertEqual(result.status,'cancelled')
        self.assertIn(b'partial',result.raw)
        self.assertTrue(obj.channel._closed)
        self.assertEqual((await obj.execute('show version')).status,'disconnected')

    async def test_classifies_unsupported_and_denied_differently(self):
        obj=await self.session({'show mac-address':"% Invalid input detected at '^' marker.",
                                'show ip arp':'% Authorization failed.'})
        self.assertEqual((await obj.execute('show mac-address')).status,'unsupported')
        self.assertEqual((await obj.execute('show ip arp')).status,'denied')

    async def test_missing_fixture_explicit(self):
        obj=await self.session({})
        result=await obj.execute('show version')
        self.assertEqual((result.status,result.error),('unsupported','fixture_missing'))

    async def test_control_character_injection_rejected(self):
        obj=await self.session({})
        for command in ('show version\nreload','show version\rreload','show\x00version','show version\x1b'):
            with self.assertRaises(CollectionError):
                await obj.execute(command)
        self.assertEqual(obj.executed,[])

    async def test_commands_serialized_on_shared_stream(self):
        obj=await self.session({'show version':'one','show ip arp':'two'})
        results=await asyncio.gather(obj.execute('show version'),obj.execute('show ip arp'))
        self.assertEqual([r.text for r in results],['one','two'])
        self.assertEqual(obj.executed,['show version','show ip arp'])

    async def test_unsupported_cursor_motion_fails_closed(self):
        obj=await self.session({'show version':b'first\x1b[2Aoverwritten'})
        result=await obj.execute('show version')
        self.assertEqual((result.status,result.error),('desynchronized','unsupported_terminal_control'))
        self.assertIn(b'\x1b[2A',result.raw)
        self.assertEqual((await obj.execute('show version')).status,'disconnected')

    async def test_blocked_command_write_has_deadline(self):
        obj=await self.session({'show version':'unused'},command_timeout=.02)
        async def blocked(data):
            await asyncio.Event().wait()
        obj.channel.write=blocked
        result=await obj.execute('show version')
        self.assertEqual((result.status,result.error),('timeout','write_deadline'))
        self.assertFalse(obj._open)

    async def test_unrecognized_initial_prompt_never_sends_command(self):
        obj=ReplaySession({},prompt='shell$',settle_time=.005,idle_timeout=.02,connect_timeout=.1)
        self.addAsyncCleanup(obj.close)
        with self.assertRaises(CollectionError):
            await obj.open()
        self.assertEqual(obj.executed,[])

    async def test_cancellation_during_initial_prompt_propagates(self):
        obj=ReplaySession({},prompt='Password:',settle_time=.005,
                          idle_timeout=30,connect_timeout=30)
        self.addAsyncCleanup(obj.close)
        waiting = self.read_ready_after(obj, b'Password:')
        task=asyncio.create_task(obj.open())
        async with asyncio.timeout(5):
            await waiting.wait()
        self.assertTrue(task.cancel())
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(obj.channel._closed)
        self.assertFalse(obj._open)
        self.assertEqual(obj.executed,[])

    async def test_cancel_racing_completed_banner_read_propagates(self):
        # In Python 3.11, wait_for can swallow cancellation when its child read
        # completes in the same turn. Cancel exactly before returning its bytes.
        obj=ReplaySession({},prompt='Password:',settle_time=.005,idle_timeout=.1)
        self.addAsyncCleanup(obj.close)
        original_read = obj.channel.read
        async def racing_read(size=4096):
            chunk = await original_read(size)
            if b'Password:' in chunk:
                task.cancel()
            return chunk
        obj.channel.read = racing_read
        task=asyncio.create_task(obj.open())
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertIn(b'Password:', obj.banner_raw)
        self.assertTrue(obj.channel._closed)
        self.assertEqual(obj.executed,[])

    async def test_cancel_racing_completed_command_read_keeps_partial_bytes(self):
        obj=await self.session({'show version': ReplayReply((b'partial',),append_prompt=False)},
                               idle_timeout=.1)
        original_read = obj.channel.read
        async def racing_read(size=4096):
            chunk = await original_read(size)
            if b'partial' in chunk:
                task.cancel()
            return chunk
        obj.channel.read = racing_read
        task=asyncio.create_task(obj.execute('show version'))
        result=await task
        self.assertEqual(result.status,'cancelled')
        self.assertIn(b'partial',result.raw)
        self.assertTrue(obj.channel._closed)
        self.assertEqual((await obj.execute('show version')).status,'disconnected')

    async def test_cancel_during_process_cleanup_also_closes_connection(self):
        waiting = asyncio.Event()
        class Process:
            closed = False
            def close(self): self.closed = True
            async def wait_closed(self):
                waiting.set()
                await asyncio.Event().wait()
        class Connection:
            closed = False
            def close(self): self.closed = True
            async def wait_closed(self): return None
        process, connection = Process(), Connection()
        obj=SSHSession('192.0.2.1','test','unused',password='synthetic')
        obj.channel, obj._connection = _SSHChannel(process), connection
        task=asyncio.create_task(obj.close())
        async with asyncio.timeout(5):
            await waiting.wait()
        self.assertTrue(task.cancel())
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(process.closed)
        self.assertTrue(connection.closed)
        self.assertIsNone(obj._connection)

    async def test_cancel_during_connection_cleanup_propagates(self):
        waiting = asyncio.Event()
        class Connection:
            closed = False
            def close(self): self.closed = True
            async def wait_closed(self):
                waiting.set()
                await asyncio.Event().wait()
        connection = Connection()
        obj=SSHSession('192.0.2.1','test','unused',password='synthetic')
        obj._connection = connection
        task=asyncio.create_task(obj.close())
        async with asyncio.timeout(5):
            await waiting.wait()
        self.assertTrue(task.cancel())
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(connection.closed)
        self.assertIsNone(obj._connection)


if __name__=='__main__':
    unittest.main()
