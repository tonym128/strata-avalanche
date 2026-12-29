// cu_probe.cu - independent device-property query for the gfx1201 CU-count bug report.
// Prints what the HIP runtime actually reports for an RX 9070 XT (Navi 48, marketed 64 CU).
#include <hip/hip_runtime.h>
#include <cstdio>

int main() {
    hipDeviceProp_t p {};
    if (hipGetDeviceProperties(&p, 0) != hipSuccess) { std::printf("probe: hipGetDeviceProperties failed\n"); return 1; }
    int rt = 0, drv = 0;
    hipRuntimeGetVersion(&rt);
    hipDriverGetVersion(&drv);
    std::printf("probe: name=%s arch=%s\n", p.name, p.gcnArchName);
    std::printf("probe: multiProcessorCount=%d maxThreadsPerMP=%d clockRate_kHz=%d mem_GiB=%.1f\n",
                p.multiProcessorCount, p.maxThreadsPerMultiProcessor, p.clockRate,
                (double) p.totalGlobalMem / (1024.0 * 1024.0 * 1024.0));
    std::printf("probe: hipRuntime=%d hipDriver=%d\n", rt, drv);
    return 0;
}