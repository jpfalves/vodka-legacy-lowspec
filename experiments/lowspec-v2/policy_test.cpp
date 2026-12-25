// Standalone graphics-resource policy experiment; no game code or dependencies.
// Compile: g++ -std=c++17 -O2 -Wall -Wextra -Werror policy_test.cpp -o policy_test
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <limits>
#include <optional>
#include <stdexcept>
#include <vector>

using Bytes = std::uint64_t;
constexpr Bytes MiB = 1024 * 1024;

// Advisory only: the caller owns all resources and guarantees completion.
// Budget is the live local-memory budget, not the advertised VRAM capacity.
struct PressurePolicy {
    bool pressured = false;
    bool update(Bytes usage, Bytes budget) {
        if (!budget) { pressured = true; return pressured; }
        // Enter at 90%, leave at 80%; division avoids overflow.
        const Bytes enter = budget - budget / 10;
        const Bytes leave = budget - budget / 5;
        if (usage >= enter) pressured = true;
        else if (usage <= leave) pressured = false;
        return pressured;
    }
    Bytes optional_cache_limit() const { return pressured ? 0 : 64 * MiB; }
};

// Model of one preallocated scratch arena. A lease may be reclaimed only
// after its last-use fence completes. This model assumes a single ordered
// fence timeline; a real multi-queue renderer must synchronize separately.
class Arena {
    struct Lease { Bytes offset, size; std::uint64_t fence; };
    Bytes capacity;
    std::vector<Lease> live;
    std::uint64_t last_submitted = 0, completed = 0;
public:
    explicit Arena(Bytes cap) : capacity(cap) {}
    void retire(std::uint64_t fence) {
        if (fence < completed || fence > last_submitted)
            throw std::invalid_argument("invalid completed fence");
        completed = fence;
        live.erase(std::remove_if(live.begin(), live.end(), [fence](auto x){return x.fence <= fence;}), live.end());
    }
    std::optional<Bytes> reserve(Bytes size, Bytes alignment, std::uint64_t last_use) {
        if (!size || !alignment || (alignment & (alignment-1)) || size > capacity || last_use <= completed || last_use < last_submitted)
            return std::nullopt;
        auto fit = [&](Bytes begin, Bytes end)->std::optional<Bytes> {
            if (begin > std::numeric_limits<Bytes>::max() - (alignment-1)) return std::nullopt;
            Bytes aligned = (begin + alignment-1) & ~(alignment-1);
            if (aligned > end || size > end-aligned) return std::nullopt;
            return aligned;
        };
        std::sort(live.begin(),live.end(),[](auto a,auto b){return a.offset<b.offset;});
        Bytes cursor = 0;
        std::optional<Bytes> pos;
        for (auto x:live) {
            pos=fit(cursor,x.offset);
            if(pos) break;
            cursor=x.offset+x.size;
        }
        if(!pos) pos=fit(cursor,capacity);
        if(!pos) return std::nullopt; // Caller must wait or use a correct fallback; never skip work.
        live.push_back({*pos,size,last_use});
        last_submitted=last_use;
        return pos;
    }
};

int main() {
    unsigned passed=0;
    auto check=[&](bool ok,const char* label){if(!ok)throw std::runtime_error(label);++passed;};
    const Bytes budget=4*1024*MiB;
    PressurePolicy p;
    check(!p.update(3*1024*MiB,budget),"normal pressure");
    check(p.optional_cache_limit()==64*MiB,"optional cache default");
    check(p.update(3900*MiB,budget),"enter pressure");
    check(p.optional_cache_limit()==0,"optional cache limit under pressure");
    check(p.update(3500*MiB,budget),"hysteresis");
    check(!p.update(3200*MiB,budget),"leave pressure");
    check(p.update(0,0),"unknown budget fails conservative");
    Arena a(128*MiB);
    check(a.reserve(63*MiB,256,1)==0,"first lease");
    check(a.reserve(64*MiB,256,2)==63*MiB,"second lease");
    check(!a.reserve(2*MiB,256,3),"no overwrite when full");
    a.retire(1);
    check(a.reserve(32*MiB,256,3)==0,"reuse completed range");
    check(!a.reserve(0,256,4),"reject zero size");
    check(!a.reserve(1,3,4),"reject invalid alignment");
    check(!a.reserve(1,256,1),"reject completed fence");
    check(!a.reserve(1,256,2),"reject decreasing fence");
    bool caught=false; try{a.retire(99);}catch(const std::invalid_argument&){caught=true;} check(caught,"reject future completion");
    a.retire(3);
    check(a.reserve(128*MiB,256,4)==0,"reuse full arena");
    check(!a.reserve(1,256,4),"reject exhausted arena");
    Arena b(1024);
    check(b.reserve(1,1,1)==0,"unaligned first allocation");
    check(b.reserve(1,256,1)==256,"aligned second allocation");
    std::cout << passed << " standalone policy assertions passed. No GPU/runtime or FPS validation.\n";
}
