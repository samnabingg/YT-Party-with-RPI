from bcc import BPF
from pyroute2 import IPRoute
import socket, struct, time


def ip_str(n):
    return socket.inet_ntoa(struct.pack("I", n))


def decode_qname(raw):
    labels = []
    i = 0
    while i < len(raw):
        n = raw[i]                      # length byte at position i
        if n == 0:
            break
        start = i + 1
        end = start + n
        labels.append(raw[start:end].decode(errors="replace"))
        i = end
    return ".".join(labels).lower()


class NetWatch:
    def __init__(self, iface="wlan0", window=300, min_rate=0.1, hold=30, verbose=False):
        self.window = window            # seconds a googlevideo lookup "counts" for
        self.min_rate = min_rate        # MB/s needed to count as "streaming right now"
        self.hold = hold                # YouTube downloads in bursts, so stay "playing" this long after one
        self.verbose = verbose          # True = print every DNS lookup
        self.last_video = {}            # phone IP -> time of its last googlevideo lookup
        self.last_total = {}            # phone IP -> byte total at the previous check
        self.last_active = {}           # phone IP -> last time it downloaded faster than min_rate

        # load BOTH functions from the C file as TC programs
        self.b = BPF(src_file="yt_sniffer.c")
        fn_in = self.b.load_func("dns_ingress", BPF.SCHED_CLS)
        fn_out = self.b.load_func("count_bytes", BPF.SCHED_CLS)

        # attach: one clsact, then TWO filters
        self.ipr = IPRoute()
        self.idx = self.ipr.link_lookup(ifname=iface)[0]
        try:
            self.ipr.tc("del", "clsact", self.idx)    # remove leftovers from a previous run
        except Exception:
            pass
        self.ipr.tc("add", "clsact", self.idx)
        self.ipr.tc("add-filter", "bpf", self.idx, ":1", fd=fn_in.fd, name=fn_in.name,
                    parent="ffff:fff2", classid=1, direct_action=True)    # ingress: DNS
        self.ipr.tc("add-filter", "bpf", self.idx, ":1", fd=fn_out.fd, name=fn_out.name,
                    parent="ffff:fff3", classid=1, direct_action=True)    # egress: bytes

        # hand BCC the method itself (no brackets) so it can call it for each event
        self.b["dns_events"].open_perf_buffer(self._handle)

    def _handle(self, cpu, data, size):
        ev = self.b["dns_events"].event(data)
        name = decode_qname(bytes(ev.qname[:ev.len]))
        ip = ip_str(ev.saddr)
        if self.verbose:
            print(f"  dns: {ip} -> {name}")
        if "googlevideo" in name:
            self.last_video[ip] = time.time()

    def poll(self, timeout=200):
        # wait up to `timeout` ms for DNS events; calls _handle for each one
        self.b.perf_buffer_poll(timeout=timeout)

    def playing(self):
        # call about once per second. Returns [(ip, MB/s), ...] for phones playing YouTube
        result = []
        now = time.time()
        for k, v in self.b["rx_bytes"].items():
            ip = ip_str(k.value)
            rate = (v.value - self.last_total.get(ip, v.value)) / 1_000_000
            self.last_total[ip] = v.value
            if rate > self.min_rate:
                self.last_active[ip] = now
            recent = ip in self.last_video and (now - self.last_video[ip]) < self.window
            active = ip in self.last_active and (now - self.last_active[ip]) < self.hold
            if recent and active:
                result.append((ip, rate))
        return result

    def close(self):
        # ALWAYS detach when done
        try:
            self.ipr.tc("del", "clsact", self.idx)
        except Exception:
            pass


if __name__ == "__main__":
    nw = NetWatch(verbose=True)
    print("netwatch running... Ctrl+C to stop")
    next_check = time.time() + 1
    try:
        while True:
            nw.poll()
            if time.time() >= next_check:
                for ip, rate in nw.playing():
                    print(f"▶ {ip} is PLAYING YOUTUBE ({rate:.1f} MB/s)")
                next_check = next_check + 1
    except KeyboardInterrupt:
        pass
    finally:
        nw.close()
        print("detached")
