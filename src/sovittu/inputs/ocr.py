"""Read the text in screenshots, on this machine.

A screenshot is often the request itself ("this button is broken" + image). The
image can show names, emails or other people's messages, and pixels can't be
pseudonymized, so images are never sent to a model. Their text is read here
instead, and then goes through the same name rewriting and leak check as any
message.

Engines, in order: macOS Vision (built into macOS; a small helper is compiled
once with the Xcode command line tools), then Tesseract if it's installed.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_CHARS = 1500  # text kept per image

_SWIFT = r"""
import Foundation
import Vision
import AppKit
var out: [String: String] = [:]
for path in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOf: URL(fileURLWithPath: path)),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = true
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    out[path] = (req.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n")
}
let data = try! JSONSerialization.data(withJSONObject: out)
FileHandle.standardOutput.write(data)
"""


def _cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / "Library" / "Caches")
    return base / "sovittu"


def _vision_helper() -> Path | None:
    if sys.platform != "darwin" or not shutil.which("swiftc"):
        return None
    out = _cache_dir() / f"ocr-{hashlib.sha256(_SWIFT.encode()).hexdigest()[:10]}"
    failed = out.with_suffix(".failed")
    if out.exists():
        return out
    if failed.exists():
        return None  # tried before; don't pay for it on every run
    # /usr/bin/swiftc exists on every Mac, but without the command line tools it
    # only offers to install them (a dialog). Check before calling it.
    try:
        if subprocess.run(["xcode-select", "-p"], capture_output=True, timeout=10).returncode != 0:
            return None
    except (OSError, subprocess.SubprocessError):
        return None
    out.parent.mkdir(parents=True, exist_ok=True)
    print("  Preparing the screenshot reader (once, about 30 seconds)...", file=sys.stderr, flush=True)
    try:
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "ocr.swift"
            src.write_text(_SWIFT)
            r = subprocess.run(["swiftc", "-O", str(src), "-o", str(out)], capture_output=True, timeout=300)
        ok = r.returncode == 0 and out.exists()
    except (OSError, subprocess.SubprocessError):
        ok = False
    if not ok:
        failed.touch()
    return out if ok else None


def engine() -> str | None:
    """The engine that will be used, or None."""
    if _vision_helper():
        return "macOS Vision"
    if shutil.which("tesseract"):
        return "Tesseract"
    return None


def read(images: dict[str, bytes]) -> dict[str, str]:
    """file ID → text, for images whose text could be read. Images are written to
    a private temporary folder, read, and deleted."""
    if not images:
        return {}
    helper = _vision_helper()
    tess = None if helper else shutil.which("tesseract")
    if not helper and not tess:
        return {}
    out: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="sovittu-ocr-") as d:
        os.chmod(d, 0o700)
        paths = {}
        for fid, data in images.items():
            p = Path(d) / f"{len(paths)}.img"
            p.write_bytes(data)
            paths[str(p)] = fid
        if helper:
            names = list(paths)
            for i in range(0, len(names), 50):  # one process per 50 images
                try:
                    r = subprocess.run([str(helper), *names[i : i + 50]], capture_output=True, timeout=600)
                except (OSError, subprocess.SubprocessError):
                    continue  # these images keep their [image: title] note
                if r.returncode == 0:
                    try:
                        for path, text in json.loads(r.stdout or b"{}").items():
                            if path in paths and text.strip():
                                out[paths[path]] = _tidy(text)
                    except json.JSONDecodeError:
                        pass
        else:
            for path, fid in paths.items():
                try:
                    r = subprocess.run([tess, path, "-", "--psm", "3"], capture_output=True, timeout=120)
                except (OSError, subprocess.SubprocessError):
                    continue
                if r.returncode == 0 and r.stdout.strip():
                    out[fid] = _tidy(r.stdout.decode("utf-8", "replace"))
    return out


def _tidy(text: str) -> str:
    text = " / ".join(line.strip() for line in text.splitlines() if line.strip())
    return text[:MAX_CHARS] + ("…" if len(text) > MAX_CHARS else "")
