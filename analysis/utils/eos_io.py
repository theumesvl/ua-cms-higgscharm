"""
EOS listings that do not trust the FUSE mount (ported 2026-10-29 from the HcZZ branch,
Saranya's combine/scripts/eos_io.py, 2026-09-25).

On lxplus929 and lxplus971 the eosxd FUSE mount served stale, EMPTY listings for
directories whose files `eos ls` / xrootd showed fine, after ~40 min of heavy reading.
glob/os.listdir raise nothing, so readers silently got a subset (in her case 21% of one
shift template and whole sumw dirs went missing). Listings here come from the xrootd
server, which is authoritative. Paths outside /eos use the normal filesystem calls.
"""
import io
import fnmatch
import glob as _glob
import os
import re

XRD_URL = "root://eosuser.cern.ch"

# Authenticate to EOS with Kerberos only. With the default protocol list XRootD
# falls back to GSI, i.e. ~/.globus/userkey.pem, and asks for its PEM
# passphrase (once per process: with parallel postprocessing jobs, once per
# job). lxplus has a Kerberos ticket; set XrdSecPROTOCOL yourself to override.
os.environ.setdefault("XrdSecPROTOCOL", "krb5")
# let XRootD clients survive fork() (parallel postprocessing workers)
os.environ.setdefault("XRD_RUNFORKHANDLER", "1")

# Where /eos listings come from: EOS_IO_LISTING = server | fuse | auto (default).
# auto: the xrootd server, except on SWAN, which has no Kerberos ticket for
# eosuser (only the GSI certificate, hence the passphrase prompt) and whose
# FUSE mount is the supported access path. The stale FUSE listings above were
# seen on lxplus. If server authentication fails, FUSE is used (with a warning).
_SERVER_LISTING = None


def _on_swan():
    return any(k.startswith("JUPYTERHUB_") or k.startswith("SWAN_") for k in os.environ)


def _use_server(path):
    global _SERVER_LISTING
    if not _is_eos(path):
        return False
    if _SERVER_LISTING is None:
        mode = os.environ.get("EOS_IO_LISTING", "auto").lower()
        _SERVER_LISTING = mode == "server" or (mode == "auto" and not _on_swan())
    return _SERVER_LISTING


def _auth_failed(status):
    global _SERVER_LISTING
    if "auth failed" not in status.message.lower():
        return False
    _SERVER_LISTING = False
    print(
        "  WARNING eos_io: xrootd authentication to EOS failed (no Kerberos ticket? "
        "run kinit); using the FUSE mount for /eos listings from now on",
        flush=True,
    )
    return True
_fs = None
N_DIFF = 0


def _filesystem():
    global _fs
    if _fs is None:
        from XRootD import client

        _fs = client.FileSystem(XRD_URL)
    return _fs


def _is_eos(path):
    return str(path).startswith("/eos/")


def _server_path(path):
    # /eos/home-c/cgupta/... is the same namespace as /eos/user/c/cgupta/...
    return re.sub(r"^/eos/home-(\w)/", r"/eos/user/\1/", str(path))


def listdir(path):
    """Entry names of a directory, sorted, no dot entries (EOS .sys.v# version dirs).
    Returns [] if the directory does not exist; raises on any other server error."""
    path = str(path)
    if not _use_server(path):
        return _fuse_listdir(path)
    from XRootD.client.flags import DirListFlags

    st, lst = _filesystem().dirlist(_server_path(path), DirListFlags.STAT)
    if not st.ok:
        if _auth_failed(st):
            return _fuse_listdir(path)
        msg = st.message.lower()
        # missing path, or a file where a directory was expected: glob.glob also gives []
        if "no such file" in msg or "not found" in msg or "not a directory" in msg:
            return []
        raise OSError(f"xrootd dirlist failed for {path}: {st.message}")
    names = sorted(e.name for e in lst if not e.name.startswith("."))
    global N_DIFF
    try:
        fuse = set(n for n in os.listdir(path) if not n.startswith("."))
    except OSError:
        fuse = set()
    if fuse != set(names):
        N_DIFF += 1
        if N_DIFF <= 20:
            print(
                f"  NOTE eos_io: FUSE listing of {path} differs from server "
                f"({len(fuse)} vs {len(names)} entries); using server listing",
                flush=True,
            )
    return names


def _fuse_listdir(path):
    try:
        return sorted(n for n in os.listdir(path) if not n.startswith("."))
    except (FileNotFoundError, NotADirectoryError):
        return []


def glob(pattern):
    """glob.glob replacement (no ** support) whose /eos listings come from the server."""
    pattern = str(pattern)
    if not _use_server(pattern):
        return _glob.glob(pattern)
    parts = pattern.strip("/").split("/")
    paths = [""]
    for part in parts:
        nxt = []
        for base in paths:
            if _glob.has_magic(part):
                nxt += [f"{base}/{n}" for n in listdir(base or "/") if fnmatch.fnmatchcase(n, part)]
            else:
                nxt.append(f"{base}/{part}")
        paths = nxt
    # the literal tail components were not listed, so keep only those that exist
    return [p for p in paths if os.path.lexists(p) or (_use_server(p) and _exists_on_server(p))]


def _exists_on_server(path):
    st, _ = _filesystem().stat(_server_path(path))
    if st.ok:
        return True
    if _missing(st) or _auth_failed(st):
        return False
    raise OSError(f"xrootd stat failed for {path}: {st.message}")


# Adapted from Saranya HcZZ-zx-estimation 7962523, combine/scripts/eos_io.py.
# Keep requested parquet columns strict: missing physics inputs must not be dropped.
def _missing(status):
    msg = status.message.lower()
    return any(s in msg for s in ("no such file", "not found", "not a directory"))


def isdir(path):
    if not _use_server(path):
        return os.path.isdir(path)
    from XRootD.client.flags import StatInfoFlags
    st, info = _filesystem().stat(_server_path(path))
    if not st.ok:
        if _auth_failed(st):
            return os.path.isdir(path)
        if _missing(st):
            return False
        raise OSError(f"xrootd stat failed for {path}: {st.message}")
    return bool(info.flags & StatInfoFlags.IS_DIR)


def read_bytes(path, prefer_server=False):
    path = str(path)
    if not prefer_server:
        try:
            with open(path, "rb") as stream:
                return stream.read()
        except OSError:
            if not _is_eos(path):
                raise
    from XRootD import client
    with client.File() as stream:
        status, _ = stream.open(XRD_URL + "/" + _server_path(path))
        if not status.ok:
            raise OSError(f"xrootd open failed for {path}: {status.message}")
        status, data = stream.read()
        if not status.ok:
            raise OSError(f"xrootd read failed for {path}: {status.message}")
    return data


def read_parquet(path, columns=None):
    import pyarrow as pa
    import pyarrow.parquet as pq
    try:
        return pq.read_table(path, columns=columns)
    except (OSError, pa.ArrowInvalid):
        # A stale/truncated FUSE view raises ArrowInvalid (not OSError); retry from
        # the server for /eos paths only. A server-side failure still raises.
        if not _is_eos(path):
            raise
        return pq.read_table(io.BytesIO(read_bytes(path, prefer_server=True)), columns=columns)
