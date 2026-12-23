"""Entry points called by the worker: ``boot()`` once, ``run_user_code()`` per run."""
from __future__ import annotations

import base64
import builtins
import importlib.abc
import io
import json
import linecache
import os
import shutil
import sys
import sysconfig
import traceback

from . import host

ROOT = "/hivebr"  # tests override this with a temporary copy of the repo layout
_LIB_MARKERS = ("site-packages", "dist-packages", ".zip")
_SKIP_DIRS = {"src", "web", "__pycache__", ".git", "node_modules"}


def user_dir() -> str:
    """Folder where the worker writes the editor tabs (entry script + modules)."""
    return os.path.join(ROOT, "user_scripts")


def boot():
    """Make the runtime importable (only adds missing paths) and patch the engine."""
    for p in (os.path.join(ROOT, "web"), os.path.join(ROOT, "src"), ROOT):
        if os.path.isdir(p) and p not in sys.path:
            sys.path.insert(0, p)
    from . import simulator
    simulator.install()
    simulator.reset_editor()


# ------------------------------------------------------------- editor ----
def ensure_editor():
    """Simulator used by the UI while no script is running."""
    from . import simulator
    return simulator.ensure_editor(os.path.join(ROOT, "config", "default.yaml"))


def dispatch_edit(raw):
    """Apply one UI command to the idle editor (there is no execution loop)."""
    from . import commands, simulator
    sim = simulator.editor() or ensure_editor()
    commands.dispatch(sim, raw, editing=True)
    sim._emit()
    return None


def reset_edits():
    """Discard every UI edit and rebuild the idle editor from the client config.

    The next run then starts from the scene defined by the user's script
    (the run file), without re-applying obstacles, waypoints, maps or poses
    added through the canvas.
    """
    from . import edits, simulator
    edits.reset()
    simulator.reset_editor()
    ensure_editor()
    return None


def script_path(filename: str | None = None) -> str:
    """Entry script path. Nested project paths are kept so the script can open
    sibling folders (`config/…`) with normal relative paths."""
    if not filename:
        return os.path.join(ROOT, "examples", "user_script.py")
    parts = []
    for segment in str(filename).replace("\\", "/").split("/"):
        segment = segment.strip()
        if not segment or segment in (".", ".."):
            continue
        parts.append(segment)
    if not parts:
        parts = ["user_script.py"]
    if not parts[-1].endswith(".py"):
        parts[-1] += ".py"
    return os.path.join(user_dir(), *parts)


# --------------------------------------------------------------- files ----
def _snapshot():
    snap = {}
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for n in names:
            if n.endswith(".pyc"):
                continue
            p = os.path.join(base, n)
            try:
                st = os.stat(p)
            except OSError:
                continue
            snap[p] = (st.st_size, st.st_mtime_ns)
    return snap


def _changed_files(before):
    return [{"path": p, "size": v[0]} for p, v in sorted(_snapshot().items()) if before.get(p) != v]


# ------------------------------------------------------------- modules ----
def _lib_roots():
    paths = {sysconfig.get_path(k) for k in ("stdlib", "platstdlib", "purelib", "platlib")}
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # directory holding hivebr_web
    paths.add(here)
    try:
        import hivebr
        paths.add(os.path.dirname(os.path.dirname(os.path.abspath(hivebr.__file__))))
    except Exception:
        pass
    return tuple(os.path.realpath(p) for p in paths if p)


def _module_paths(mod):
    f = getattr(mod, "__file__", None)
    if f:
        return [f]
    try:
        return list(getattr(mod, "__path__", ()))
    except Exception:
        return []


def _under(path, base):
    path, base = os.path.realpath(path), os.path.realpath(base)
    return path == base or path.startswith(base + os.sep)


def _purge_user_modules(before):
    """Drop example/template/user modules so the next run imports them afresh."""
    user_dirs = [os.path.join(ROOT, "examples"), os.path.join(ROOT, "templates"), user_dir()]
    libs = _lib_roots()
    for name, mod in list(sys.modules.items()):
        paths = _module_paths(mod)
        if not paths:
            continue
        in_user_dir = any(_under(p, d) for p in paths for d in user_dirs)
        is_library = any(m in p for p in paths for m in _LIB_MARKERS) or any(_under(p, b) for p in paths for b in libs)
        if in_user_dir or (name not in before and not is_library):
            sys.modules.pop(name, None)


# ---------------------------------------------------------- matplotlib ----
class _MplHook(importlib.abc.MetaPathFinder):
    """Patches matplotlib.pyplot / matplotlib.figure as they are imported."""

    def find_spec(self, name, path=None, target=None):
        if name not in ("matplotlib.pyplot", "matplotlib.figure"):
            return None
        for finder in sys.meta_path:
            if finder is self or not hasattr(finder, "find_spec"):
                continue
            spec = finder.find_spec(name, path, target)
            if spec is not None and spec.loader is not None and hasattr(spec.loader, "exec_module"):
                loader = spec.loader
                original = loader.exec_module

                def exec_module(module, _orig=original, _name=name):
                    _orig(module)
                    if _name == "matplotlib.pyplot":
                        _patch_pyplot(module)
                    else:
                        _patch_figure_savefig()

                loader.exec_module = exec_module
                return spec
        return None


# Figuras salvas com plt.savefig() são guardadas para aparecer depois que o
# script termina (a janela de figuras não deve piscar durante a execução).
_SAVEFIG_QUEUE: list = []   # [(figure, payload)]
_POSTED_FIGS: list = []     # figuras já enviadas ao host neste run
_CAPTURE_LOCK = False       # evita recursão ao usar savefig internamente
_FIGURE_PATCHED = False


def _reset_figure_state():
    _SAVEFIG_QUEUE.clear()
    _POSTED_FIGS.clear()


def _patch_pyplot(plt):
    if getattr(plt, "_hivebr_patched", False):
        return
    try:
        plt.switch_backend("Agg")
    except Exception:
        pass

    def show(*args, **kwargs):
        for num in list(plt.get_fignums()):
            fig = plt.figure(num)
            _emit_figure(fig, num=num)
        _SAVEFIG_QUEUE.clear()
        plt.close("all")

    plt.show = show
    plt._hivebr_patched = True
    _patch_figure_savefig()


def _patch_figure_savefig():
    """Faz plt.savefig()/fig.savefig() também exibir a figura na aba Figuras."""
    global _FIGURE_PATCHED
    if _FIGURE_PATCHED:
        return
    try:
        from matplotlib.figure import Figure
    except Exception:
        return
    original = Figure.savefig

    def savefig(self, *args, **kwargs):
        out = original(self, *args, **kwargs)
        if not _CAPTURE_LOCK:
            _queue_saved_figure(self)
        return out

    Figure.savefig = savefig
    _FIGURE_PATCHED = True


def _queue_saved_figure(fig):
    if any(queued is fig for queued, _ in _SAVEFIG_QUEUE):
        return
    payload = _figure_payload(fig)
    if payload:
        _SAVEFIG_QUEUE.append((fig, payload))


def _figure_payload(fig, num=None):
    png = _save_figure(fig, "png")
    if not png:
        return None
    svg = _save_figure(fig, "svg")
    return {
        "title": _fig_title(fig, num if num is not None else getattr(fig, "number", 0)),
        "plot_title": _plot_title(fig),
        "legends": _fig_legends(fig),
        "png_b64": png,
        "svg_b64": svg,
    }


def _emit_figure(fig, num=None, payload=None):
    if any(posted is fig for posted in _POSTED_FIGS):
        return False
    data = payload or _figure_payload(fig, num)
    if not data:
        return False
    host.post("figure", data)
    _POSTED_FIGS.append(fig)
    return True


def _flush_figures():
    """Envia as figuras que só foram salvas com savefig(), no fim da execução."""
    pending = list(_SAVEFIG_QUEUE)
    _SAVEFIG_QUEUE.clear()
    for fig, payload in pending:
        _emit_figure(fig, payload=payload)


def _save_figure(fig, fmt):
    """Serializa a figura no formato pedido (SVG permite reestilizar na janela)."""
    global _CAPTURE_LOCK
    previous = _CAPTURE_LOCK
    _CAPTURE_LOCK = True
    try:
        buf = io.BytesIO()
        fig.savefig(buf, format=fmt, dpi=100, bbox_inches="tight")
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return None
    finally:
        _CAPTURE_LOCK = previous


def _plot_title(fig):
    """Título que o visualizador consegue trocar no lugar: suptitle ou o título
    do único eixo. Em subplots com títulos independentes não há um título único."""
    try:
        sup = getattr(fig, "_suptitle", None)
        if sup is not None and sup.get_text():
            return sup.get_text()
        axes = list(getattr(fig, "axes", []) or [])
        if len(axes) == 1 and axes[0].get_title():
            return axes[0].get_title()
    except Exception:
        pass
    return ""


def _fig_title(fig, num):
    title = _plot_title(fig)
    if title:
        return title
    try:
        for ax in fig.axes:
            if ax.get_title():
                return ax.get_title()
    except Exception:
        pass
    return f"Figure {num}"


def _fig_legends(fig):
    """Legendas do matplotlib (eixos e figura) com título e rótulos resolvidos."""
    out = []
    seen = set()
    try:
        candidates = [ax.get_legend() for ax in fig.axes] + list(getattr(fig, "legends", []) or [])
    except Exception:
        return out
    for leg in candidates:
        if leg is None or id(leg) in seen:
            continue
        seen.add(id(leg))
        try:
            labels = [t.get_text() for t in leg.get_texts()]
            title_artist = leg.get_title()
            title = title_artist.get_text() if title_artist is not None else ""
        except Exception:
            continue
        if labels or title:
            out.append({"title": title or "", "labels": labels})
    return out


def _prepare_matplotlib():
    os.environ["MPLBACKEND"] = "Agg"
    if not any(isinstance(f, _MplHook) for f in sys.meta_path):
        sys.meta_path.insert(0, _MplHook())
    if "matplotlib.pyplot" in sys.modules:
        _patch_pyplot(sys.modules["matplotlib.pyplot"])
    elif "matplotlib.figure" in sys.modules:
        _patch_figure_savefig()


def _close_figures():
    plt = sys.modules.get("matplotlib.pyplot")
    if plt is not None:
        try:
            plt.close("all")
        except Exception:
            pass
    _SAVEFIG_QUEUE.clear()


# ----------------------------------------------------------------- run ----
def _error_report(exc, script):
    tb = exc.__traceback__
    while tb is not None and tb.tb_frame.f_code.co_filename == __file__:
        tb = tb.tb_next
    line = getattr(exc, "lineno", None) if isinstance(exc, SyntaxError) else None
    walk = tb
    while walk is not None:
        if walk.tb_frame.f_code.co_filename == script:
            line = walk.tb_lineno
        walk = walk.tb_next
    return {
        "type": type(exc).__name__,
        "message": str(exc),
        "traceback": "".join(traceback.format_exception(type(exc), exc, tb)),
        "line": line,
    }


def _ensure_project_config(project_root: str) -> None:
    """Let a project without its own `config/` still call load_config()."""
    source = os.path.join(ROOT, "config")
    target = os.path.join(project_root, "config")
    if not os.path.isdir(source) or os.path.exists(target):
        return
    try:
        shutil.copytree(source, target)
    except OSError:
        pass


def run_user_code(code: str, autostart: bool = False, filename: str | None = None,
                  project_root: str | None = None) -> str:
    """Execute ``code`` as ``__main__`` and return the ``finished`` payload as JSON.

    ``filename`` selects the entry script inside the user scripts folder; its
    siblings are importable, so the editor can hold several modules. When
    ``project_root`` is given (an uploaded .zip), the current working directory
    is the project root, so relative paths such as ``config/default.yaml`` point
    to the folders that came in the archive.
    """
    from . import simulator

    project_root = str(project_root or "").strip() or None
    script = script_path(filename)
    os.makedirs(os.path.dirname(script), exist_ok=True)
    if project_root:
        os.makedirs(project_root, exist_ok=True)
        _ensure_project_config(project_root)
    linecache.cache[script] = (len(code), None, code.splitlines(True), script)
    saved = (sys.argv, list(sys.path), os.getcwd())
    modules_before = set(sys.modules)
    files_before = _snapshot()
    result = {"ok": True, "stopped": False, "error": None}

    simulator.autostart = bool(autostart)
    _prepare_matplotlib()
    _reset_figure_state()
    sys.argv = [os.path.basename(script)]
    sys.path.insert(0, os.path.dirname(script))  # like running the file: siblings are importable
    if project_root and project_root not in sys.path:
        sys.path.insert(0, project_root)         # root modules importable from nested entries
    os.chdir(project_root or ROOT)
    namespace = {"__name__": "__main__", "__file__": script, "__builtins__": builtins,
                 "__doc__": None, "__package__": None, "__spec__": None, "__loader__": None}
    try:
        exec(compile(code, script, "exec"), namespace)
    except SystemExit:
        pass
    except KeyboardInterrupt:
        result["stopped"] = True
    except BaseException as exc:
        result["ok"] = False
        result["error"] = _error_report(exc, script)
    finally:
        simulator.autostart = False
        _flush_figures()
        _close_figures()
        sys.argv = saved[0]
        sys.path[:] = saved[1]
        os.chdir(saved[2])
        _purge_user_modules(modules_before)
        try:
            simulator.enter_edit_mode()
        except Exception as exc:  # never hide the run result behind an editor error
            traceback.print_exc()
            host.notice("warn", f"Could not return to edit mode: {exc!r}", "edit_mode_failed", error=repr(exc))
    result["files"] = _changed_files(files_before)
    return json.dumps(result)
