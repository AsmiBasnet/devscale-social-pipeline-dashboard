"""
Pack the SQLite database into compressed, checksummed chunk files that can be
committed to GitHub, and unpack them back into an identical database.

    python tools/pack_database.py pack     # b2b_social_pipeline.db -> data/db_chunks/
    python tools/pack_database.py unpack   # data/db_chunks/ -> b2b_social_pipeline.db
    python tools/pack_database.py verify   # check chunks against the manifest

Why chunks: GitHub rejects files over 100 MB and warns above 50 MB. The database
is gzip-compressed (deterministically, so unchanged data gives unchanged
chunks) and split into parts of at most --chunk-mb megabytes. A manifest
records the SHA-256 of every part and of the original database, so unpacking
proves the rebuilt file is byte-for-byte identical.
"""

import argparse
import gzip
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "b2b_social_pipeline.db"
DEFAULT_DIR = ROOT / "data" / "db_chunks"
MANIFEST = "manifest.json"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pack(db_path=DEFAULT_DB, out_dir=DEFAULT_DIR, chunk_mb=20):
    db_path, out_dir = Path(db_path), Path(out_dir)
    raw = db_path.read_bytes()
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, compresslevel=9, mtime=0) as gz:
        gz.write(raw)
    packed = buf.getvalue()

    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.part*"):
        old.unlink()
    size = int(chunk_mb * 1024 * 1024)
    parts = []
    for i in range(0, len(packed), size):
        name = f"{db_path.name}.gz.part{i // size + 1:02d}"
        piece = packed[i:i + size]
        (out_dir / name).write_bytes(piece)
        parts.append({"file": name, "bytes": len(piece), "sha256": _sha256(piece)})

    manifest = {
        "database": db_path.name,
        "database_bytes": len(raw),
        "database_sha256": _sha256(raw),
        "compression": "gzip-9 (mtime=0)",
        "chunk_limit_mb": chunk_mb,
        "parts": parts,
        "note": "Simulated data. Rebuild with: python tools/pack_database.py unpack",
    }
    (out_dir / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[+] Packed {db_path.name} ({len(raw) / 1e6:.1f} MB) into {len(parts)} chunk(s), "
          f"{len(packed) / 1e6:.1f} MB total, in {out_dir}")
    return manifest


def _read_manifest(chunk_dir):
    path = Path(chunk_dir) / MANIFEST
    if not path.exists():
        raise FileNotFoundError(f"No {MANIFEST} in {chunk_dir}. Run `python tools/pack_database.py pack` first.")
    return json.loads(path.read_text(encoding="utf-8"))


def verify(chunk_dir=DEFAULT_DIR):
    """Check every chunk exists and matches its checksum. Returns the joined compressed bytes."""
    chunk_dir = Path(chunk_dir)
    manifest = _read_manifest(chunk_dir)
    joined = bytearray()
    for part in manifest["parts"]:
        path = chunk_dir / part["file"]
        if not path.exists():
            raise FileNotFoundError(f"Missing chunk {part['file']}")
        data = path.read_bytes()
        if _sha256(data) != part["sha256"]:
            raise ValueError(f"Checksum mismatch in {part['file']} (corrupt or edited)")
        joined += data
    return manifest, bytes(joined)


def unpack(chunk_dir=DEFAULT_DIR, db_path=DEFAULT_DB):
    db_path = Path(db_path)
    manifest, joined = verify(chunk_dir)
    raw = gzip.decompress(joined)
    if _sha256(raw) != manifest["database_sha256"]:
        raise ValueError("Rebuilt database doesn't match the manifest checksum")
    with tempfile.NamedTemporaryFile(dir=db_path.parent, delete=False, suffix=".tmp") as tmp:
        tmp.write(raw)
    Path(tmp.name).replace(db_path)
    print(f"[+] Rebuilt {db_path} ({len(raw) / 1e6:.1f} MB) from {len(manifest['parts'])} chunk(s); checksum verified")
    return db_path


def ensure_database(db_path=DEFAULT_DB, chunk_dir=DEFAULT_DIR):
    """Make sure the database exists: unpack the committed chunks if present, otherwise generate it.

    Returns "existing", "unpacked" or "generated".
    """
    db_path = Path(db_path)
    if db_path.exists():
        return "existing"
    if (Path(chunk_dir) / MANIFEST).exists():
        try:
            unpack(chunk_dir, db_path)
            return "unpacked"
        except (OSError, ValueError) as exc:
            print(f"[!] Could not unpack committed database ({exc}); generating instead")
    sys.path.insert(0, str(ROOT))
    from generate_data import generate_pipeline_dataset

    generate_pipeline_dataset(export_dir=tempfile.mkdtemp(), sqlite_db_path=str(db_path))
    return "generated"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pack / unpack the SQLite database as GitHub-friendly chunks")
    parser.add_argument("action", choices=["pack", "unpack", "verify"])
    parser.add_argument("--db-path", default=str(DEFAULT_DB))
    parser.add_argument("--chunk-dir", default=str(DEFAULT_DIR))
    parser.add_argument("--chunk-mb", type=float, default=20, help="max size of each chunk in MB (pack only)")
    args = parser.parse_args()
    if args.action == "pack":
        pack(args.db_path, args.chunk_dir, args.chunk_mb)
    elif args.action == "unpack":
        unpack(args.chunk_dir, args.db_path)
    else:
        manifest, _ = verify(args.chunk_dir)
        print(f"[+] All {len(manifest['parts'])} chunk(s) match the manifest")
