#include <uapi/linux/bpf.h>
#include <uapi/linux/pkt_cls.h>

// A map with exactly 1 slot, holding a 64-bit number.
BPF_ARRAY(counter, u64, 1);

int count_pkts(struct __sk_buff *skb)
{
    u32 key = 0;                         // we only use slot 0
    u64 *val = counter.lookup(&key);     // get a POINTER to that slot

    if (val == NULL){
        return TC_ACT_OK;
    }

    __sync_fetch_and_add(val,1);

    return TC_ACT_OK;                    // always let the packet through
}
