#include "Vcore.h"
#include "Vcore___024root.h"
#include "verilated.h"
#include <iostream>
#include <bitset>

int main(int argc, char** argv) {
    VerilatedContext* contextp = new VerilatedContext;
    contextp->commandArgs(argc, argv);
    
    Vcore* top = new Vcore{contextp};
    
    // Reset
    top->reset = 1;
    top->clk = 0;
    for (int i = 0; i < 4; i++) {
        top->clk = !top->clk;
        top->eval();
    }
    top->reset = 0;
    
    for (int i = 0; i < 10; i++) {
        top->clk = !top->clk;
        top->eval();
        if (top->clk) {
            std::cout << "cycle " << std::dec << i/2
                      << " PC=0x" << std::hex << top->rootp->core__DOT__PC
                      << " IR=0x" << std::hex << top->rootp->core__DOT__instruction
                      << " CC=" << std::bitset<3>(top->rootp->core__DOT__CC)
                      << " WrEn=" << (int)top->rootp->core__DOT__WrEn_actual
                      << " reg_wr_en=" << (int)top->rootp->core__DOT__reg_wr_en
                      << std::endl;
        }
    }

    std::cout << "\nRegisters after simulation:" << std::endl;
    for (int i = 0; i < 8; i++) {
        std::cout << "R" << std::dec << i << " = 0x" << std::hex 
                  << top->rootp->core__DOT__r1__DOT__registers[i] 
                  << std::endl;
    }
    
    delete top;
    delete contextp;
    return 0;
}