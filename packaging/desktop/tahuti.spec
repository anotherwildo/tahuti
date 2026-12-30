# PyInstaller spec for macOS (Tahuti.app) and Windows (Tahuti\Tahuti.exe).
# Built by .github/workflows/desktop.yml:  pyinstaller packaging/desktop/tahuti.spec
import os
import re
import sys

root = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
version = re.search(r'^version = "([^"]+)"', open(os.path.join(root, "pyproject.toml"),
                                                  encoding="utf-8").read(), re.M).group(1)
mac = sys.platform == "darwin"
icon = os.path.join(root, "build", "tahuti.icns" if mac else "tahuti.ico")

a = Analysis(
    [os.path.join(SPECPATH, "tahuti-app.py")],
    pathex=[root],
    datas=[(os.path.join(root, src), dest) for src, dest in (
        ("tahuti/icons", "tahuti/icons"), ("tahuti/support", "tahuti/support"),
        ("tahuti/_vendor/LICENSE.astronomy-engine", "tahuti/_vendor"))],
    # PySide6.QtSvg: Qt needs it to show the SVG icon
    hiddenimports=["PySide6.QtSvg", "pypdf"] + ([] if mac else ["tzdata"]),
    excludes=["tkinter", "PIL", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Tahuti", console=False,
          icon=icon if os.path.exists(icon) else None)
coll = COLLECT(exe, a.binaries, a.datas, name="Tahuti")
if mac:
    app = BUNDLE(
        coll,
        name="Tahuti.app",
        icon=icon if os.path.exists(icon) else None,
        bundle_identifier="net.williammaitland.tahuti",
        version=version,
        info_plist={
            "CFBundleName": "Tahuti",
            "CFBundleDisplayName": "Tahuti",
            "CFBundleShortVersionString": version,
            "CFBundleVersion": version,
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.music",
        },
    )
