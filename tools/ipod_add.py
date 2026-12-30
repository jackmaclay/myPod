#!/usr/bin/env python3
"""Adds audio files to a stock iPod's library database with pygpod.

usage: ipod_add.py MOUNT PLAYLIST GUID FILE...
Prints one JSON object per line: {"type":"track",...} then {"type":"done",...}.
Writes to the iPod: SysInfo (FirewireGuid, only if missing), the track files, iTunesDB, cover art.
SLDL_USB_ID (e.g. 0x1209) names the model when SysInfo does not.
"""
import glob
import json
import os
import re
import sys
import warnings

warnings.filterwarnings("ignore")
import pygpod  # noqa: E402
from pygpod.device.models import IpodGeneration, lookup_model  # noqa: E402
from pygpod.exceptions import ConflictError  # noqa: E402
from pygpod.tags import extract_artwork  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import match  # noqa: E402
from pygpod.hash.hash58 import compute_hash58  # noqa: E402


def emit(**o):
    print(json.dumps(o), flush=True)


# iPods whose cover sizes pygpod cannot guess. Without a model it writes iPod Classic artwork, which a 5G ignores.
# Only the tested case: naming a nano would also change how its database is signed.
USB_MODELS = {"0x1209": "A002"}  # iPod 5G video (5.5G uses the same artwork formats)


def open_database(mount):
    db = pygpod.Database(mount)
    model = USB_MODELS.get(os.environ.get("SLDL_USB_ID", "").lower())
    if model and db._device and db._device.generation is IpodGeneration.UNKNOWN:
        db._device._info = lookup_model(model)  # pygpod has no public way to say which iPod this is
    return db


def on_disk(mount, track):
    return os.path.join(mount, *track.ipod_path.split(":"))


def repair_artwork(mount, db):
    """Give songs sent before this fix their covers again: a 5G with Classic-format artwork files had the wrong ones written."""
    if os.environ.get("SLDL_USB_ID", "").lower() != "0x1209":
        return 0
    if not glob.glob(os.path.join(mount, "iPod_Control", "Artwork", "F1061_*.ithmb")):
        return 0
    fixed = 0
    for t in db.tracks:
        try:
            art = extract_artwork(on_disk(mount, t))
            if art:  # songs whose cover is not inside the file keep whatever they have
                db.set_artwork(t, art)
                fixed += 1
        except Exception:
            continue
    return fixed


def main():
    mount, playlist, guid, *files = sys.argv[1:]
    if not os.path.isdir(os.path.join(mount, "iPod_Control")):
        emit(type="error", msg="Not an iPod volume: " + mount)
        return 1

    # Without the GUID the iPod's database signature cannot be computed.
    sysinfo = os.path.join(mount, "iPod_Control", "Device", "SysInfo")
    if os.path.exists(sysinfo):
        m = re.search(r"FirewireGuid:\s*0x([0-9A-Fa-f]+)", open(sysinfo).read())
        if m and m.group(1).upper() != guid.upper():  # a wrong GUID would sign the database for a different iPod
            emit(type="error", msg="This volume's iPod GUID (%s) does not match the device (%s). Refusing to write." % (m.group(1).upper(), guid.upper()))
            return 1
    if not (os.path.exists(sysinfo) and "FirewireGuid" in open(sysinfo).read()):
        with open(sysinfo, "a") as f:
            f.write("FirewireGuid: 0x%s\n" % guid)

    # Another program (Finder, Music) can save the iPod's database while we copy. Then start over once, pointing at the
    # copies already on the iPod, so nothing is copied or downloaded twice.
    copied = {}  # source file -> its copy on the iPod
    for attempt in (1, 2):
        try:
            result = add(mount, playlist, files, copied)
            break
        except ConflictError:
            if attempt == 2:
                emit(type="error", msg="Another program (usually Finder or Music) kept changing the iPod. Close it, then press Send again. Nothing needs downloading again.")
                return 1
            emit(type="retry")

    # The iPod checks the hash58 signature; pygpod's save only refreshes hash72.
    p = os.path.join(mount, "iPod_Control", "iTunes", "iTunesDB")
    data = open(p, "rb").read()
    assert len(data) > 1000, "iTunesDB is empty, refusing to sign"
    open(p, "wb").write(compute_hash58(data, guid))
    emit(type="done", **result)
    return 0


def add(mount, playlist, files, copied):
    db = open_database(mount)
    index = {}  # song -> the tracks already on the iPod
    for t in db.tracks:
        if not t.is_video:
            index.setdefault(match.key(t.title, t.artist), []).append(t)

    def find(title, artist, seconds):
        k = match.key(title, artist)
        for t in index.get(k) or index.get((k[0], ""), []):
            if match.same_length((t.duration_ms or 0) / 1000, seconds):
                return t
        return None

    def length(path):
        try:
            from mutagen import File
            return File(path).info.length
        except Exception:
            return 0

    pl = db.get_playlist(playlist) if playlist else None
    if playlist and pl is None:
        pl = db.create_playlist(playlist)
    in_pl = {t.track_id for t in pl.tracks} if pl is not None else set()

    def tags(path):
        try:
            from mutagen import File
            m = File(path, easy=True)
            return (m.get("title") or [""])[0], (m.get("artist") or [""])[0]
        except Exception:
            return "", ""

    # <folder>/.tags.json (written by the app) holds the proper title and artist for each file, from Spotify.
    side = {}
    try:
        import json as _j
        folder0 = os.environ.get("SLDL_FOLDER") or (os.path.dirname(files[0]) if files else "")
        side = _j.load(open(os.path.join(folder0, ".tags.json"))) if folder0 and os.path.exists(os.path.join(folder0, ".tags.json")) else {}
    except Exception:
        side = {}
    # Songs the iPod already has (found before downloading, from its stored song list): link them into this playlist, no file needed.
    linked = missing = 0
    try:
        links = _j.load(open(os.path.join(folder0, ".links.json"))) if folder0 and os.path.exists(os.path.join(folder0, ".links.json")) else []
    except Exception:
        links = []
    for it in links:
        t = find(it.get("title"), it.get("artist"), it.get("seconds"))
        if t is None:
            missing += 1
            emit(type="track", n=0, of=len(links), file=it.get("title", ""), status="not on the iPod any more", msg="download it again")
            continue
        if pl is not None and t.track_id not in in_pl:
            db.add_track_to_playlist(pl, t); in_pl.add(t.track_id); linked += 1
    added = skipped = 0
    for i, path in enumerate(files, 1):
        name = os.path.basename(path)
        try:
            meta = side.get(os.path.splitext(os.path.basename(path))[0], {})
            title, artist = (meta.get("title"), meta.get("artist")) if meta.get("title") else tags(path)
            t = find(title, artist, meta.get("seconds") or length(path)) if title else None
            if t is not None:  # already on the iPod: reuse it, and make sure it is in this playlist
                if pl is not None and t.track_id not in in_pl:
                    db.add_track_to_playlist(pl, t); in_pl.add(t.track_id)
                skipped += 1
                emit(type="track", n=i, of=len(files), file=name, status="already there")
                continue
            extra = {}
            if meta.get("title"):
                extra = {"title": meta["title"], "artist": meta.get("artist", "")}
                for k_src, k_dst in (("album", "album"), ("genre", "genre")):
                    if meta.get(k_src): extra[k_dst] = meta[k_src]
                if meta.get("year"): extra["year"] = int(meta["year"])
                if meta.get("track"): extra["track_number"] = int(meta["track"])
            if path in copied and os.path.exists(copied[path]):
                t = db.add_track(copied[path], copy=False, **extra)
            else:
                t = db.add_track(path, convert=True, **extra)
                copied[path] = on_disk(mount, t)
            index.setdefault(match.key(t.title, t.artist), []).append(t)
            if pl is not None:
                db.add_track_to_playlist(pl, t); in_pl.add(t.track_id)
            added += 1
            emit(type="track", n=i, of=len(files), file=name, status="added")
        except Exception as e:  # one bad file should not stop the rest
            emit(type="track", n=i, of=len(files), file=name, status="failed", msg=str(e))
    covers = repair_artwork(mount, db)
    db.save()
    return {"added": added, "skipped": skipped, "linked": linked, "missing": missing, "covers": covers, "total": len(db.tracks)}


sys.exit(main())
