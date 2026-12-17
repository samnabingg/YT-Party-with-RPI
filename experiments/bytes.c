#include <uapi/linux/bpf.h>
#include <uapi/linux/pkt_cls.h>
#include <uapi/linux/if_ether.h>   // ETH_HLEN (=14), ETH_P_IP (=0x0800)
#include <uapi/linux/ip.h>         // struct iphdr

BPF_HASH(rx_bytes, u32, u64, 1024);   // phone IP -> bytes sent to it

int count_bytes(struct __sk_buff *skb)
{
    // Step 1: is this an IPv4 packet? (type field = bytes 12-13 of the Ethernet header)
    u16 proto;
    if (bpf_skb_load_bytes(skb, 12, &proto, sizeof(proto)) < 0)
        return TC_ACT_OK;
    // TODO A: if proto is not htons(ETH_P_IP), return TC_ACT_OK
    //         (htons converts to "network byte order" - see note below)
    if (proto != htons(ETH_P_IP)) {
        return TC_ACT_OK;
    }

    // Step 2: copy the IP header out of the packet
    struct iphdr ip;
    // TODO B: use bpf_skb_load_bytes to copy sizeof(ip) bytes,
    //         starting at offset ETH_HLEN, into &ip.
    //         If it returns < 0, return TC_ACT_OK.
    if (bpf_skb_load_bytes(skb, ETH_HLEN , &ip , sizeof(ip)) < 0){

        return TC_ACT_OK;
    }
    // Step 3: use the destination IP (the phone) as the key
    u32 key = ip.daddr;
    u64 zero = 0;
    u64 *val = rx_bytes.lookup_or_try_init(&key, &zero);
    // TODO C: if val is not NULL, atomically add skb->len (this packet's size in bytes)
    if (val == NULL){
        return TC_ACT_OK;
    }
    __sync_fetch_and_add(val,skb->len);

    return TC_ACT_OK;
}
