"""Original byte-preserving terminal framing for a single interactive CLI.

Only the presentation view interprets ANSI, carriage returns and backspaces.
``raw`` is the received SSH channel data, including echo, prompt and pager bytes.
Prompt completion requires an exact learned final line and a short quiet period.
That is a framing heuristic: CLI streams have no cryptographic end-of-command
marker, and output which impersonates the prompt can remain ambiguous.
"""
from __future__ import annotations

import asyncio
import codecs
import math
import re
import time
from typing import Protocol

from .contracts import CollectionError, CommandResult


class ByteChannel(Protocol):
    async def read(self, size: int = 4096) -> bytes: ...
    async def write(self, data: bytes) -> None: ...
    async def close(self) -> None: ...


_PROMPT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.:/@()\[\] -]{0,158}[>#]")
_PAGER = re.compile(r"(?:--More--|-- More --|<--- More --->)[ \t]*$")
_UNSUPPORTED = re.compile(
    r"(?im)^\s*(?:%\s*)?(?:invalid input|unknown command|unrecognized command|"
    r"ambiguous command|incomplete command|syntax error)(?:\b|:)"
)
_DENIED = re.compile(
    r"(?im)^\s*(?:%\s*)?(?:authorization failed|command authorization failed|"
    r"permission denied|access denied|not authorized)(?:\b|:)"
)


class TerminalScreen:
    """Bounded-by-caller incremental UTF-8/ANSI display interpretation.

    Common CSI erase-line operations are supported. Cursor-addressing terminal
    applications are not supported and are never needed by the shipped profiles.
    """
    def __init__(self) -> None:
        self._decoder = codecs.getincrementaldecoder('utf-8')('replace')
        self.lines: list[str] = []
        self.current: list[str] = []
        self.cursor = 0
        self._escape = ''
        self._control = ''
        self.uncertain = False

    def feed(self, data: bytes) -> None:
        self._characters(self._decoder.decode(data, final=False))

    def finish(self) -> None:
        self._characters(self._decoder.decode(b'', final=True))

    def _characters(self, text: str) -> None:
        for char in text:
            if self._escape == 'esc':
                self._escape = 'csi' if char == '[' else ('osc' if char == ']' else '')
                if not self._escape:
                    self.uncertain = True
                self._control = ''
                continue
            if self._escape == 'csi':
                if '@' <= char <= '~':
                    if char == 'K':
                        mode = self._control or '0'
                        if mode == '0':
                            del self.current[self.cursor:]
                        elif mode == '1':
                            end = min(self.cursor + 1, len(self.current))
                            self.current[:end] = [' '] * end
                        elif mode == '2':
                            self.current.clear()
                            self.cursor = 0
                    elif char != 'm':
                        # Do not silently misrender cursor-addressed output.
                        self.uncertain = True
                    self._escape = ''
                    self._control = ''
                elif len(self._control) < 128:
                    self._control += char
                else:
                    self._escape = ''
                    self._control = ''
                    self.uncertain = True
                continue
            if self._escape == 'osc':
                if char == '\x07':
                    self._escape = ''
                elif char == '\x1b':
                    self._escape = 'osc_end'
                continue
            if self._escape == 'osc_end':
                self._escape = '' if char == '\\' else 'osc'
                continue
            if char == '\x1b':
                self._escape = 'esc'
            elif char == '\r':
                self.cursor = 0
            elif char == '\n':
                self.lines.append(''.join(self.current).rstrip())
                self.current.clear()
                self.cursor = 0
            elif char in ('\b', '\x7f'):
                self.cursor = max(0, self.cursor - 1)
            elif char == '\t':
                for _ in range(8 - (self.cursor % 8)):
                    self._put(' ')
            elif char >= ' ':
                self._put(char)

    def _put(self, char: str) -> None:
        if self.cursor >= len(self.current):
            self.current.extend(' ' for _ in range(self.cursor - len(self.current)))
            self.current.append(char)
        else:
            self.current[self.cursor] = char
        self.cursor += 1

    @property
    def tail(self) -> str:
        return ''.join(self.current).rstrip()

    @property
    def text(self) -> str:
        return '\n'.join([*self.lines, ''.join(self.current).rstrip()])


def _display(screen: TerminalScreen, command: str, prompt: str | None, complete: bool,
             pager_marks: list[tuple[int, int, str]]) -> str:
    lines = screen.text.split('\n')
    for line, offset, marker in reversed(pager_marks):
        if line < len(lines) and lines[line][offset:offset + len(marker)] == marker:
            lines[line] = lines[line][:offset] + lines[line][offset + len(marker):]
    if complete and prompt and lines and lines[-1].strip() == prompt:
        lines.pop()
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and lines[0].strip() in (command, (prompt or '') + command):
        lines.pop(0)
    # Only markers actually handled as navigation are removed from display.
    return '\n'.join(lines).strip('\n')


class TerminalSession:
    def __init__(
        self, channel: ByteChannel, *, command_timeout: float = 30,
        idle_timeout: float = 10, connect_timeout: float = 10,
        max_bytes: int = 2_000_000, max_pages: int = 100,
        settle_time: float = 0.03,
    ) -> None:
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                   and math.isfinite(v) and v > 0
                   for v in (command_timeout, idle_timeout, connect_timeout, settle_time)):
            raise ValueError('timeouts must be positive finite numbers')
        if not (0 < settle_time < min(command_timeout, idle_timeout, connect_timeout)):
            raise ValueError('settle_time must be positive and below all timeouts')
        if (isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1
                or isinstance(max_pages, bool) or not isinstance(max_pages, int) or max_pages < 0):
            raise ValueError('invalid terminal limits')
        self.channel = channel
        self.command_timeout = float(command_timeout)
        self.idle_timeout = float(idle_timeout)
        self.connect_timeout = float(connect_timeout)
        self.max_bytes, self.max_pages, self.settle_time = max_bytes, max_pages, settle_time
        self.prompt: str | None = None
        self.banner_raw = b''
        self._open = False
        self._lock = asyncio.Lock()

    async def open(self) -> None:
        if self._open:
            return
        result = await self._receive('', learn=True)
        self.banner_raw = result.raw
        if result.status == 'cancelled':
            await self.close()
            raise asyncio.CancelledError
        if result.status != 'success' or self.prompt is None:
            await self.close()
            raise CollectionError('prompt_' + (result.error or result.status),
                                  retryable=result.status in ('timeout', 'disconnected'))
        self._open = True

    async def execute(self, command: str) -> CommandResult:
        if not isinstance(command, str) or not command or len(command) > 1024 or any(ord(c) < 32 or ord(c) == 127 for c in command):
            raise CollectionError('invalid_command')
        # The interactive stream cannot correlate concurrent commands.
        async with self._lock:
            if not self._open or self.prompt is None:
                return CommandResult(command, 'disconnected', b'', '', error='session_unavailable')
            started_at = time.monotonic()
            try:
                # Same-task timeouts avoid Python 3.11 wait_for swallowing an
                # external cancellation when a child operation finishes at once.
                async with asyncio.timeout(self.command_timeout):
                    await self.channel.write(command.encode('utf-8') + b'\n')
            except asyncio.TimeoutError:
                await self.close()
                return CommandResult(command, 'timeout', b'', '',
                                     round((time.monotonic() - started_at) * 1000), error='write_deadline')
            except asyncio.CancelledError:
                await self.close()
                return CommandResult(command, 'cancelled', b'', '', error='cancelled')
            except Exception:
                await self.close()
                return CommandResult(command, 'disconnected', b'', '', error='channel_write_failed')
            result = await self._receive(command, started_at=started_at)
            if result.status in ('timeout', 'disconnected', 'limit', 'cancelled', 'desynchronized'):
                await self.close()
            return result

    async def _receive(self, command: str, *, learn: bool = False,
                       started_at: float | None = None) -> CommandResult:
        start = time.monotonic() if started_at is None else started_at
        deadline = start + (self.connect_timeout if learn else self.command_timeout)
        last_data = start
        screen = TerminalScreen()
        raw = bytearray()
        pages = 0
        acknowledged_marker: tuple[int, str] | None = None
        pager_marks: list[tuple[int, int, str]] = []
        candidate: str | None = None
        candidate_since: float | None = None
        status, error = 'success', None
        complete = False
        try:
            while True:
                now = time.monotonic()
                tail = screen.tail
                candidate_now = tail if (bool(_PROMPT.fullmatch(tail)) if learn else tail == self.prompt) else None
                if candidate_now != candidate:
                    candidate, candidate_since = candidate_now, now if candidate_now else None
                if now >= deadline:
                    status, error = 'timeout', 'command_deadline' if not learn else 'connect_deadline'
                    break
                if candidate is not None and candidate_since is not None and now - candidate_since >= self.settle_time:
                    if learn:
                        self.prompt = candidate
                    complete = True
                    break
                if now - last_data >= self.idle_timeout:
                    status, error = 'timeout', 'idle_deadline'
                    break
                wait = min(deadline - now, self.idle_timeout - (now - last_data))
                if candidate is not None and candidate_since is not None:
                    wait = min(wait, self.settle_time - (now - candidate_since))
                try:
                    async with asyncio.timeout(max(0.000001, wait)):
                        chunk = await self.channel.read(4096)
                except asyncio.TimeoutError:
                    continue
                if not chunk:
                    if candidate is not None and not learn:
                        complete = True
                        # A final full prompt is evidence of completion, but the
                        # channel cannot support another command after EOF.
                        self._open = False
                    else:
                        status, error = 'disconnected', 'channel_eof'
                    break
                last_data = time.monotonic()
                # Any new bytes restart the quiescence interval, even when an
                # ANSI sequence leaves the rendered prompt unchanged.
                candidate_since = last_data if candidate else None
                room = self.max_bytes - len(raw)
                accepted = chunk[:room]
                raw.extend(accepted)
                screen.feed(accepted)
                if screen.uncertain:
                    status, error = 'desynchronized', 'unsupported_terminal_control'
                    break
                if len(chunk) > room:
                    status, error = 'limit', 'output_limit_truncated'
                    break
                marker = _PAGER.search(screen.tail)
                marker_id = (len(screen.lines), screen.tail) if marker else None
                if marker and marker_id != acknowledged_marker:
                    if pages >= self.max_pages:
                        status, error = 'limit', 'page_limit'
                        break
                    pages += 1
                    acknowledged_marker = marker_id
                    pager_marks.append((len(screen.lines), marker.start(), marker.group(0)))
                    async with asyncio.timeout(max(.000001, min(deadline - time.monotonic(), self.idle_timeout))):
                        await self.channel.write(b' ')
                elif not marker:
                    acknowledged_marker = None
        except asyncio.TimeoutError:
            status, error = 'timeout', 'pager_write_deadline'
        except asyncio.CancelledError:
            status, error = 'cancelled', 'cancelled'
        except Exception:
            status, error = 'disconnected', 'channel_read_failed'
        screen.finish()
        text = _display(screen, command, self.prompt, complete, pager_marks)
        if status == 'success' and not learn:
            if _DENIED.search(text):
                status, error = 'denied', 'command_denied'
            elif _UNSUPPORTED.search(text):
                status, error = 'unsupported', 'command_unsupported'
        return CommandResult(command, status, bytes(raw), text,
                             round((time.monotonic() - start) * 1000), pages, error)

    async def close(self) -> None:
        self._open = False
        try:
            await self.channel.close()
        except Exception:
            pass
