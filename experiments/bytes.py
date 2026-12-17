from bcc import BPF
from pyroute2 import IPRoute
import time
import socket, struct

def ip_str(n):
    return socket.inet_ntoa(struct.pack("I", n))

IFACE = "wlan0"

# 1. Compile count.c and load it into the kernel (this is when the verifier runs).
b = BPF(src_file="bytes.c")
fn = b.load_func("count_bytes", BPF.SCHED_CLS)   # SCHED_CLS = a TC program

# 2. Attach it to the INGRESS side of wlan0.
ipr = IPRoute()
idx = ipr.link_lookup(ifname=IFACE)[0]          # wlan0's interface number
try:
    ipr.tc("del", "clsact", idx)                # remove leftovers from a previous run
except Exception:
    pass
ipr.tc("add", "clsact", idx)                    # create the TC hook point
ipr.tc("add-filter", "bpf", idx, ":1", fd=fn.fd, name=fn.name,
       parent="ffff:fff3",                      # ffff:fff2 = ingress
       classid=1, direct_action=True)

                          # Python's view of the map
print(f"Counting packets on {IFACE}... Ctrl+C to stop")

try:
    while True:
        time.sleep(1)
        # read slot 0 of the map and print it.
        for k, v in b["rx_bytes"].items(): 
            print(f"{ip_str(k.value)} : {v.value / 1_000_000}")
        # hint: counter[0].value gives the number
        pass
except KeyboardInterrupt:
    pass
finally:
    ipr.tc("del", "clsact", idx)                # 3. ALWAYS detach when done
    print("detached")
 
