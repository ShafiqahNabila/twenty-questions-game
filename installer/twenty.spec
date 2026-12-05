import os
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = os.path.abspath(os.path.join(SPECPATH, ".."))
page = os.path.join(root, "frontend", ".output", "public")
icon = os.path.join(root, "build", "icons", "twenty-questions.ico")
if not os.path.isfile(os.path.join(page, "index.html")):
    raise SystemExit("Build the page first: cd frontend && npm ci && npm run generate")

hidden = (collect_submodules("uvicorn") + collect_submodules("langgraph")
          + collect_submodules("langchain_openai") + collect_submodules("tiktoken_ext"))

analysis = Analysis(
    [os.path.join(root, "twenty", "launcher.py")],
    pathex=[root],
    datas=[(page, "frontend_dist")] + collect_data_files("langchain_core") + collect_data_files("certifi"),
    hiddenimports=hidden,
    excludes=["pytest", "tests", "twenty.report", "IPython", "matplotlib"],
    noarchive=False,
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="TwentyQuestions",
    console=True,
    icon=icon if sys.platform == "win32" and os.path.isfile(icon) else None,
)
COLLECT(exe, analysis.binaries, analysis.datas, name="TwentyQuestions")
