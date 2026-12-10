import asyncio
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from atlas_collector.contracts import CollectionError
from atlas_collector.transport import ReplayReply, ReplaySession, SSHSession


class ReplayEmptyResponseTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_body_completes_at_the_learned_prompt(self):
        session = ReplaySession({'terminal length 0': ''}, settle_time=.005)
        self.addAsyncCleanup(session.close)
        await session.open()
        result = await session.execute('terminal length 0')
        self.assertEqual(result.status, 'success')
        self.assertEqual(result.text.strip(), '')
        self.assertIn(b'terminal length 0', result.raw)
        self.assertTrue(result.raw.endswith(b'ATLAS#'))

    async def test_empty_fragments_do_not_truncate_a_following_body(self):
        session = ReplaySession({'show example': ReplayReply((b'', b'record one\n', b'', b'record two\n'))},
                                settle_time=.005)
        self.addAsyncCleanup(session.close)
        await session.open()
        result = await session.execute('show example')
        self.assertEqual(result.status, 'success')
        self.assertIn('record one', result.text)
        self.assertIn('record two', result.text)

    async def test_explicit_eof_still_disconnects_without_a_prompt(self):
        session = ReplaySession({'show example': ReplayReply((b'',), append_prompt=False, eof=True)},
                                settle_time=.005)
        self.addAsyncCleanup(session.close)
        await session.open()
        result = await session.execute('show example')
        self.assertEqual(result.status, 'disconnected')


class ConfigurationTests(unittest.IsolatedAsyncioTestCase):
    async def test_host_trust_file_required_before_network(self):
        obj = SSHSession('192.0.2.1','test',Path('/nonexistent-atlas-known-hosts'),password='test')
        with self.assertRaisesRegex(CollectionError,'known_hosts_required'):
            await obj.open()

    async def test_dns_name_rejected_at_transport_boundary(self):
        with self.assertRaisesRegex(CollectionError,'address_must_be_ip_literal'):
            SSHSession('example.invalid','test',Path('/tmp/test'),password='test')

    async def test_no_ambient_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            hosts = Path(tmp)/'known_hosts'
            hosts.write_text('')
            obj = SSHSession('192.0.2.1','test',hosts)
            with self.assertRaisesRegex(CollectionError,'credential_required'):
                await obj.open()

    async def test_nonfinite_limits_and_invalid_port_rejected(self):
        for kwargs in ({'command_timeout':float('nan')},{'idle_timeout':float('inf')},
                       {'max_bytes':1.5},{'max_pages':True},{'port':0},{'port':True}):
            with self.assertRaises((ValueError,CollectionError)):
                SSHSession('192.0.2.1','test','/tmp/not-read',password='test',**kwargs)


@unittest.skipUnless(importlib.util.find_spec('asyncssh'), 'optional AsyncSSH dependency not installed')
class LoopbackSSHTests(unittest.IsolatedAsyncioTestCase):
    """Real SSH handshakes against a temporary local emulator; no device access."""
    async def asyncSetUp(self):
        import asyncssh
        self.asyncssh=asyncssh
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.key=asyncssh.generate_private_key('ssh-ed25519')
        self.seen=[]
        self.active=[]
        outer=self

        class Server(asyncssh.SSHServer):
            def begin_auth(self, username): return True
            def password_auth_supported(self): return True
            def validate_password(self, username, password):
                return username == 'collector' and password == 'synthetic-test-only'

        async def handle(process):
            outer.active.append(process)
            process.stdout.write(b'Authorized local synthetic SSH emulator\r\nLAB#')
            try:
                while True:
                    line=await process.stdin.readline()
                    if not line: break
                    command=line.strip().decode()
                    outer.seen.append(command)
                    process.stdout.write(line.rstrip(b'\r\n')+b'\r\n')
                    if command == 'show version':
                        process.stdout.write(b'Cisco IOS XE Software, Version 17.15.4\r\nLAB#')
                    elif command == 'show ip arp':
                        process.stdout.write(b'partial output')
                    else:
                        process.stdout.write(b"% Invalid input detected at '^' marker.\r\nLAB#")
            except (asyncssh.Error, asyncio.CancelledError):
                pass
            finally:
                process.close()

        self.server=await asyncssh.create_server(Server,'127.0.0.1',0,
            server_host_keys=[self.key], process_factory=handle,encoding=None,line_editor=False)
        self.port=self.server.get_port()
        self.hosts=Path(self.temp.name)/'known_hosts'
        self.hosts.write_bytes(f'[127.0.0.1]:{self.port} '.encode()+self.key.export_public_key())
        self.addAsyncCleanup(self.stop)

    async def stop(self):
        for process in self.active: process.close()
        self.server.close()
        await self.server.wait_closed()

    def session(self,**kwargs):
        result=SSHSession('127.0.0.1','collector',self.hosts,password='synthetic-test-only',
                          port=self.port,settle_time=.005,**kwargs)
        self.addAsyncCleanup(result.close)
        return result

    async def test_real_handshake_prompt_and_capture(self):
        obj=self.session()
        await obj.open()
        result=await obj.execute('show version')
        self.assertEqual(result.status,'success')
        self.assertEqual(result.text,'Cisco IOS XE Software, Version 17.15.4')
        self.assertIn(b'show version\r\n',result.raw)
        self.assertEqual(self.seen,['show version'])
        self.assertIn(b'Authorized local',obj.banner_raw)
        self.assertNotIn(b'synthetic-test-only',result.raw+obj.banner_raw)

    async def test_unknown_key_rejected_before_command(self):
        self.hosts.write_text('')
        obj=self.session()
        with self.assertRaisesRegex(CollectionError,'host_key_untrusted'):
            await obj.open()
        self.assertEqual(self.seen,[])

    async def test_changed_key_rejected_before_command(self):
        wrong=self.asyncssh.generate_private_key('ssh-ed25519')
        self.hosts.write_bytes(f'[127.0.0.1]:{self.port} '.encode()+wrong.export_public_key())
        obj=self.session()
        with self.assertRaisesRegex(CollectionError,'host_key_untrusted'):
            await obj.open()
        self.assertEqual(self.seen,[])

    async def test_auth_failure_is_explicit(self):
        obj=SSHSession('127.0.0.1','collector',self.hosts,password='wrong',port=self.port)
        self.addAsyncCleanup(obj.close)
        with self.assertRaisesRegex(CollectionError,'authentication_failed'):
            await obj.open()
        self.assertEqual(self.seen,[])

    async def test_timeout_closes_real_channel_and_retains_bytes(self):
        obj=self.session(command_timeout=.1,idle_timeout=.02)
        await obj.open()
        result=await obj.execute('show ip arp')
        self.assertEqual(result.status,'timeout')
        self.assertIn(b'partial output',result.raw)
        self.assertEqual((await obj.execute('show version')).status,'disconnected')
        self.assertEqual(self.seen,['show ip arp'])

    async def test_connect_disables_ambient_config_and_agent(self):
        original=self.asyncssh.connect
        observed={}
        def wrapped(*args,**kwargs):
            observed.update(kwargs)
            return original(*args,**kwargs)
        with patch.object(self.asyncssh,'connect',side_effect=wrapped):
            obj=self.session()
            await obj.open()
        self.assertIsNone(observed['config'])
        self.assertIsNone(observed['agent_path'])
        self.assertEqual(observed['client_keys'],[])
        self.assertFalse(observed['public_key_auth'])
        self.assertFalse(observed['kbdint_auth'])


if __name__=='__main__':
    unittest.main()
