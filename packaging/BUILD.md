# Windows 构建

脚本版从项目根目录运行。应用版本统一取自 northdiary/__init__.py。以下 PowerShell 命令用于另行构建和验收 Windows x64 安装包。

```powershell
python -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r packaging/requirements-build.txt
& $python -m unittest discover -s tests -v
& $python -m PyInstaller --noconfirm --distpath dist --workpath build packaging/NorthDiary.spec
& $python packaging/make_source_bundle.py dist/NorthDiary/_internal/licenses/NorthDiary-source.zip
$version = & $python -c 'from northdiary import __version__; print(__version__)'
ISCC.exe "/DProductVersion=$version" packaging/NorthDiary.iss
```

在已安装 Inno Setup 且 ISCC.exe 在 PATH 中的 PowerShell 执行最后一步。使用 Conda 时先将当前环境的 Library/bin 加入 PATH。输出文件位于 release 目录。保留安装目录中的对应源码和第三方许可证。

发布前用 dist/NorthDiary/NorthDiary.exe --verify-installation report.json 验证临时测试数据，再检查场景、字体、歌词、安装、覆盖升级及卸载。每个发布版本的安装包均需单独验收。
