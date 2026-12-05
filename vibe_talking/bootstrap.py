"""运行环境引导：必须在导入 numpy / ctranslate2 之前执行 setup()。

处理环境问题（详见 README 故障排查）：
1. Anaconda 环境下 libiomp5md.dll 重复加载（OMP Error #15）
2. Windows 上 ctranslate2 需要 cuDNN / cuBLAS dll（pip 安装的 nvidia 包提供）
"""
import os
import site
import sys

# os.add_dll_directory 返回的句柄必须保持引用，否则会被 GC 回收导致目录失效
_dll_dir_handles = []
CUDA_LIBRARY_DIRS = ("nvidia/cudnn/bin", "nvidia/cublas/bin", "nvidia/cuda_nvrtc/bin")


def setup():
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

    if hasattr(os, "add_dll_directory"):
        package_roots = site.getsitepackages() + [site.getusersitepackages()]
        if getattr(sys, "frozen", False):
            package_roots.insert(0, sys._MEIPASS)
        for sp in package_roots:
            for sub in CUDA_LIBRARY_DIRS:
                p = os.path.join(sp, sub)
                if os.path.isdir(p):
                    try:
                        _dll_dir_handles.append(os.add_dll_directory(p))
                    except OSError:
                        pass
                    os.environ["PATH"] = p + os.pathsep + os.environ["PATH"]
