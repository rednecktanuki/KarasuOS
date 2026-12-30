"""Real readings from this computer. Every function returns None when a reading isn't available."""
import os, re, time
from pathlib import Path


def text(path):
    try:
        return Path(path).read_text(errors="replace").strip()
    except OSError:
        return None


def size(b):
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if b < 1000 or unit == "TB":
            return f"{b:.0f} {unit}" if unit in ("bytes", "KB", "MB") or b >= 100 else f"{b:.1f} {unit}"
        b /= 1000


def memory():
    """(used, total) in bytes"""
    m = dict(re.findall(r"^(\w+):\s+(\d+) kB", text("/proc/meminfo") or "", re.M))
    try:
        total = int(m["MemTotal"]) * 1024
        return total - int(m["MemAvailable"]) * 1024, total
    except KeyError:
        return None


def battery():
    """(percent, state) with state in lower case"""
    for b in sorted(Path("/sys/class/power_supply").glob("BAT*")):
        level, state = text(b / "capacity"), text(b / "status")
        if level and level.isdigit():
            return int(level), (state or "unknown").lower()
    return None


def disk(path="/"):
    """(free, total) in bytes"""
    try:
        d = os.statvfs(path)
        return (d.f_bavail * d.f_frsize, d.f_blocks * d.f_frsize) if d.f_blocks else None
    except OSError:
        return None


def disks():
    seen, out = set(), []
    for line in (text("/proc/mounts") or "").splitlines():
        dev, where, kind = line.split()[:3]
        if (dev.startswith("/dev/") and not dev.startswith("/dev/loop") or where == "/") and dev not in seen and not where.startswith(("/boot", "/run/initramfs")):
            seen.add(dev)
            d = disk(where.replace("\\040", " "))
            if d and d[1] > 2e9:
                out.append((where.replace("\\040", " "), *d))
    return out


def processor():
    info = text("/proc/cpuinfo") or ""
    name = re.search(r"^model name\s*:\s*(.+)$", info, re.M)
    return (re.sub(r"\s+", " ", re.sub(r"\((R|TM)\)|CPU", "", name[1])).strip() if name else None), os.cpu_count()


def pci_name(vendor, device):
    for ids in ("/usr/share/hwdata/pci.ids", "/usr/share/misc/pci.ids"):
        found = None
        try:
            with open(ids, errors="replace") as h:
                for line in h:
                    if line.startswith("#") or not line.strip():
                        continue
                    if not line.startswith("\t"):
                        if found:
                            return found
                        found = line[6:].strip() if line[:4] == vendor else None
                    elif found and line[1:5] == device and line[1] != "\t":
                        return f"{found.replace(' Corporation', '')} {line[7:].strip()}"
        except OSError:
            continue
        if found:
            return found
    return None


def graphics():
    out = []
    for card in sorted(Path("/sys/class/drm").glob("card[0-9]")):
        v, d = text(card / "device/vendor"), text(card / "device/device")
        driver = os.path.basename(os.path.realpath(card / "device/driver")) if (card / "device/driver").exists() else None
        if driver == "hyperv_drm":
            out.append("Hyper-V virtual display")
        elif v and d:
            out.append(pci_name(v[2:], d[2:]) or f"a graphics chip I can't name (ID {v[2:]}:{d[2:]})")
    return out or None


def model():
    maker, name = text("/sys/class/dmi/id/sys_vendor"), text("/sys/class/dmi/id/product_name")
    return " ".join(x for x in (maker, name) if x) or None


def virtual():
    m = (model() or "").lower()
    return any(w in m for w in ("virtual", "qemu", "kvm", "vmware", "bochs")) or "hypervisor" in (text("/proc/cpuinfo") or "")


def uptime():
    t = text("/proc/uptime")
    return float(t.split()[0]) if t else None


def spell(seconds):
    d, h, m = int(seconds // 86400), int(seconds % 86400 // 3600), int(seconds % 3600 // 60)
    part = lambda n, w: f"{n} {w}{'s' * (n != 1)}"
    if d:
        return part(d, "day") + (" and " + part(h, "hour") if h else "")
    if h:
        return part(h, "hour") + (" and " + part(m, "minute") if m else "")
    return part(m, "minute") if m else "less than a minute"


def heat():
    """Hottest sensor in C, ignoring readings that can't be real"""
    t = [int(x) // 1000 for x in (text(p) for p in Path("/sys/class/thermal").glob("thermal_zone*/temp")) if x and x.lstrip("-").isdigit()]
    t = [x for x in t if 5 < x < 125]
    return max(t) if t else None


def network():
    """Name of the interface that leads outside, or None"""
    for line in (text("/proc/net/route") or "").splitlines()[1:]:
        f = line.split()
        if len(f) > 3 and f[1] == "00000000" and int(f[3], 16) & 1:
            return f[0]
    for line in (text("/proc/net/ipv6_route") or "").splitlines():
        f = line.split()
        if len(f) == 10 and f[0] == "0" * 32 and f[1] == "00" and f[9] != "lo":
            return f[9]
    return None


def sound_cards():
    return re.findall(r"^\s*\d+ \[.*?\]: .*? - (.+)$", text("/proc/asound/cards") or "", re.M)


def cpu_times():
    v = [int(x) for x in (text("/proc/stat") or "cpu 0 0 0 0 0").split("\n", 1)[0].split()[1:9]]
    return sum(v), v[3] + (v[4] if len(v) > 4 else 0)


def cpu_use(wait=0.25):
    a = cpu_times(); time.sleep(wait); b = cpu_times()
    return 0 if b[0] <= a[0] else 1 - (b[1] - a[1]) / (b[0] - a[0])


def biggest(n=3):
    """The programs using the most memory: [(name, bytes)]. Reads names only, never what they are doing."""
    use = {}
    page = os.sysconf("SC_PAGE_SIZE")
    for p in Path("/proc").glob("[0-9]*"):
        s, name = text(p / "statm"), text(p / "comm")
        if s and name:
            f = s.split()
            use[name] = use.get(name, 0) + max(0, int(f[1]) - int(f[2])) * page
    return sorted(use.items(), key=lambda x: -x[1])[:n]


def system():
    v = text("/etc/karasuos/version")
    return "KarasuOS" + (f" {v}" if v else "")
