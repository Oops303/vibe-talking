"""CUDA detection and model selection for Windows and Linux."""
import ctypes
from dataclasses import dataclass
import sys


@dataclass(frozen=True)
class CudaGpu:
    index: int
    name: str
    memory_mib: int


def cuda_devices() -> list[CudaGpu]:
    try:
        driver = ctypes.CDLL("libcuda.so.1") if sys.platform.startswith("linux") else ctypes.WinDLL("nvcuda.dll")
    except OSError as error:
        raise RuntimeError("未找到 NVIDIA CUDA 驱动。请安装或更新 NVIDIA 显卡驱动。") from error

    count = ctypes.c_int()
    if driver.cuInit(0) or driver.cuDeviceGetCount(ctypes.byref(count)) or not count.value:
        raise RuntimeError("未检测到可用的 NVIDIA CUDA 显卡，请检查显卡驱动。")

    devices = []
    for index in range(count.value):
        device = ctypes.c_int()
        memory = ctypes.c_size_t()
        name = ctypes.create_string_buffer(256)
        if (driver.cuDeviceGet(ctypes.byref(device), index)
                or driver.cuDeviceTotalMem_v2(ctypes.byref(memory), device)
                or driver.cuDeviceGetName(name, len(name), device)):
            raise RuntimeError(f"无法读取 CUDA 显卡 {index} 的显存或名称。")
        devices.append(CudaGpu(index, name.value.decode(errors="replace"), memory.value // 2**20))
    return devices


def check_cuda_libraries():
    if sys.platform.startswith("linux"):
        for library in ("libcublasLt.so.12", "libcublas.so.12", "libcudnn.so.9", "libcudnn_ops.so.9"):
            try:
                ctypes.CDLL(library, mode=ctypes.RTLD_GLOBAL)
            except OSError as error:
                raise RuntimeError(f"无法加载 {library}，请通过已安装的 Ubuntu 启动器运行。") from error
        return
    for library in ("cublas64_12.dll", "cublasLt64_12.dll", "cudnn64_9.dll", "cudnn_ops64_9.dll"):
        try:
            ctypes.WinDLL(library)
        except OSError as error:
            raise RuntimeError(f"无法加载 {library}。请完整解压 GPU 试用版，或用 start.bat 安装源码依赖。") from error


def model_for_memory(memory_mib: int) -> str:
    # Leave VRAM for decoding, desktop apps, and laptop GPUs reporting just under nominal capacity.
    for threshold, model in ((12000, "large-v3"), (7800, "large-v3-turbo"),
                             (5800, "medium"), (3800, "small"), (2800, "base")):
        if memory_mib >= threshold:
            return model
    return "tiny"


def select_gpu(model_size: str, compute_type: str) -> tuple[CudaGpu, str, str]:
    import ctranslate2

    devices = cuda_devices()
    check_cuda_libraries()
    modes = ("int8_float16", "float16", "int8_float32", "float32")
    if compute_type != "auto":
        modes = (compute_type,)

    for gpu in sorted(devices, key=lambda device: device.memory_mib, reverse=True):
        supported = ctranslate2.get_supported_compute_types("cuda", gpu.index)
        for mode in modes:
            if mode in supported:
                memory = gpu.memory_mib // 2 if mode == "float32" else gpu.memory_mib
                model = model_for_memory(memory) if model_size == "auto" else model_size
                return gpu, model, mode
    raise RuntimeError(f"未找到支持计算模式 {compute_type} 的 CUDA 显卡。")
