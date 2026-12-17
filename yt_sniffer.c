#include <uapi/linux/bpf.h>
#include <uapi/linux/pkt_cls.h>
#include <uapi/linux/if_ether.h>   // ETH_HLEN (=14), ETH_P_IP (=0x0800)
#include <uapi/linux/ip.h>         // struct iphdr
#include <uapi/linux/udp.h>        // struct udphdr
#include <uapi/linux/in.h>         // IPPROTO_UDP

#define QNAME_LEN 128

struct dns_event_t {
    u32 saddr;                    // which phone asked
    u32 len;                      // how many bytes of qname are valid
    u8  qname[QNAME_LEN];         // raw name: \x07youtube\x03com\x00
};

BPF_PERF_OUTPUT(dns_events);          // mail chute: DNS lookups -> Python
BPF_HASH(rx_bytes, u32, u64, 1024);   // phone IP -> bytes sent to it

// ---------- Function 1: DNS lookups (attach to INGRESS, ffff:fff2) ----------
int dns_ingress(struct __sk_buff *skb)
{
    u16 proto;
    if (bpf_skb_load_bytes(skb, 12, &proto, sizeof(proto)) < 0)
        return TC_ACT_OK;
    if (proto != htons(ETH_P_IP))
        return TC_ACT_OK;

    struct iphdr ip;
    if (bpf_skb_load_bytes(skb, ETH_HLEN, &ip, sizeof(ip)) < 0)
        return TC_ACT_OK;

    if (ip.protocol != IPPROTO_UDP) {
        return TC_ACT_OK;
    }

    u32 ihl = ip.ihl * 4;
    if (ihl < 20 || ihl > 60) {
        return TC_ACT_OK;
    }

    struct udphdr udp;
    if (bpf_skb_load_bytes(skb, ETH_HLEN + ihl, &udp, sizeof(udp)) < 0) {
        return TC_ACT_OK;
    }
    if (udp.dest != htons(53)) {
        return TC_ACT_OK;
    }

    u32 off = ETH_HLEN + ihl + sizeof(udp) + 12;

    struct dns_event_t ev = {};
    ev.saddr = ip.saddr;

    for (int i = 0; i < QNAME_LEN; i++) {
        if (bpf_skb_load_bytes(skb, off + i, &ev.qname[i], 1) < 0) {
            break;
        }
        ev.len = i + 1;
        if (ev.qname[i] == 0) {
            break;
        }
    }

    dns_events.perf_submit(skb, &ev, sizeof(ev));
    return TC_ACT_OK;
}

// ---------- Function 2: bytes per phone (attach to EGRESS, ffff:fff3) ----------
int count_bytes(struct __sk_buff *skb)
{
    u16 proto;
    if (bpf_skb_load_bytes(skb, 12, &proto, sizeof(proto)) < 0)
        return TC_ACT_OK;
    if (proto != htons(ETH_P_IP)) {
        return TC_ACT_OK;
    }

    struct iphdr ip;
    if (bpf_skb_load_bytes(skb, ETH_HLEN, &ip, sizeof(ip)) < 0) {
        return TC_ACT_OK;
    }

    u32 key = ip.daddr;
    u64 zero = 0;
    u64 *val = rx_bytes.lookup_or_try_init(&key, &zero);
    if (val == NULL) {
        return TC_ACT_OK;
    }
    __sync_fetch_and_add(val, skb->len);

    return TC_ACT_OK;
}
