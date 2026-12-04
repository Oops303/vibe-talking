"""运行环境引导：必须在导入 numpy / ctranslate2 之前执行 setup()。

处理三类环境问题（详见 README 故障排查）：
1. Anaconda 环境下 libiomp5md.dll 重复加载（OMP Error #15）
2. Windows 上 ctranslate2 需要 cuDNN / cuBLAS dll（pip 安装的 nvidia 包提供）
3. 国内网络从 HuggingFace 镜像下载模型
"""
import os
import site

# os.add_dll_directory 返回的句柄必须保持引用，否则会被 GC 回收导致目录失效
_dll_dir_handles = []


def setup():
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

    if hasattr(os, "add_dll_directory"):
        for sp in site.getsitepackages() + [site.getusersitepackages()]:
            for sub in ("nvidia/cudnn/bin", "nvidia/cublas/bin"):
                p = os.path.join(sp, sub)
                if os.path.isdir(p):
                    try:
                        _dll_dir_handles.append(os.add_dll_directory(p))
                    except OSError:
                        pass
                    os.environ["PATH"] = p + os.pathsep + os.environ["PATH"]

    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
