from __future__ import annotations

import socket
import struct
import threading

import pytest

from evidence_scanner.clamd import ClamDClient


def _run_instream_server(listener, response: bytes, captured: bytearray) -> None:
    connection, _ = listener.accept()
    with connection:
        command = bytearray()
        while not command.endswith(b"\x00"):
            command.extend(connection.recv(1))
        assert bytes(command) == b"zINSTREAM\x00"
        while True:
            header = connection.recv(4)
            assert len(header) == 4
            size = struct.unpack("!I", header)[0]
            if size == 0:
                break
            chunk = bytearray()
            while len(chunk) < size:
                chunk.extend(connection.recv(size - len(chunk)))
            captured.extend(chunk)
        connection.sendall(response + b"\x00")


@pytest.mark.parametrize(
    "response,expected_status,expected_signature",
    [
        (b"stream: OK", "clean", None),
        (b"stream: Eicar-Signature FOUND", "infected", "Eicar-Signature"),
    ],
)
def test_instream_protocol(tmp_path, response, expected_status, expected_signature):
    payload = b"scanner payload"
    file_path = tmp_path / "sample.bin"
    file_path.write_bytes(payload)

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    captured = bytearray()
    thread = threading.Thread(
        target=_run_instream_server,
        args=(listener, response, captured),
        daemon=True,
    )
    thread.start()

    try:
        result = ClamDClient("127.0.0.1", port, timeout_seconds=2).scan_file(file_path)
    finally:
        thread.join(timeout=2)
        listener.close()

    assert result.status == expected_status
    assert result.signature == expected_signature
    assert bytes(captured) == payload
