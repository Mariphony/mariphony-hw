import subprocess
from pathlib import Path

import pytest

from mariphony_hw_tools.telemetry import (
    FLAG_EDGE_TRIGGER,
    FLAG_PPS_LOCKED,
    PACKET_SIZE_BYTES,
    TelemetryPacket,
    decode_telemetry_packet,
    encode_telemetry_packet,
)


def _find_telemetry_cli() -> Path | None:
    repo_root = Path(__file__).resolve().parents[2]
    for name in ("telemetry_cli.exe", "telemetry_cli"):
        candidate = repo_root / "firmware" / "build" / name
        if candidate.exists():
            return candidate
    return None


def test_python_telemetry_roundtrip_and_crc_corruption() -> None:
    pkt = TelemetryPacket.from_physical(
        node_id=0x0102030405060708,
        timestamp_utc_ms=1734350400123,
        latitude_deg=36.7521,
        longitude_deg=-122.0295,
        ontology_code="BIO.MAMMAL",
        flags=FLAG_PPS_LOCKED | FLAG_EDGE_TRIGGER,
        confidence=230.0 / 255.0,
        spl_db=142.50,
        accel_db=-12.50,
        battery_mv=7180,
        seq_num=42,
    )
    wire = encode_telemetry_packet(pkt)
    assert len(wire) == PACKET_SIZE_BYTES

    decoded = decode_telemetry_packet(wire)
    assert decoded == pkt

    # Corrupting any byte must raise ValueError
    for idx in range(PACKET_SIZE_BYTES):
        bad = bytearray(wire)
        bad[idx] ^= 0x01
        with pytest.raises(ValueError, match="CRC mismatch"):
            decode_telemetry_packet(bytes(bad))


def test_c_to_python_byte_for_byte_parity() -> None:
    cli = _find_telemetry_cli()
    if cli is None:
        pytest.skip("C firmware telemetry_cli binary not built yet")

    # 1. C encodes -> Python decodes and compares exact bytes
    c_hex = subprocess.check_output([str(cli), "encode_sample"], text=True).strip()
    c_bytes = bytes.fromhex(c_hex)
    assert len(c_bytes) == PACKET_SIZE_BYTES

    py_pkt = TelemetryPacket(
        node_id=0x0102030405060708,
        timestamp_utc_ms=1734350400123,
        lat_e7=367521000,
        lon_e7=-1220295000,
        ontology_code="BIO.MAMMAL",
        flags=FLAG_PPS_LOCKED | FLAG_EDGE_TRIGGER,
        confidence_u8=230,
        spl_db_x100=14250,
        accel_db_x100=-1250,
        battery_mv=7180,
        seq_num=42,
    )
    py_bytes = encode_telemetry_packet(py_pkt)
    assert py_bytes == c_bytes

    # 2. Python encodes -> C decodes
    ant_pkt = TelemetryPacket.from_physical(
        node_id=0xCAFEBABEDEADBEEF,
        timestamp_utc_ms=1735000000000,
        latitude_deg=-45.1234567,
        longitude_deg=170.9876543,
        ontology_code="ANT.SHIPPING",
        flags=FLAG_EDGE_TRIGGER,
        confidence=0.95,
        spl_db=158.25,
        accel_db=4.50,
        battery_mv=6850,
        seq_num=7,
    )
    ant_hex = encode_telemetry_packet(ant_pkt).hex()
    c_decoded = subprocess.check_output([str(cli), "decode", ant_hex], text=True).strip()
    parts = c_decoded.split(",")
    assert int(parts[0]) == ant_pkt.node_id
    assert int(parts[1]) == ant_pkt.timestamp_utc_ms
    assert int(parts[2]) == ant_pkt.lat_e7
    assert int(parts[3]) == ant_pkt.lon_e7
    assert parts[4] == "ANT.SHIPPING"
    assert int(parts[9]) == 6850
    assert int(parts[10]) == 7
