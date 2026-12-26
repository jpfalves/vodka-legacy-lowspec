#include "budget_policy.hpp"
#include <cassert>
#include <iostream>
#include <limits>
using namespace graphics_budget;
int main() {
    unsigned checks = 0;
    auto ck = [&](bool b) { assert(b); ++checks; };
    BudgetPolicy p;
    Sample s{4096*MiB, 4096*MiB, 3400*MiB, 100*MiB, 64*MiB, true};
    auto a=p.update(s);
    ck(a.target==wanted_4g); ck(a.pressure); ck(a.optional_new_limit==0);
    p.update(s); a=p.update(s);
    ck(!a.pressure); ck(a.optional_new_limit==64*MiB);
    s.local_budget=3277*MiB; s.local_usage=3300*MiB; s.optional_idle=64*MiB;
    a=p.update(s,false);
    ck(a.target==3149*MiB); ck(a.pressure); ck(a.optional_release==64*MiB);
    ck(a.optional_new_limit==0);
    s.local_budget=4096*MiB; a=p.update(s,false); ck(a.target==3149*MiB);
    a=p.update(s); ck(a.target==3213*MiB);
    for(int i=0;i<30;++i) a=p.update(s);
    ck(a.target==wanted_4g);
    s.local_usage=4000*MiB; s.optional_idle=20*MiB;
    a=p.update(s); ck(a.optional_release==20*MiB);
    s.optional_idle=0; a=p.update(s); ck(a.optional_release==0);
    s.valid=false; a=p.update(s); ck(!a.valid); ck(a.target==0); ck(a.optional_new_limit==0);
    s.valid=true; s.local_budget=0; ck(!p.update(s).valid);
    s.local_budget=100*MiB; a=p.update(s); ck(a.target==0); ck(a.pressure);
    s.local_budget=4096*MiB; s.committed_next=std::numeric_limits<Bytes>::max();
    a=p.update(s); ck(a.pressure); ck(a.optional_new_limit==0);
    s.committed_next=0; s.local_usage=0; s.optional_idle=9999*MiB;
    a=p.update(s); ck(a.optional_release==0);
    for(Bytes b=1;b<=4096;b+=17) {
        s.local_budget=b*MiB; a=p.update(s);
        ck(a.target<=s.local_budget); ck(a.target<=s.dedicated);
    }
    BackgroundWorkers w;
    CpuSample cpu{4,8,true,false,false,true};
    for(int i=0;i<4;++i) ck(w.update(cpu)==1);
    ck(w.update(cpu)==2);
    for(int i=0;i<10;++i) ck(w.update(cpu)==2);
    cpu.submit_starved=true; ck(w.update(cpu)==1);
    cpu.submit_starved=false; cpu.pressure=true; ck(w.update(cpu)==1);
    cpu.valid=false; ck(w.update(cpu)==1);
    std::cout << checks << " assertions passed\n";
}
