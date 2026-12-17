from bcc import BPF
from pyroute2 import IPRoute
import socket, struct

IFACE = "wlan0"

def ip_str(n):
    return socket.inet_ntoa(struct.pack("I", n))

def decode_qname(raw):
    # TODO 6: turn b'\x07youtube\x03com\x00' into "youtube.com"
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
    return ".".join(labels)

b = BPF(src_file="dns.c")
fn = b.load_func("dns_ingress", BPF.SCHED_CLS)

# Attach to the INGRESS side of wlan0 (phone -> Pi), same as count.py
ipr = IPRoute()
idx = ipr.link_lookup(ifname=IFACE)[0]
try:
    ipr.tc("del", "clsact", idx)        # remove leftovers from a previous run
except Exception:
    pass
ipr.tc("add", "clsact", idx)
ipr.tc("add-filter", "bpf", idx, ":1", fd=fn.fd, name=fn.name,
       parent="ffff:fff2",              # ffff:fff2 = ingress
       classid=1, direct_action=True)

def handle(cpu, data, size):
    ev = b["dns_events"].event(data)    # turn raw bytes back into the struct
    name = decode_qname(bytes(ev.qname[:ev.len]))
    # TODO 7: print the phone's IP and the name, with a YouTube marker
    marker = ""
    if "youtube" in name or "googlevideo" in name:
        marker = "<-- YOUTUBE"
    print(f"{ip_str(ev.saddr)} : {name} {marker}")

b["dns_events"].open_perf_buffer(handle)
print("Watching DNS on wlan0... Ctrl+C to stop")
try:
    while True:
        b.perf_buffer_poll()            # waits for events, calls handle()
except KeyboardInterrupt:
    pass
finally:
    ipr.tc("del", "clsact", idx)        # ALWAYS detach when done
    print("detached")
