"""Extract password settings from Edge's PAK v5 with 32-bit resource IDs."""
import gzip
import hashlib
import json
import struct
import sys
from pathlib import Path

import brotli

pak_path = Path(sys.argv[1])
output = Path(sys.argv[2])
pack = pak_path.read_bytes()
version, encoding, count, alias_count = struct.unpack_from("<IB3xII", pack)
assert version == 5
index = [struct.unpack_from("<II", pack, 16 + 8 * i) for i in range(count + 1)]
assert index[0][1] == 16 + 8 * (count + 1) + 8 * alias_count
assert index[-1][1] == len(pack)
needles = [
    b"master_password_auth_criteria", b"masterPasswordAuthCriteria",
    b"authenticateUserWithMessage", b"authenticateWithSystem",
    b"changeAuthCriteria", b"onDeviceAuthentication",
    b"autofillAuthentication", b"passwordAutofillAuthentication",
    b"setPasswordAuth", b"reauthenticateUser", b"primaryPasswordSetting",
    b"deviceSignInOptions",
]
matches = []
for (resource_id, start), (_, end) in zip(index, index[1:]):
    assert index[0][1] <= start <= end <= len(pack)
    data = pack[start:end]
    if data.startswith(b"\x1e\x9b"):
        intended_size = int.from_bytes(data[2:8], "little")
        if intended_size > 24_000_000:
            continue
        data = brotli.decompress(data[8:])
        assert len(data) == intended_size
    elif data.startswith(b"\x1f\x8b"):
        if int.from_bytes(data[-4:], "little") > 24_000_000:
            continue
        data = gzip.decompress(data)

    found = [token.decode() for token in needles if token.lower() in data.lower()]
    if not found:
        continue
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        continue
    filename = f"resource-{resource_id}.js"
    (output / filename).write_bytes(data)
    matches.append({
        "id": resource_id, "offset": start, "packed_bytes": end - start,
        "decoded_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        "matches": found, "file": filename,
    })

print(json.dumps({"pak_sha256": hashlib.sha256(pack).hexdigest(), "entries": count,
                  "alias_count": alias_count, "matches": matches}, indent=2))
