"""Minimal fail-closed ClamAV clamd client using the official INSTREAM protocol.

clamd's TCP socket has no application-layer authentication. Deployment must
therefore keep port 3310 on a private container/network boundary and must never
publish it to the internet.
"""
from __future__ import annotations

import socket
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


class ClamDError(RuntimeError):
    """Base class for scanner-daemon failures."""


class ClamDUnavailableError(ClamDError):
    """The daemon could not be reached or timed out."""


class ClamDProtocolError(ClamDError):
    """The daemon returned an invalid or explicit ERROR response."""


@dataclass(frozen=True)
class ClamDScanResult:
    status: Literal["clean", "infected"]
    signature: str | None = None


class ClamDClient:
    def __init__(
        self,
        host: str,
        port: int = 3310,
        *,
        timeout_seconds: float = 60.0,
        chunk_size: int = 64 * 1024,
    ) -> None:
        self.host = host
        self.port = port
        self.timeout_seconds = timeout_seconds
        self.chunk_size = chunk_size

    def _connect(self) -> socket.socket:
        try:
            connection = socket.create_connection(
                (self.host, self.port), timeout=self.timeout_seconds
            )
            connection.settimeout(self.timeout_seconds)
            return connection
        except OSError as exc:
            raise ClamDUnavailableError("clamd_connection_failed") from exc

    @staticmethod
    def _read_nul_response(connection: socket.socket, limit: int = 8192) -> str:
        chunks = bytearray()
        try:
            while len(chunks) <= limit:
                data = connection.recv(1024)
                if not data:
                    break
                nul_index = data.find(b"\x00")
                if nul_index >= 0:
                    chunks.extend(data[:nul_index])
                    break
                chunks.extend(data)
        except OSError as exc:
            raise ClamDUnavailableError("clamd_response_failed") from exc
        if not chunks or len(chunks) > limit:
            raise ClamDProtocolError("clamd_invalid_response")
        try:
            return bytes(chunks).decode("utf-8", errors="strict").strip()
        except UnicodeDecodeError as exc:
            raise ClamDProtocolError("clamd_non_utf8_response") from exc

    def _simple_command(self, command: str) -> str:
        try:
            with self._connect() as connection:
                connection.sendall(b"z" + command.encode("ascii") + b"\x00")
                return self._read_nul_response(connection)
        except ClamDError:
            raise
        except OSError as exc:
            raise ClamDUnavailableError("clamd_command_failed") from exc

    def ping(self) -> None:
        if self._simple_command("PING") != "PONG":
            raise ClamDProtocolError("clamd_ping_failed")

    def version(self) -> str:
        response = self._simple_command("VERSION")
        if not response or "ERROR" in response:
            raise ClamDProtocolError("clamd_version_failed")
        return response[:100]

    def scan_file(self, path: str | Path) -> ClamDScanResult:
        file_path = Path(path)
        if not file_path.is_file():
            raise ClamDProtocolError("scan_file_missing")
        try:
            with self._connect() as connection:
                connection.sendall(b"zINSTREAM\x00")
                with file_path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(self.chunk_size), b""):
                        connection.sendall(struct.pack("!I", len(chunk)))
                        connection.sendall(chunk)
                connection.sendall(struct.pack("!I", 0))
                response = self._read_nul_response(connection)
        except ClamDError:
            raise
        except OSError as exc:
            raise ClamDUnavailableError("clamd_stream_failed") from exc

        if response.endswith(" OK"):
            return ClamDScanResult(status="clean")
        if response.endswith(" FOUND"):
            body = response[: -len(" FOUND")]
            signature = body.split(": ", 1)[1] if ": " in body else body
            signature = signature.strip()
            if not signature:
                raise ClamDProtocolError("clamd_missing_signature")
            return ClamDScanResult(status="infected", signature=signature[:255])
        if response.endswith(" ERROR") or "size limit exceeded" in response.lower():
            raise ClamDProtocolError("clamd_scan_error")
        raise ClamDProtocolError("clamd_unrecognized_scan_response")
