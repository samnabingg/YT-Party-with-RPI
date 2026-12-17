#include <uapi/linux/bpf.h>
#include <uapi/linux/pkt_cls.h>
#include <uapi/linux/if_ether.h>
#include <uapi/linux/ip.h>
#include <uapi/linux/udp.h>
#include <uapi/linux/in.h>        // IPPROTO_UDP

#define QNAME_LEN 128

struct dns_event_t {
    u32 saddr;                    // which phone asked
    u32 len;                      // how many bytes of qname are valid
    u8  qname[QNAME_LEN];         // raw name: \x07youtube\x03com\x00
};

BPF_PERF_OUTPUT(dns_events);

int dns_ingress(struct __sk_buff *skb)
{
    // --- IPv4 check (same as bytes.c) ---
    u16 proto;
    if (bpf_skb_load_bytes(skb, 12, &proto, sizeof(proto)) < 0)
        return TC_ACT_OK;
    if (proto != htons(ETH_P_IP))
        return TC_ACT_OK;

    struct iphdr ip;
    if (bpf_skb_load_bytes(skb, ETH_HLEN, &ip, sizeof(ip)) < 0)
        return TC_ACT_OK;

    // TODO 1: if ip.protocol is not IPPROTO_UDP, return TC_ACT_OK
    if (ip.protocol != IPPROTO_UDP){
        return TC_ACT_OK;
    }

    // TODO 2: work out the IP header length in bytes (ip.ihl * 4).
    //         If it's < 20 or > 60, something is odd: return TC_ACT_OK.
    u32 ihl = ip.ihl *  4;
    if (ihl < 20 || ihl > 60) {
        return TC_ACT_OK;
    }



    // TODO 3: copy the UDP header (struct udphdr) from offset ETH_HLEN + ihl.
    //         Then if ud.dest is not htons(53), return TC_ACT_OK.
   
    struct udphdr udp;
    if (bpf_skb_load_bytes(skb, ETH_HLEN + ihl, &udp, sizeof(udp)) < 0) {
        return TC_ACT_OK;
    }
    if (udp.dest != htons(53)) {
        return TC_ACT_OK;
    }

    // Where does the name start? After Ethernet + IP + UDP (8) + DNS header (12).
    u32 off = ETH_HLEN + ihl + sizeof(udp) + 12;

    struct dns_event_t ev = {};   // = {} zeroes it; the verifier insists on that
    ev.saddr = ip.saddr;

    // TODO 4: copy the name one byte at a time.
    for (int i = 0; i < QNAME_LEN; i++) {
        if( bpf_skb_load_bytes( skb , off + i , &ev.qname[i] , 1 )  < 0 ){
            break;
        }
        ev.len = i + 1;
        if (ev.qname[i] == 0){
	    break;
	}
        
    //       - load 1 byte from offset off + i into ev.qname[i]; if it fails, break
    //       - set ev.len = i + 1
    //       - if the byte you just copied is 0 (end of name), break
    }
     
    // TODO 5: send ev up to Python with dns_events.perf_submit(...)
    dns_events.perf_submit( skb , &ev , sizeof(ev) );

    return TC_ACT_OK;
}

