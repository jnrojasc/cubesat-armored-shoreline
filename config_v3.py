import sys
sys.dont_write_bytecode = True
"""config_v3.py — shared config/guards for Modelo v3 (spec: docs/specs/DESIGN_planetscope_coastsat_rebuild.md v0.7).

Deviation from spec text (user instruction): outputs live in `Modelo v3/` (V3_ROOT); Bronze inputs are
read-only from the old project (BRONZE_ROOT == spec's REPO_ROOT). Nothing is ever written to BRONZE_ROOT.
"""
import contextlib, fcntl, hashlib, json, os, re, shutil, sys, uuid
from pathlib import Path

V3_ROOT = Path(__file__).resolve().parent

def _resolve_bronze_root() -> Path:
    env = os.getenv("CUBESAT_BRONZE_ROOT")
    if env and Path(env).expanduser().exists():
        return Path(env).expanduser().resolve()
    rel = Path("20_Investigacion") / "Coastal_Modeling" / "PlanetScope Shoreline Methods - El niño Monitoring "
    candidates = [
        V3_ROOT.parent / "PlanetScope Shoreline Methods - El niño Monitoring ",
        Path.home() / "GoogleDrive" / rel,
        Path("G:/My Drive") / rel,
    ]
    cs = Path.home() / "Library" / "CloudStorage"
    if cs.exists():
        for gd in sorted(cs.glob("GoogleDrive-*")):
            for md in ("My Drive", "Mi unidad"):
                candidates.append(gd / md / rel)
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]

BRONZE_ROOT = _resolve_bronze_root()
REPO_ROOT = BRONZE_ROOT  # spec alias

SCRATCH_BASE = Path.home() / ".cache" / "planetscope_scratch"
CACHE = SCRATCH_BASE / "v3_ps_cache_16b"
RAW_DIR, STRIP_DIR = CACHE / "raw_items", CACHE / "strip_mosaics"
LOCK_PATH = SCRATCH_BASE / ".v3_ps_rebuild.lock"

GEE_PROJECT = "gen-lang-client-0247188733"
GEE_COLLECTION = "projects/gen-lang-client-0247188733/assets/planetscope_elnino/ps_sr_sandiego_pilot"
S2_ID = "COPERNICUS/S2_SR_HARMONIZED/20231005T183129_20231005T183715_T11SMS"
CS_ID = "GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED/20231005T183129_20231005T183715_T11SMS"
EPSG = 26911
PX = 3.0
PAD_M = 21.0
Z_MHW = 1.344
PRIOR_SLOPE = 0.042
NOAA_STATION = "9410230"

P_MANIFEST = "data/01_bronze_inputs/gee_order_manifests/order_manifest_8a4ba20e-3cf5-49a2-b7da-5af355212f9d_delivered.json"
P_ROI = "data/01_bronze_inputs/rois_and_baselines/rois_benchmark_sandiego.geojson"
P_TRANSECTS = "data/01_bronze_inputs/transects_master/transects_sandiego.parquet"
P_WAVES = "data/01_bronze_inputs/tides_and_slopes/cdip045_ndbc46224_waves_2023_24.parquet"
RTK_FILE = "data/01_bronze_inputs/ground_truth_sandiego/oceanside_scripps_gps_2023_24/oceanside_survey_mhw_positions.csv"
NON_RTK_IMMUTABLE_SET = {P_ROI, P_TRANSECTS, P_WAVES, P_MANIFEST, "Methods.md",
                         "data/02_silver_validated/shoreline_monitoring.duckdb"}

OUT = {
    "bronze": V3_ROOT / "data" / "01_bronze_manifests",
    "silver_models": V3_ROOT / "data" / "02_silver_strips_and_models",
    "silver_sl": V3_ROOT / "data" / "02_silver_shorelines",
    "gold": V3_ROOT / "data" / "03_gold_validation",
}
LOGS = V3_ROOT / "logs"
CKPT = LOGS / "checkpoints"
SNAPSHOT = LOGS / "bronze_immutability_snapshot.json"

_RE_URL = re.compile(r"https://[a-zA-Z0-9.-]*googleapis\.com/[^\s'\"]+")


def scrub(s):
    return _RE_URL.sub("<redacted-url>", str(s))


def log(msg):
    LOGS.mkdir(parents=True, exist_ok=True)
    line = scrub(msg)
    print(line, flush=True)
    with open(LOGS / "v3_execution.log", "a") as f:
        f.write(line + "\n")


# ---------- platform + re-entrant lock ----------
_LOCK_FD = None
_LOCK_DEPTH = 0


@contextlib.contextmanager
def v3_lock():
    global _LOCK_FD, _LOCK_DEPTH
    assert sys.platform == "darwin", "v3 must run on macOS (mac-m4)"
    if _LOCK_DEPTH == 0:
        SCRATCH_BASE.mkdir(parents=True, exist_ok=True)
        _LOCK_FD = os.open(str(LOCK_PATH), os.O_CREAT | os.O_RDWR)
        fcntl.flock(_LOCK_FD, fcntl.LOCK_EX | fcntl.LOCK_NB)
    _LOCK_DEPTH += 1
    try:
        yield
    finally:
        _LOCK_DEPTH -= 1
        if _LOCK_DEPTH == 0:
            fcntl.flock(_LOCK_FD, fcntl.LOCK_UN)
            os.close(_LOCK_FD)
            _LOCK_FD = None


# ---------- RTK guard ----------
_RTK_GUARD_ACTIVE = False
_HOOK_INSTALLED = False


def _hook(event, args):
    if _RTK_GUARD_ACTIVE and event == "open" and args:
        a = str(args[0])
        if "oceanside_survey_mhw_positions" in a or "ground_truth_sandiego" in a:
            raise PermissionError("RTK access forbidden in steps P0-P4")


@contextlib.contextmanager
def rtk_guard():
    global _RTK_GUARD_ACTIVE, _HOOK_INSTALLED
    if not _HOOK_INSTALLED:
        sys.addaudithook(_hook)
        _HOOK_INSTALLED = True
    prev, _RTK_GUARD_ACTIVE = _RTK_GUARD_ACTIVE, True
    try:
        yield
    finally:
        _RTK_GUARD_ACTIVE = prev


FORBIDDEN_TOKENS = ("oceanside_survey_mhw_positions", "RTK_FILE", "ground_truth_sandiego")


def assert_no_rtk_static(files):
    for f in files:
        txt = Path(f).read_text()
        for t in FORBIDDEN_TOKENS:
            assert t not in txt, f"{t} found in {f}"


# ---------- hashing / immutability ----------
def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def immutable_keys(include_rtk):
    keys = set(NON_RTK_IMMUTABLE_SET)
    keys |= {p.relative_to(REPO_ROOT).as_posix() for p in (REPO_ROOT / "src").glob("*.py")}
    if include_rtk:
        keys.add(RTK_FILE)
    return sorted(keys)


def verify_bronze(include_rtk):
    snap = json.loads(SNAPSHOT.read_text()) if SNAPSHOT.exists() else {}
    changed = False
    for k in immutable_keys(include_rtk):
        h = sha256(REPO_ROOT / k)
        if k not in snap:
            snap[k] = h
            changed = True
        else:
            assert snap[k] == h, f"Bronze mutated: {k}"
    if changed:
        LOGS.mkdir(parents=True, exist_ok=True)
        tmp = SNAPSHOT.with_name(f".{SNAPSHOT.name}.tmp_{os.getpid()}")
        tmp.write_text(json.dumps(snap, indent=1, sort_keys=True))
        os.replace(tmp, SNAPSHOT)
    return snap


# ---------- file-safety ----------
def assert_no_tif_in_drive():
    for p in V3_ROOT.rglob("*"):
        if p.is_symlink() or p.suffix.lower() in {".tif", ".tiff"} or p.resolve().suffix.lower() in {".tif", ".tiff"}:
            raise PermissionError(f"forbidden file in Drive: {p}")


def atomic_write_bytes(dst, data):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.name}.tmp_{os.getpid()}")
    tmp.write_bytes(data)
    os.replace(tmp, dst)


def safe_rmtree(p):
    p = Path(p)
    assert not p.is_symlink() and p.resolve().is_relative_to(SCRATCH_BASE.resolve())
    shutil.rmtree(p, ignore_errors=True)


def publish(files, step):
    """files: {local_path: dest_path_in_V3_ROOT}. copy->stage->sha verify->os.replace; OK_step last."""
    stage = V3_ROOT / f".staging_{uuid.uuid4().hex}"
    try:
        stage.mkdir(parents=True)
        staged = {}
        for src, dst in files.items():
            s = stage / Path(dst).name
            shutil.copy2(src, s)
            assert sha256(s) == sha256(src)
            staged[s] = Path(dst)
        for s, dst in staged.items():
            dst.parent.mkdir(parents=True, exist_ok=True)
            for i in range(5):
                try:
                    os.replace(s, dst)
                    break
                except OSError:
                    if i == 4:
                        raise
                    import time; time.sleep(1.0)
        assert_no_tif_in_drive()
        CKPT.mkdir(parents=True, exist_ok=True)
        (CKPT / f"OK_step_{step}").write_text("ok")
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def begin_step(k):
    CKPT.mkdir(parents=True, exist_ok=True)
    for m in range(k, 6):
        (CKPT / f"OK_step_p{m}").unlink(missing_ok=True)
    for d in V3_ROOT.glob(".staging_*"):
        shutil.rmtree(d, ignore_errors=True)
    for d in (RAW_DIR, STRIP_DIR):
        d.mkdir(parents=True, exist_ok=True)


def run_dir(step):
    d = SCRATCH_BASE / f"run_v3_{step}_{uuid.uuid4().hex[:8]}"
    d.mkdir(parents=True)
    return d
