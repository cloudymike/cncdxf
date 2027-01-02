"""Fixed, job-relative artifact locations. Never take paths from a manifest."""
from pathlib import Path
from generate_aircut import write_new


class JobPaths:
    def __init__(self, root, *, legacy=False, coupon=False):
        root = Path(root)
        if (not root.name or ".." in root.parts or not str(root).isprintable()
                or root.name != root.name.strip() or "\\" in root.name
                or len((root.name + "_milling.nc").encode()) > 255):
            raise ValueError(f"Invalid job directory: {str(root)!r}")
        self.root = root
        self.legacy = legacy
        self.evidence = root if legacy else root / "evidence"
        self.review = self.evidence / "review.json"
        self.log = self.evidence / "cam.log"
        self.machine = self.evidence / "machine_snapshot.json"
        self.start = self.evidence / "start.json"
        self.end = self.evidence / "end.json"
        self.cut_report = self.evidence / "cut_preflight.json"
        if legacy:
            self.milling = root / "UNAPPROVED_review.nc"
            self.air = root / "air_preflight" / ("pocket_aircut.nc" if coupon else "frame_aircut.nc")
            self.air_report = self.air.parent / "screen.json"
        else:
            self.milling = root / f"{root.name}_milling.nc"
            self.air = root / f"{root.name}_aircut.nc"
            self.air_report = self.evidence / "air_preflight.json"

    def key(self, path):
        return str(path.relative_to(self.root))

    @classmethod
    def new(cls, root):
        paths = cls(root)
        root = paths.root
        if root.exists() or root.is_symlink():
            raise FileExistsError(f"Refusing existing output directory: {root}")
        if not root.parent.is_dir():
            raise ValueError("Output parent directory must exist")
        return paths

    @classmethod
    def existing(cls, root, *, coupon=False):
        current = cls(root)
        root = current.root
        old = cls(root, legacy=True, coupon=coupon)
        if root.is_symlink() or not root.is_dir():
            raise ValueError("Expected an existing reviewed job directory")
        if old.review.exists():
            paths = old
            conflicts = (current.evidence, current.milling, current.air)
        else:
            paths = current
            conflicts = (old.review, old.milling, old.air.parent, old.start, old.end,
                         old.log, old.machine, old.cut_report)
        if any(p.exists() or p.is_symlink() for p in conflicts):
            raise ValueError("Mixed job layouts")
        for path in (paths.evidence, paths.air.parent, paths.review, paths.log, paths.machine,
                     paths.start, paths.end, paths.air, paths.milling, paths.air_report,
                     paths.cut_report, root / "source.dxf", root / "prepared_review.dxf",
                     root / "fixture.json", root / "nested_tab_plan.json"):
            if path.is_symlink():
                raise ValueError(f"Unexpected symbolic link: {path}")
        if not paths.review.is_file():
            raise ValueError(f"Missing review: {paths.review}")
        return paths

    def publish(self, files):
        """Publish validated bytes exclusively, with review.json last."""
        for name in files:
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError(f"Invalid artifact path: {name!r}")
        self.root.mkdir(mode=0o700)
        created = []
        try:
            self.evidence.mkdir()
            created.append(self.evidence)
            for name, data in files.items():
                target = self.root / name
                with target.open("xb") as out:
                    created.append(target)
                    out.write(data)
        except BaseException:
            for path in reversed(created):
                if path == self.evidence:
                    path.rmdir()
                else:
                    path.unlink(missing_ok=True)
            self.root.rmdir()
            raise

    def publish_air(self, air, report):
        if self.cut_report.exists():
            raise FileExistsError(f"Existing cut evidence: {self.cut_report}")
        if self.legacy:
            self.air.parent.mkdir()
        try:
            write_new(self.air, air)
            try:
                write_new(self.air_report, report)
            except BaseException:
                self.air.unlink()
                raise
        except BaseException:
            if self.legacy:
                self.air.parent.rmdir()
            raise
