import ctypes
from pathlib import Path

import pyarrow.parquet as pq


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def main() -> None:
    m = MEMORYSTATUSEX()
    m.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    print("avail_phys_gb", round(m.ullAvailPhys / 1e9, 2))
    print("avail_virt_gb", round(m.ullAvailVirtual / 1e9, 2))
    pf = pq.ParquetFile(r"E:\business-hours-data\stores.parquet")
    print(pf.schema_arrow)
    print("rows", pf.metadata.num_rows)
    fill = pq.read_table(r"E:\business-hours-data\work\missing_country_fill.parquet")
    print("fill", fill.schema, fill.num_rows)
    print(fill.slice(0, 5).to_pandas().to_string())


if __name__ == "__main__":
    main()
