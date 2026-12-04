"""vibe_talking - Windows 离线语音输入工具（发行名 vibe-talking）

注意：bootstrap.setup() 必须先于 numpy / ctranslate2 等库的导入执行，
包的 __init__ 会在任何子模块导入前完成环境引导。
"""
from .bootstrap import setup

setup()  # 环境引导（OpenMP 兼容、GPU dll、HF 镜像）

__version__ = "0.2.0"
