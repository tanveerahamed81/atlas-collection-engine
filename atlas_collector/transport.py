"""Transport implementations. Replay uses the same terminal reader as live SSH.

AsyncSSH is optional and imported only when a live session opens. Host-key
verification is mandatory. Credentials are never embedded in command evidence.
"""
from __future__ import annotations

import asyncio
import ipaddress
import time
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Mapping, Sequence

from .contracts import CollectionError, CommandResult
from .terminal import TerminalSession, TerminalScreen, _PAGER


class _SSHChannel:
    def __init__(self, process) -> None:
        self.process = process

    async def read(self, size: int = 4096) -> bytes:
        return await self.process.stdout.read(size)

    async def write(self, data: bytes) -> None:
        self.process.stdin.write(data)
        await self.process.stdin.drain()

    async def close(self) -> None:
        self.process.close()
        try:
            async with asyncio.timeout(2):
                await self.process.wait_closed()
        except Exception:
            pass


class _UnavailableChannel:
    async def read(self, size: int = 4096) -> bytes:
        return b''
    async def write(self, data: bytes) -> None:
        raise OSError('not open')
    async def close(self) -> None:
        return None


class SSHSession(TerminalSession):
    """One scoped IP, one authenticated SSH connection, one interactive shell.

    No trust-on-first-use, SSH agent, ambient key discovery, Telnet fallback,
    automatic privilege escalation, or password-prompt guessing is performed.
    Supply a known_hosts file populated through your own trusted process.
    """
    def __init__(self, address: str, username: str, known_hosts: str | Path,
                 password: str | None = None, client_keys: Sequence[str] | None = None,
                 port: int = 22, **limits) -> None:
        super().__init__(_UnavailableChannel(), **limits)
        try:
            self.address = str(ipaddress.ip_address(address))
        except ValueError as exc:
            raise CollectionError('address_must_be_ip_literal') from exc
        if not username or any(ord(c) < 32 for c in username):
            raise CollectionError('invalid_username')
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise CollectionError('invalid_port')
        self.username, self.port = username, port
        self.known_hosts = Path(known_hosts)
        self._password = password
        self._client_keys = list(client_keys or [])
        self._connection = None

    async def open(self) -> None:
        if self._open:
            return
        if not self.known_hosts.is_file():
            raise CollectionError('known_hosts_required')
        if not self._password and not self._client_keys:
            raise CollectionError('credential_required')
        try:
            import asyncssh
        except ImportError as exc:
            raise CollectionError('ssh_dependency_missing') from exc
        try:
            async with asyncio.timeout(self.connect_timeout):
                self._connection = await asyncssh.connect(
                    self.address, port=self.port, username=self.username,
                    password=self._password, client_keys=self._client_keys,
                    known_hosts=str(self.known_hosts), agent_path=None, config=None,
                    public_key_auth=bool(self._client_keys),
                    password_auth=self._password is not None,
                    kbdint_auth=False, encoding=None,
                    connect_timeout=self.connect_timeout, login_timeout=self.connect_timeout,
                )
            async with asyncio.timeout(self.connect_timeout):
                process = await self._connection.create_process(
                    term_type='vt100', term_size=(160, 48), encoding=None,
                )
            self.channel = _SSHChannel(process)
            await super().open()
        except asyncio.CancelledError:
            await self.close()
            raise
        except asyncssh.HostKeyNotVerifiable as exc:
            await self.close()
            raise CollectionError('host_key_untrusted') from None
        except asyncssh.PermissionDenied as exc:
            await self.close()
            raise CollectionError('authentication_failed') from None
        except (asyncio.TimeoutError, TimeoutError):
            await self.close()
            raise CollectionError('connect_timeout', retryable=True) from None
        except CollectionError:
            await self.close()
            raise
        except OSError:
            await self.close()
            raise CollectionError('connection_failed', retryable=True) from None
        except asyncssh.Error:
            await self.close()
            raise CollectionError('ssh_negotiation_failed') from None

    async def close(self) -> None:
        connection, self._connection = self._connection, None
        try:
            await super().close()
        finally:
            # External cancellation during process cleanup must still initiate
            # connection closure and propagate to the caller.
            if connection is not None:
                connection.close()
                try:
                    async with asyncio.timeout(2):
                        await connection.wait_closed()
                except Exception:
                    pass


@dataclass(frozen=True)
class ReplayReply:
    """Synthetic body fragments with optional timing and failure conditions.

    ``chunks`` contain command output body bytes. Echo and final prompt are
    appended automatically unless disabled. ``delays`` are per-body-chunk
    delays in seconds. A pager at the rendered tail blocks later chunks until
    the collector sends a space, matching an interactive device.
    """
    chunks: tuple[bytes | str, ...]
    delays: tuple[float, ...] = ()
    echo: bool = True
    append_prompt: bool = True
    eof: bool = False


class ReplayChannel:
    def __init__(self, fixtures: Mapping, prompt: str) -> None:
        self.fixtures = dict(fixtures)
        self.prompt = prompt
        self.executed: list[str] = []
        self.writes: list[bytes] = []
        self._ready: deque[tuple[float, bytes]] = deque()
        self._remainder = b''
        self._pending: deque[tuple[float, bytes]] = deque()
        self._event = asyncio.Event()
        self._closed = False
        self._eof = False
        self._eof_after_pending = False
        self._response_screen = TerminalScreen()
        self._enqueue(b'Synthetic replay fixture\r\n' + prompt.encode())

    def _enqueue(self, data: bytes, delay: float = 0) -> None:
        base = self._ready[-1][0] if self._ready else time.monotonic()
        self._ready.append((max(base, time.monotonic()) + delay, data))
        self._event.set()

    async def read(self, size: int = 4096) -> bytes:
        if self._remainder:
            part, self._remainder = self._remainder[:size], self._remainder[size:]
            return part
        while True:
            if self._ready:
                due, data = self._ready[0]
                await asyncio.sleep(max(0, due - time.monotonic()))
                self._ready.popleft()
                # An empty synthetic body fragment is not a channel EOF.
                # Preserve its delay, then read the following prompt or chunk.
                # Disconnects are represented by ReplayReply.eof or close().
                if not data:
                    continue
                part, self._remainder = data[:size], data[size:]
                return part
            if self._closed or self._eof:
                return b''
            self._event.clear()
            await self._event.wait()

    def _release(self) -> None:
        while self._pending:
            delay, data = self._pending.popleft()
            self._enqueue(data, delay)
            self._response_screen.feed(data)
            if _PAGER.search(self._response_screen.tail):
                return
        if self._eof_after_pending:
            self._eof = True
            self._event.set()

    async def write(self, data: bytes) -> None:
        if self._closed or self._eof:
            raise OSError('closed replay channel')
        self.writes.append(data)
        if data == b' ':
            self._release()
            return
        command = data.decode('utf-8').strip('\r\n')
        self.executed.append(command)
        fixture = self.fixtures.get(command, "% Invalid input detected at '^' marker.")
        if isinstance(fixture, ReplayReply):
            reply = fixture
        elif isinstance(fixture, (str, bytes)):
            reply = ReplayReply((fixture,))
        else:
            reply = ReplayReply(tuple(fixture))
        self._response_screen = TerminalScreen()
        self._pending.clear()
        if reply.echo:
            self._pending.append((0, command.encode() + b'\r\n'))
        for i, chunk in enumerate(reply.chunks):
            body = chunk.encode() if isinstance(chunk, str) else chunk
            self._pending.append((reply.delays[i] if i < len(reply.delays) else 0, body))
        if reply.append_prompt:
            self._pending.append((0, b'\r\n' + self.prompt.encode()))
        self._eof_after_pending = reply.eof
        self._release()

    async def close(self) -> None:
        self._closed = True
        self._ready.clear()
        self._pending.clear()
        self._remainder = b''
        self._event.set()


class ReplaySession(TerminalSession):
    def __init__(self, fixtures: Mapping, prompt: str = 'ATLAS#', **limits) -> None:
        channel = ReplayChannel(fixtures, prompt)
        super().__init__(channel, **limits)
        self.executed = channel.executed
        self.writes = channel.writes
        self.fixtures = dict(fixtures)

    async def execute(self, command: str) -> CommandResult:
        result = await super().execute(command)
        if command not in self.fixtures and result.status == 'unsupported':
            return replace(result, error='fixture_missing')
        return result
