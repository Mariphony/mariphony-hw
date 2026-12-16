"""50-byte binary satellite/LoRa acoustic telemetry packet encoder & decoder.

Guarantees byte-for-byte wire parity with ``firmware/src/telemetry_packet.c``.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

PACKET_SIZE_BYTES: int = 50
TELEMETRY_MAGIC: int = 0x4D50
TELEMETRY_VERSION: int = 0x01
ONTOLOGY_CODE_LEN: int = 12

FLAG_PPS_LOCKED: int = 1 << 0
FLAG_EDGE_TRIGGER: int = 1 << 1

_BODY_STRUCT = struct.Struct(">HBBQQii12sBhhHB")
_CRC_STRUCT = struct.Struct(">H")


def crc16_ccitt(data: bytes) -> int:
    """Compute CRC-16-CCITT (FALSE): poly 0x1021, init 0xFFFF.

    Parameters
    ----------
    data
        Input byte sequence.

    Returns
    -------
    int
        16-bit unsigned CRC value.
    """
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


@dataclass(frozen=True)
class TelemetryPacket:
    """Decoded 50-byte Mariphony satellite/LoRa acoustic alert packet.

    Parameters
    ----------
    node_id
        64-bit unsigned node identifier.
    timestamp_utc_ms
        UTC timestamp in milliseconds since Unix epoch.
    lat_e7
        WGS84 latitude scaled by 1e7 (integer).
    lon_e7
        WGS84 longitude scaled by 1e7 (integer).
    ontology_code
        Compact ``mariphony-spec`` ontology code (max 12 ASCII bytes).
    flags
        Bitfield flags (``FLAG_PPS_LOCKED``, ``FLAG_EDGE_TRIGGER``).
    confidence_u8
        Quantized detection confidence (0..255).
    spl_db_x100
        Received sound pressure level in 0.01 dB re 1 uPa.
    accel_db_x100
        Particle acceleration level in 0.01 dB re 1 um/s^2.
    battery_mv
        Battery terminal voltage in millivolts.
    seq_num
        Rolling 8-bit packet sequence counter.
    """

    node_id: int
    timestamp_utc_ms: int
    lat_e7: int
    lon_e7: int
    ontology_code: str
    flags: int
    confidence_u8: int
    spl_db_x100: int
    accel_db_x100: int
    battery_mv: int
    seq_num: int

    @classmethod
    def from_physical(
        cls,
        *,
        node_id: int,
        timestamp_utc_ms: int,
        latitude_deg: float,
        longitude_deg: float,
        ontology_code: str,
        flags: int,
        confidence: float,
        spl_db: float,
        accel_db: float,
        battery_mv: int,
        seq_num: int,
    ) -> TelemetryPacket:
        """Construct a packet from physical SI/engineering units.

        Parameters
        ----------
        node_id
            64-bit node identifier.
        timestamp_utc_ms
            UTC milliseconds since Unix epoch.
        latitude_deg
            WGS84 latitude in decimal degrees [-90, 90].
        longitude_deg
            WGS84 longitude in decimal degrees [-180, 180].
        ontology_code
            Ontology code string (max 12 ASCII characters).
        flags
            Bitfield flags.
        confidence
            Detection confidence in [0.0, 1.0].
        spl_db
            Received SPL in dB re 1 uPa.
        accel_db
            Particle acceleration level in dB re 1 um/s^2.
        battery_mv
            Battery voltage in millivolts.
        seq_num
            Sequence number (0..255).

        Returns
        -------
        TelemetryPacket
            Quantized wire-ready telemetry packet.
        """
        if not (-90.0 <= latitude_deg <= 90.0):
            msg = "latitude_deg must be in [-90.0, 90.0]"
            raise ValueError(msg)
        if not (-180.0 <= longitude_deg <= 180.0):
            msg = "longitude_deg must be in [-180.0, 180.0]"
            raise ValueError(msg)
        if not (0.0 <= confidence <= 1.0):
            msg = "confidence must be in [0.0, 1.0]"
            raise ValueError(msg)

        return cls(
            node_id=node_id,
            timestamp_utc_ms=timestamp_utc_ms,
            lat_e7=round(latitude_deg * 1e7),
            lon_e7=round(longitude_deg * 1e7),
            ontology_code=ontology_code,
            flags=flags,
            confidence_u8=round(confidence * 255.0),
            spl_db_x100=round(spl_db * 100.0),
            accel_db_x100=round(accel_db * 100.0),
            battery_mv=battery_mv,
            seq_num=seq_num,
        )


def encode_telemetry_packet(pkt: TelemetryPacket) -> bytes:
    """Encode a ``TelemetryPacket`` into an exact 50-byte big-endian wire frame.

    Parameters
    ----------
    pkt
        Packet fields to serialize.

    Returns
    -------
    bytes
        50-byte binary frame with trailing CRC-16-CCITT checksum.
    """
    code_bytes = pkt.ontology_code.encode("ascii")
    if len(code_bytes) > ONTOLOGY_CODE_LEN:
        msg = f"ontology_code exceeds {ONTOLOGY_CODE_LEN} ASCII bytes: {pkt.ontology_code!r}"
        raise ValueError(msg)
    padded_code = code_bytes.ljust(ONTOLOGY_CODE_LEN, b"\x00")

    body = _BODY_STRUCT.pack(
        TELEMETRY_MAGIC,
        TELEMETRY_VERSION,
        pkt.flags,
        pkt.node_id,
        pkt.timestamp_utc_ms,
        pkt.lat_e7,
        pkt.lon_e7,
        padded_code,
        pkt.confidence_u8,
        pkt.spl_db_x100,
        pkt.accel_db_x100,
        pkt.battery_mv,
        pkt.seq_num,
    )
    crc = crc16_ccitt(body)
    return body + _CRC_STRUCT.pack(crc)


def decode_telemetry_packet(raw: bytes) -> TelemetryPacket:
    """Decode and validate a 50-byte binary telemetry frame.

    Parameters
    ----------
    raw
        50-byte binary wire frame.

    Returns
    -------
    TelemetryPacket
        Validated and unpacked telemetry packet.

    Raises
    ------
    ValueError
        If length, magic, version, or CRC-16-CCITT validation fails.
    """
    if len(raw) != PACKET_SIZE_BYTES:
        msg = f"Expected {PACKET_SIZE_BYTES} bytes, got {len(raw)}"
        raise ValueError(msg)

    body = raw[:48]
    (actual_crc,) = _CRC_STRUCT.unpack(raw[48:50])
    expected_crc = crc16_ccitt(body)
    if actual_crc != expected_crc:
        msg = f"CRC mismatch: expected 0x{expected_crc:04x}, got 0x{actual_crc:04x}"
        raise ValueError(msg)

    (
        magic,
        version,
        flags,
        node_id,
        timestamp_utc_ms,
        lat_e7,
        lon_e7,
        raw_code,
        confidence_u8,
        spl_db_x100,
        accel_db_x100,
        battery_mv,
        seq_num,
    ) = _BODY_STRUCT.unpack(body)

    if magic != TELEMETRY_MAGIC:
        msg = f"Invalid magic: 0x{magic:04x}"
        raise ValueError(msg)
    if version != TELEMETRY_VERSION:
        msg = f"Unsupported version: {version}"
        raise ValueError(msg)

    ontology_code = raw_code.split(b"\x00", 1)[0].decode("ascii")
    return TelemetryPacket(
        node_id=node_id,
        timestamp_utc_ms=timestamp_utc_ms,
        lat_e7=lat_e7,
        lon_e7=lon_e7,
        ontology_code=ontology_code,
        flags=flags,
        confidence_u8=confidence_u8,
        spl_db_x100=spl_db_x100,
        accel_db_x100=accel_db_x100,
        battery_mv=battery_mv,
        seq_num=seq_num,
    )
