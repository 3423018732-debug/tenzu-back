# Copyright (C) 2026 BIRU
#
# This file is part of Tenzu.
#
# Tenzu is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
#
# You can contact BIRU at ask@biru.sh

import asyncio

import orjson
import pytest

from stories.stories.services.blocknote import (
    BlockNoteConverter,
    BlockNoteEmptyOutputError,
    BlockNoteScriptError,
)


class _FakeStream:
    def __init__(self, *, readline_result=b"", write_error=None, drain_error=None):
        self._readline_result = readline_result
        self._write_error = write_error
        self._drain_error = drain_error
        self.written = []
        self.closed = False

    def write(self, data):
        self.written.append(data)
        if self._write_error is not None:
            raise self._write_error

    async def drain(self):
        if self._drain_error is not None:
            raise self._drain_error

    def close(self):
        self.closed = True

    async def readline(self):
        if isinstance(self._readline_result, BaseException):
            raise self._readline_result
        return self._readline_result


class _FakeProcess:
    def __init__(
        self,
        *,
        stdout_result=b"",
        stderr_result=b"",
        write_error=None,
        drain_error=None,
        returncode=None,
        communicate_results=None,
    ):
        self.stdin = _FakeStream(write_error=write_error, drain_error=drain_error)
        self.stdout = _FakeStream(readline_result=stdout_result)
        self.stderr = _FakeStream(readline_result=stderr_result)
        self.returncode = returncode
        self.terminated = False
        self.killed = False
        self._communicate_results = (
            communicate_results if communicate_results is not None else [(b"", b"")]
        )
        self._communicate_call = 0

    def terminate(self):
        self.terminated = True
        self.returncode = -15

    def kill(self):
        self.killed = True
        self.returncode = -9

    async def communicate(self):
        index = self._communicate_call
        self._communicate_call += 1
        if index >= len(self._communicate_results):
            return (b"", b"")
        result = self._communicate_results[index]
        if isinstance(result, BaseException):
            raise result
        return result


async def test_convert_blocks_data():
    data = '[{"id":"1166453f-52f7-4dea-af18-245e5d05e9a6","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"azerazerazer","styles":{}}],"children":[]},{"id":"32fb12dd-e776-4831-8dd6-16c96026b313","type":"heading","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left","level":1,"isToggleable":false},"content":[{"type":"text","text":"qsdfqdsf","styles":{}}],"children":[]},{"id":"a8d6fe16-3f18-4f71-982c-69ba5732cdc2","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"c\'est ma story","styles":{}}],"children":[]},{"id":"4c0b279e-9de7-4667-8dbc-edee05e342e1","type":"table","props":{"textColor":"default"},"content":{"type":"tableContent","columnWidths":[null,null],"rows":[{"cells":[{"type":"tableCell","content":[{"type":"text","text":"zazer","styles":{}}],"props":{"colspan":1,"rowspan":1,"backgroundColor":"default","textColor":"default","textAlignment":"left"}},{"type":"tableCell","content":[{"type":"text","text":"azer","styles":{}}],"props":{"colspan":1,"rowspan":1,"backgroundColor":"default","textColor":"default","textAlignment":"left"}}]},{"cells":[{"type":"tableCell","content":[{"type":"text","text":"zaer","styles":{}}],"props":{"colspan":1,"rowspan":1,"backgroundColor":"default","textColor":"default","textAlignment":"left"}},{"type":"tableCell","content":[],"props":{"colspan":1,"rowspan":1,"backgroundColor":"default","textColor":"default","textAlignment":"left"}}]},{"cells":[{"type":"tableCell","content":[{"type":"text","text":"azer","styles":{}}],"props":{"colspan":1,"rowspan":1,"backgroundColor":"default","textColor":"default","textAlignment":"left"}},{"type":"tableCell","content":[],"props":{"colspan":1,"rowspan":1,"backgroundColor":"default","textColor":"default","textAlignment":"left"}}]}]},"children":[]},{"id":"2ccaa64b-33fe-4a75-b992-5198531e5dc4","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"azerazer","styles":{}}],"children":[]},{"id":"7a4b3bb2-8d4a-46d5-afc4-43f25b17c7e9","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[],"children":[]},{"id":"fc1482af-5f64-4438-a612-986bbcfd7b43","type":"paragraph","props":{"textColor":"orange","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"aze","styles":{}}],"children":[]},{"id":"3cbd9ebc-bd6b-4248-bdef-a096cffad5d2","type":"paragraph","props":{"textColor":"green","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"r","styles":{}}],"children":[]},{"id":"2f00a347-ac78-4a47-93dc-78d527ff629e","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"az","styles":{}}],"children":[]},{"id":"5dfc1eb7-d4a0-4dbd-a9fe-8bfb6b7b2777","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"er","styles":{}}],"children":[]},{"id":"e8e15a81-1a7b-444b-b85c-a3fe65df91e4","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[],"children":[]},{"id":"7ad4cb1a-11f9-484f-a8f4-840047031782","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"azer","styles":{}}],"children":[]},{"id":"58835732-f4d6-400c-a9be-c73d14822959","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[],"children":[]},{"id":"639c8f05-f455-4ebb-9cb2-d2a80b9bf779","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"aze","styles":{}}],"children":[]},{"id":"1b083741-979c-446c-b665-4f717f48807e","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"r","styles":{}}],"children":[]},{"id":"fad89674-19ef-4208-8d57-59c4fafc9562","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"zear","styles":{}}],"children":[]},{"id":"67650f81-0eca-44ad-b0a7-98ab8df54073","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[],"children":[]},{"id":"cbc53186-d7ca-48b0-9fba-bcd532c79807","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[{"type":"text","text":"zaer","styles":{}}],"children":[]},{"id":"d93922cb-6de9-4e86-8326-59752b056cf1","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[],"children":[]},{"id":"727a4c8d-9443-4304-9f13-5e20afaafd9c","type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},"content":[],"children":[]}]'
    converter = BlockNoteConverter()
    async with converter:
        string_id, binary_data, block_data = await converter.convert(
            {"id": "0", "content": data}
        )
    assert converter._process.returncode is not None
    assert string_id == "0"
    assert isinstance(binary_data, bytes)
    assert block_data is None


async def test_convert_html_data():
    data = "<div><p><i>text</i></p><br/><p>In <b>markdown</b></p><br/><h1>Title</h1><br/><ul><li>and</li><li>a</li><li>list</li></ul></div>"
    converter = BlockNoteConverter(source_format="html")
    async with converter:
        string_id, binary_data, block_data = await converter.convert(
            {"id": "0", "content": data}
        )
    assert converter._process.returncode is not None
    assert string_id == "0"
    assert isinstance(binary_data, bytes)
    assert block_data is not None and orjson.loads(block_data)


async def test_convert_markdown_data():
    data = "*text* \nIn **markdown**\n#Title\n- and\n- a\n- list\n"
    converter = BlockNoteConverter(source_format="md")
    async with converter:
        string_id, binary_data, block_data = await converter.convert(
            {"id": "0", "content": data}
        )
    assert converter._process.returncode is not None
    assert string_id == "0"
    assert isinstance(binary_data, bytes)
    assert block_data is not None and orjson.loads(block_data)


async def test_convert_writes_jsonl_protocol():
    """Normal conversion unit check — contract:blocknote-jsonl-protocol."""
    content = '{"type":"paragraph"}'
    fake_process = _FakeProcess(stdout_result=b"0:0a\n")
    converter = BlockNoteConverter()
    converter._process = fake_process

    string_id, binary_data, json_block_data = await converter.convert(
        {"id": "0", "content": content}
    )

    assert fake_process.stdin.written == [
        orjson.dumps({"id": "0", "content": content}) + b"\n"
    ]
    assert string_id == "0"
    assert binary_data == b"\n"
    assert json_block_data is None


async def test_convert_empty_content_raises_runtime_error():
    """C5 — contract:blocknote-empty-content.

    Locks the currently unverified empty-content behavior: the Node script emits
    ``EMPTY`` and then hangs with no stderr, so the stderr readline times out and
    the converter surfaces a RuntimeError after terminating the process.
    """
    converter = BlockNoteConverter()
    async with converter:
        with pytest.raises(RuntimeError) as exc_info:
            await converter.convert({"id": "0", "content": ""})

    assert "terminated unexpectedly" in str(exc_info.value)
    assert converter._process.returncode is not None
    assert converter._process.returncode == -15


async def test_convert_empty_html_content_returns_parseable_json():
    """C6 — contract:blocknote-empty-content."""
    converter = BlockNoteConverter(source_format="html")
    async with converter:
        string_id, binary_data, json_block_data = await converter.convert(
            {"id": "0", "content": "<p></p>"}
        )

    assert converter._process.returncode is not None
    assert string_id == "0"
    assert isinstance(binary_data, bytes)
    assert binary_data
    assert json_block_data is not None
    assert isinstance(orjson.loads(json_block_data), list)


@pytest.mark.parametrize("sentinel", ["ERROR", "EMPTY"])
async def test_convert_sentinel_raises_blocknote_script_error(sentinel):
    """C7 — contract:blocknote-error-mapping."""
    stderr = b"Error on object 0: boom\n"
    fake_process = _FakeProcess(
        stdout_result=f"0:{sentinel}\n".encode(),
        stderr_result=stderr,
    )
    converter = BlockNoteConverter()
    converter._process = fake_process

    with pytest.raises(BlockNoteScriptError) as exc_info:
        await converter.convert({"id": "0", "content": "bad"})

    assert "boom" in str(exc_info.value)
    assert fake_process.stdin.written


async def test_convert_empty_stdout_raises_blocknote_empty_output_error():
    """C8 — contract:blocknote-error-mapping."""
    fake_process = _FakeProcess(stdout_result=b"")
    converter = BlockNoteConverter()
    converter._process = fake_process

    with pytest.raises(BlockNoteEmptyOutputError) as exc_info:
        await converter.convert({"id": "0", "content": "anything"})

    assert "Error output:" in str(exc_info.value)
    assert fake_process.terminated is True
    assert fake_process.returncode == -15


async def test_convert_broken_pipe_on_drain_raises_runtime_error():
    """C9 — contract:blocknote-error-mapping (guarded drain path)."""
    fake_process = _FakeProcess(
        drain_error=BrokenPipeError(),
        communicate_results=[(b"", b"stderr detail")],
    )
    converter = BlockNoteConverter()
    converter._process = fake_process

    with pytest.raises(RuntimeError) as exc_info:
        await converter.convert({"id": "0", "content": "anything"})

    message = str(exc_info.value)
    assert "Broken pipe" in message
    assert "stderr detail" in message
    assert fake_process.terminated is True
    assert fake_process.returncode == -15


async def test_convert_broken_pipe_on_write_leaks_broken_pipe_error():
    """C9 known gap — contract:blocknote-exception-consistency.

    ``stdin.write()`` is currently outside the try/except that wraps ``drain()``
    and ``readline()``, so a BrokenPipeError raised by the write call itself leaks
    unmapped. This test baselines that inconsistency without fixing it.
    """
    fake_process = _FakeProcess(write_error=BrokenPipeError())
    converter = BlockNoteConverter()
    converter._process = fake_process

    with pytest.raises(BrokenPipeError):
        await converter.convert({"id": "0", "content": "anything"})


async def test_convert_read_timeout_raises_runtime_error_and_terminates_process():
    """C10 read-timeout path — contract:blocknote-error-mapping / contract:blocknote-process-lifecycle."""
    fake_process = _FakeProcess(
        stdout_result=asyncio.TimeoutError(),
        communicate_results=[(b"", b"")],
    )
    converter = BlockNoteConverter()
    converter._process = fake_process

    with pytest.raises(RuntimeError) as exc_info:
        await converter.convert({"id": "0", "content": "anything"})

    message = str(exc_info.value)
    assert "terminated unexpectedly" in message
    assert "code -15" in message
    assert fake_process.terminated is True
    assert fake_process.returncode == -15


async def test_close_process_timeout_kills_process():
    """C10 kill path — contract:blocknote-process-lifecycle."""
    fake_process = _FakeProcess(
        communicate_results=[asyncio.TimeoutError(), (b"", b"tail")]
    )
    converter = BlockNoteConverter()
    converter._process = fake_process

    result = await converter.close_process()
    if asyncio.iscoroutine(result):
        result = await result

    assert fake_process.killed is True
    assert fake_process.returncode == -9


async def test_close_process_returns_empty_when_process_already_exited():
    """C11 cleanup — contract:blocknote-process-lifecycle."""
    fake_process = _FakeProcess(returncode=0)
    converter = BlockNoteConverter()
    converter._process = fake_process

    assert await converter.close_process() == ("", "")
    assert fake_process.stdin.closed is True
    assert fake_process.terminated is False
    assert fake_process.killed is False
